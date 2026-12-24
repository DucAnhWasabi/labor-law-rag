"""LLM judge (v2, ADR 0011): one verdict per required point of the reference answer
(covered / missing / wrong), other wrong claims, claims the cited clauses do not
support, and whether each Điều/Khoản written in the answer text says what the answer
attributes to it.

Correctness is computed here from the point verdicts, not chosen by the judge:
correct = every required point covered and nothing wrong; partial = a point missing;
incorrect = something wrong. Faithful = no unsupported claim; it looks only at what the
answer says, so a missing point is not a faithfulness error.

The judge is configured apart from the answer model (JUDGE_* settings) and must be of a
different model family, so it does not share the answer model's blind spots.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.evaluation.refs import Ref
from app.law.chunks import Chunk
from app.providers import ChatMessage, LLMProvider, LLMSchemaError

log = logging.getLogger(__name__)

SCHEMA_RETRIES = 1

# (model id prefix, family). Matched on the lower-cased id; first match wins.
_FAMILIES: tuple[tuple[str, str], ...] = (
    ("openai/", "openai"),
    ("gpt-", "openai"),
    ("o1", "openai"),
    ("o3", "openai"),
    ("o4", "openai"),
    ("anthropic/", "anthropic"),
    ("claude", "anthropic"),
    ("qwen", "qwen"),
    ("meta-llama/", "meta"),
    ("meta-models/", "meta"),
    ("llama", "meta"),
    ("google/", "google"),
    ("gemma", "google"),
    ("gemini", "google"),
    ("mistralai/", "mistral"),
    ("mistral", "mistral"),
    ("mixtral", "mistral"),
    ("deepseek", "deepseek"),
    ("moonshotai/", "moonshot"),
    ("kimi", "moonshot"),
)


class JudgeConfigError(ValueError):
    pass


def model_family(model: str) -> str | None:
    m = model.strip().lower()
    for prefix, family in _FAMILIES:
        if m.startswith(prefix):
            return family
    return None


def check_judge_family(s: Settings) -> str:
    """Raises unless the judge model belongs to another family than the answer model.
    Two fake providers (offline tests) pass. Returns a short description."""
    if s.llm_provider == "fake" or s.judge_provider == "fake":
        return f"answer={s.llm_provider} judge={s.judge_provider} (fake: family check skipped)"
    a, j = model_family(s.llm_model), model_family(s.judge_model)
    if a is None or j is None:
        unknown = s.llm_model if a is None else s.judge_model
        raise JudgeConfigError(f"Unknown model family for {unknown!r}; add it to judge._FAMILIES")
    if a == j:
        raise JudgeConfigError(
            f"Judge {s.judge_model!r} is of the same family ({j}) as the answer model "
            f"{s.llm_model!r}; pick a judge from another family"
        )
    return f"answer={s.llm_model} ({a}) judge={s.judge_model} ({j})"


def judge_settings(s: Settings) -> Settings:
    """Settings in which the LLM_* fields hold the JUDGE_* values, so the normal
    provider factory builds the judge."""
    return s.model_copy(
        update={
            "llm_provider": s.judge_provider,
            "llm_model": s.judge_model,
            "llm_base_url": s.judge_base_url,
            "llm_api_key": s.judge_api_key,
            "llm_effort": s.judge_effort,
            "llm_max_tokens": s.judge_max_tokens,
            "llm_json_strict": s.judge_json_strict,
            "llm_tokens_per_minute": s.judge_tokens_per_minute,
            "llm_requests_per_minute": s.judge_requests_per_minute,
        }
    )


JUDGE_VERSION = 2

JUDGE_SYSTEM_PROMPT = """\
Bạn là người chấm điểm cho một hệ thống hỏi đáp về Bộ luật Lao động Việt Nam.
Bạn nhận: câu hỏi; đáp án mẫu; danh sách ý bắt buộc (đánh số) và ý không bắt buộc, do \
người soạn từ nguyên văn luật; câu trả lời của hệ thống; nguyên văn các khoản mà hệ thống \
đã trích dẫn; và nguyên văn các Điều/Khoản mà lời văn câu trả lời viết số ra.

Làm lần lượt:

1. points - với TỪNG ý bắt buộc, đúng thứ tự và đủ số lượng, một phần tử gồm:
   - index: số thứ tự của ý.
   - status:
     "covered": câu trả lời có nêu ý này và nêu đúng. Diễn đạt khác vẫn được, nhưng con \
số, thời hạn, điều kiện và chủ thể phải khớp.
     "missing": câu trả lời không nêu ý này, hoặc nêu chung chung đến mức người hỏi không \
biết được ý đó.
     "wrong": câu trả lời có nêu nhưng nêu sai: sai số, sai thời hạn, sai điều kiện, nhầm \
chủ thể (ví dụ nhầm người lao động với người sử dụng lao động), hoặc đảo ngược quyền và \
nghĩa vụ.
   - note: một câu ngắn chỉ ra chỗ tương ứng trong câu trả lời, hoặc ghi "không có".

2. wrong_claims - các khẳng định khác mà câu trả lời CÓ nói (ngoài các ý bắt buộc ở trên) \
và mâu thuẫn rõ ràng với đáp án mẫu, với một ý không bắt buộc, hoặc với nguyên văn các \
khoản được cung cấp. Thông tin thêm mà đúng hoặc không kiểm chứng được thì không đưa vào \
đây. Mảng rỗng nếu không có.

3. unsupported_claims - các khẳng định mà câu trả lời CÓ nói nhưng nguyên văn các khoản \
ĐÃ TRÍCH DẪN không hỗ trợ, kể cả khi khẳng định đó đúng ngoài đời. Chỉ xét những gì câu \
trả lời nói ra; câu trả lời thiếu ý thì không phải lỗi ở mục này. Mảng rỗng nếu mọi \
khẳng định đều có căn cứ trong các khoản đã trích dẫn.

4. references_match - với từng Điều/Khoản mà lời văn câu trả lời viết số ra, nội dung câu \
trả lời gán cho nó có đúng với nguyên văn của chính Điều/Khoản đó không:
   - "yes": tất cả đều khớp.
   - "no": có ít nhất một Điều/Khoản bị gán sai nội dung hoặc không tồn tại.
   - "none": lời văn không viết số Điều/Khoản nào.

5. explanation - tóm tắt ngắn gọn bằng tiếng Việt.

Ý không bắt buộc: câu trả lời thiếu cũng không sao; nếu có nêu mà nêu sai thì đưa vào \
wrong_claims. Không trừ điểm vì cách diễn đạt khác hay vì có thêm chi tiết đúng. Chỉ dựa \
vào nội dung được cung cấp."""

POINT_STATUSES = ("covered", "missing", "wrong")

JUDGE_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "points": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "status": {"type": "string", "enum": list(POINT_STATUSES)},
                    "note": {"type": "string"},
                },
                "required": ["index", "status", "note"],
                "additionalProperties": False,
            },
        },
        "wrong_claims": {"type": "array", "items": {"type": "string"}},
        "unsupported_claims": {"type": "array", "items": {"type": "string"}},
        "references_match": {"type": "string", "enum": ["yes", "no", "none"]},
        "explanation": {"type": "string"},
    },
    "required": [
        "points",
        "wrong_claims",
        "unsupported_claims",
        "references_match",
        "explanation",
    ],
    "additionalProperties": False,
}


class PointOutput(BaseModel):
    index: int
    status: Literal["covered", "missing", "wrong"]
    note: str


class JudgeOutput(BaseModel):
    points: list[PointOutput]
    wrong_claims: list[str]
    unsupported_claims: list[str]
    references_match: Literal["yes", "no", "none"]
    explanation: str


def correctness_of(statuses: list[str], wrong_claims: list[str]) -> str:
    """Correct = every required point covered and nothing wrong; partial = a point is
    missing (and nothing wrong); incorrect = a point or another claim is wrong."""
    if "wrong" in statuses or wrong_claims:
        return "incorrect"
    if "missing" in statuses:
        return "partial"
    return "correct"


@dataclass(frozen=True)
class Verdict:
    """correctness is derived from the per-point statuses (correctness_of); faithful
    means no unsupported claim: an omission never makes an answer unfaithful."""

    correctness: str
    faithful: bool
    references_match: str
    explanation: str
    points: list[dict]
    wrong_claims: list[str]
    unsupported_claims: list[str]
    required_covered: int
    required_total: int
    model: str
    input_tokens: int
    output_tokens: int
    cached: bool
    judge_version: int = JUDGE_VERSION

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def _clause_block(c: Chunk) -> str:
    intro = f"\n  (câu dẫn của Điều: {c.intro})" if c.intro else ""
    return (
        f"- {c.citation} [{c.chunk_id}] - Điều {c.article}. {c.article_title}{intro}\n{c.content}"
    )


def build_judge_message(
    question: str,
    reference_answer: str,
    required_points: list[str],
    optional_points: list[str],
    answer: str,
    cited: list[Chunk],
    referenced: list[tuple[Ref, Chunk | None]],
) -> str:
    required = "\n".join(f"{n}. {p}" for n, p in enumerate(required_points, 1))
    optional = "\n".join(f"- {p}" for p in optional_points) or "(không có)"
    cited_txt = "\n\n".join(_clause_block(c) for c in cited) or "(không trích dẫn khoản nào)"
    ref_lines = []
    for ref, chunk in referenced:
        if chunk is None:
            ref_lines.append(f"- {ref}: KHÔNG TỒN TẠI trong Bộ luật")
        else:
            ref_lines.append(_clause_block(chunk))
    refs_txt = "\n\n".join(ref_lines) or "(lời văn không viết số Điều/Khoản nào)"
    return (
        f"<cau_hoi>{question}</cau_hoi>\n\n"
        f"<dap_an_mau>{reference_answer}</dap_an_mau>\n\n"
        f'<y_bat_buoc so_luong="{len(required_points)}">\n{required}\n</y_bat_buoc>\n\n'
        f"<y_khong_bat_buoc>\n{optional}\n</y_khong_bat_buoc>\n\n"
        f"<cau_tra_loi>{answer}</cau_tra_loi>\n\n"
        f"<khoan_duoc_trich_dan>\n{cited_txt}\n</khoan_duoc_trich_dan>\n\n"
        f"<dieu_khoan_nhac_trong_loi_van>\n{refs_txt}\n</dieu_khoan_nhac_trong_loi_van>"
    )


def _check_points(out: JudgeOutput, n_required: int) -> str | None:
    """Why the per-point verdicts do not match the required points (None if they do)."""
    got = [p.index for p in out.points]
    if sorted(got) != list(range(1, n_required + 1)):
        return f"points {got} do not match the {n_required} required points"
    return None


class Judge:
    def __init__(self, llm: LLMProvider, *, max_tokens: int = 4000) -> None:
        self.llm = llm
        self.max_tokens = max_tokens

    def grade(self, message: str, n_required: int) -> Verdict:
        """Grades one answer; the judge must give one verdict per required point."""
        messages = [ChatMessage(role="user", content=message)]
        tokens_in = tokens_out = 0
        last_error = ""
        for attempt in range(1 + SCHEMA_RETRIES):
            try:
                resp = self.llm.generate(
                    JUDGE_SYSTEM_PROMPT,
                    messages,
                    json_schema=JUDGE_SCHEMA,
                    max_tokens=self.max_tokens,
                )
            except LLMSchemaError as e:
                last_error = str(e)
                log.warning("judge schema error (attempt %d): %s", attempt + 1, e)
                continue
            tokens_in += resp.input_tokens
            tokens_out += resp.output_tokens
            if resp.stop_reason == "refusal":
                raise LLMSchemaError("judge model refused to grade")
            try:
                out = JudgeOutput.model_validate_json(resp.text)
            except ValidationError as e:
                last_error = f"{e.error_count()} validation error(s)"
                log.warning("judge output fails the schema (attempt %d)", attempt + 1)
                continue
            mismatch = _check_points(out, n_required)
            if mismatch:
                last_error = mismatch
                log.warning("judge %s (attempt %d)", mismatch, attempt + 1)
                continue
            points = sorted(out.points, key=lambda p: p.index)
            statuses = [p.status for p in points]
            return Verdict(
                correctness=correctness_of(statuses, out.wrong_claims),
                faithful=not out.unsupported_claims,
                references_match=out.references_match,
                explanation=out.explanation,
                points=[p.model_dump() for p in points],
                wrong_claims=list(out.wrong_claims),
                unsupported_claims=list(out.unsupported_claims),
                required_covered=statuses.count("covered"),
                required_total=n_required,
                model=resp.model,
                input_tokens=tokens_in,
                output_tokens=tokens_out,
                cached=resp.cached,
            )
        raise LLMSchemaError(f"judge output did not match its schema ({last_error})")


def valid_judge_text(text: str) -> bool:
    try:
        JudgeOutput.model_validate_json(text)
    except ValueError:
        return False
    return True
