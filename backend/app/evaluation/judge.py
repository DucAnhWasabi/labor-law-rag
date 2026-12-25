"""LLM judge (v2, ADR 0011 and 0012): one verdict per required point of the reference
answer (covered / missing / wrong); the other things the answer says, sorted like the
human grading page (mode B, step 2): not in the clauses given to the model but not
against the law ("unsupported"), or wrong / against the law ("wrong"); the claims the
cited clauses do not support (citation support, a separate metric); and whether each
Điều/Khoản written in the answer text says what the answer attributes to it.

Correctness is computed here from the point verdicts, not chosen by the judge:
correct = every required point covered and nothing wrong; partial = a point missing;
incorrect = a point wrong or an extra claim wrong. Faithful = no extra claim of either
kind, judged against every clause given to the model (the retrieved context), not only
the cited ones; a missing point is never a faithfulness error.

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


# v3 (ADR 0016) adds one general rule to v2 (conditions the question already states
# need not be repeated) and is frozen until the end of the project.
JUDGE_VERSION = 3

JUDGE_SYSTEM_PROMPT_V2 = """\
Bạn là người chấm điểm cho một hệ thống hỏi đáp về Bộ luật Lao động Việt Nam.
Bạn nhận: câu hỏi; đáp án mẫu; danh sách ý bắt buộc (đánh số) và ý không bắt buộc, do \
người soạn từ nguyên văn luật; câu trả lời của hệ thống; nguyên văn TẤT CẢ các khoản đã \
đưa cho hệ thống (khoản nào hệ thống trích dẫn thì có ghi "ĐÃ TRÍCH DẪN"); và nguyên văn \
các Điều/Khoản mà lời văn câu trả lời viết số ra.

Làm lần lượt:

1. points - với TỪNG ý bắt buộc, đúng thứ tự và đủ số lượng, một phần tử gồm:
   - index: số thứ tự của ý.
   - status:
     "covered": câu trả lời có nêu ý này và nêu đúng. Diễn đạt khác vẫn được, nhưng con \
số, thời hạn, điều kiện và chủ thể phải khớp.
     "missing": câu trả lời không nêu ý này, nêu chung chung đến mức người hỏi không \
biết được ý đó, hoặc chỉ nêu được một phần của ý.
     "wrong": câu trả lời có nêu nhưng nêu sai: sai số, sai thời hạn, sai điều kiện, nhầm \
chủ thể (ví dụ nhầm người lao động với người sử dụng lao động), hoặc đảo ngược quyền và \
nghĩa vụ.
   - note: một câu ngắn chỉ ra chỗ tương ứng trong câu trả lời, hoặc ghi "không có".

2. extra_claims - NGOÀI các ý bắt buộc ở mục 1, những thông tin câu trả lời CÓ nói mà \
không ổn. Mỗi phần tử gồm claim (trích ngắn câu đó) và kind:
   "unsupported": không có trong các khoản đã đưa cho hệ thống, nhưng không trái luật \
(không mâu thuẫn với đáp án mẫu, với ý không bắt buộc, hay với nguyên văn các khoản).
   "wrong": sai hoặc trái với luật: mâu thuẫn với đáp án mẫu, với một ý không bắt buộc, \
hoặc với nguyên văn các khoản được cung cấp.
   Thông tin thêm có trong các khoản đã đưa cho hệ thống và đúng thì không đưa vào đây. \
Chỉ xét những gì câu trả lời nói ra; câu trả lời thiếu ý không phải lỗi ở mục này. Mảng \
rỗng nếu không có.

3. citation_unsupported - các khẳng định của câu trả lời (kể cả các ý bắt buộc) mà các \
khoản ĐÃ TRÍCH DẪN không ủng hộ, kể cả khi khẳng định đó có trong một khoản khác đã \
đưa cho hệ thống hoặc đúng ngoài đời. Mảng rỗng nếu mọi khẳng định đều có căn cứ trong \
các khoản đã trích dẫn.

4. references_match - với từng Điều/Khoản mà lời văn câu trả lời viết số ra, nội dung câu \
trả lời gán cho nó có đúng với nguyên văn của chính Điều/Khoản đó không:
   - "yes": tất cả đều khớp.
   - "no": có ít nhất một Điều/Khoản bị gán sai nội dung hoặc không tồn tại.
   - "none": lời văn không viết số Điều/Khoản nào.

5. explanation - tóm tắt ngắn gọn bằng tiếng Việt.

Ý không bắt buộc: câu trả lời thiếu cũng không sao; nếu có nêu mà nêu sai thì đưa vào \
extra_claims với kind "wrong". Không trừ điểm vì cách diễn đạt khác hay vì có thêm chi \
tiết đúng. Chỉ dựa vào nội dung được cung cấp."""

JUDGE_RULE_V3 = """

Điều kiện đã có sẵn trong câu hỏi thì câu trả lời không cần nhắc lại: khi xét một ý \
bắt buộc, phần điều kiện mà chính câu hỏi đã nêu được coi như câu trả lời đã nêu; chỉ \
xét phần còn lại của ý."""

JUDGE_SYSTEM_PROMPT = JUDGE_SYSTEM_PROMPT_V2 + JUDGE_RULE_V3
JUDGE_PROMPTS = {2: JUDGE_SYSTEM_PROMPT_V2, 3: JUDGE_SYSTEM_PROMPT}

POINT_STATUSES = ("covered", "missing", "wrong")
EXTRA_KINDS = ("unsupported", "wrong")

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
        "extra_claims": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "claim": {"type": "string"},
                    "kind": {"type": "string", "enum": list(EXTRA_KINDS)},
                },
                "required": ["claim", "kind"],
                "additionalProperties": False,
            },
        },
        "citation_unsupported": {"type": "array", "items": {"type": "string"}},
        "references_match": {"type": "string", "enum": ["yes", "no", "none"]},
        "explanation": {"type": "string"},
    },
    "required": [
        "points",
        "extra_claims",
        "citation_unsupported",
        "references_match",
        "explanation",
    ],
    "additionalProperties": False,
}


class PointOutput(BaseModel):
    index: int
    status: Literal["covered", "missing", "wrong"]
    note: str


class ExtraClaim(BaseModel):
    claim: str
    kind: Literal["unsupported", "wrong"]


class JudgeOutput(BaseModel):
    points: list[PointOutput]
    extra_claims: list[ExtraClaim]
    citation_unsupported: list[str]
    references_match: Literal["yes", "no", "none"]
    explanation: str


def correctness_of(statuses: list[str], wrong_claims: list[str]) -> str:
    """Correct = every required point covered and nothing wrong; partial = a point is
    missing (and nothing wrong); incorrect = a point or an extra claim is wrong."""
    if "wrong" in statuses or wrong_claims:
        return "incorrect"
    if "missing" in statuses:
        return "partial"
    return "correct"


@dataclass(frozen=True)
class Verdict:
    """correctness is derived from the per-point statuses and the wrong extra claims
    (correctness_of); faithful means no extra claim of either kind (an omission never
    makes an answer unfaithful); citation_supported means the cited clauses support
    every claim. wrong_claims / unsupported_claims are the extra claims by kind."""

    correctness: str
    faithful: bool
    citation_supported: bool
    references_match: str
    explanation: str
    points: list[dict]
    extra_claims: list[dict]
    wrong_claims: list[str]
    unsupported_claims: list[str]
    citation_unsupported: list[str]
    required_covered: int
    required_total: int
    model: str
    input_tokens: int
    output_tokens: int
    cached: bool
    judge_version: int = JUDGE_VERSION
    # What reconcile_points changed in the judge's per-point list (empty: nothing).
    point_fixes: tuple[str, ...] = ()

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
    context: list[Chunk],
    cited_ids: list[str],
    referenced: list[tuple[Ref, Chunk | None]],
) -> str:
    """`context`: every clause given to the answer model, in rank order; `cited_ids`:
    the ones the answer cites (marked "ĐÃ TRÍCH DẪN")."""
    required = "\n".join(f"{n}. {p}" for n, p in enumerate(required_points, 1))
    optional = "\n".join(f"- {p}" for p in optional_points) or "(không có)"
    cited = set(cited_ids)
    blocks = [
        ("[ĐÃ TRÍCH DẪN] " if c.chunk_id in cited else "") + _clause_block(c) for c in context
    ]
    context_txt = "\n\n".join(blocks) or "(không có khoản nào)"
    shown = {c.chunk_id for c in context}
    cited_list = ", ".join(cited_ids) if cited_ids else "(không trích dẫn khoản nào)"
    stray = [i for i in cited_ids if i not in shown]
    if stray:
        cited_list += f" (không nằm trong các khoản đã đưa: {', '.join(stray)})"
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
        f"<khoan_dua_cho_he_thong>\n{context_txt}\n</khoan_dua_cho_he_thong>\n\n"
        f"<khoan_duoc_trich_dan>{cited_list}</khoan_duoc_trich_dan>\n\n"
        f"<dieu_khoan_nhac_trong_loi_van>\n{refs_txt}\n</dieu_khoan_nhac_trong_loi_van>"
    )


# Lowest first: when the judge gives one point several verdicts, the lowest one counts.
_POINT_ORDER = {"wrong": 0, "missing": 1, "covered": 2}


def reconcile_points(
    points: list[PointOutput], n_required: int
) -> tuple[list[PointOutput], list[str]]:
    """Matches the judge's per-point verdicts to the required points by their index (a
    general rule, not tied to any question):

    - an index given more than once keeps its lowest verdict (wrong < missing < covered);
    - an index outside 1..n_required is dropped and logged;
    - a required index with no verdict is an error (LLMSchemaError, the output retried).

    Returns the verdicts in index order and a note per change made."""
    fixes: list[str] = []
    by_index: dict[int, PointOutput] = {}
    for p in points:
        if not 1 <= p.index <= n_required:
            fixes.append(f"dropped point {p.index} (only {n_required} required points)")
            log.warning("judge gave unknown point %d of %d; dropped", p.index, n_required)
            continue
        old = by_index.get(p.index)
        if old is None:
            by_index[p.index] = p
            continue
        keep = p if _POINT_ORDER[p.status] < _POINT_ORDER[old.status] else old
        fixes.append(f"point {p.index} given twice ({old.status}, {p.status}); kept {keep.status}")
        log.warning("judge gave point %d twice; kept the lower verdict", p.index)
        by_index[p.index] = keep
    missing = [i for i in range(1, n_required + 1) if i not in by_index]
    if missing:
        got = [p.index for p in points]
        raise LLMSchemaError(
            f"points {got} do not match the {n_required} required points (missing {missing})"
        )
    return [by_index[i] for i in range(1, n_required + 1)], fixes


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
            try:
                points, fixes = reconcile_points(out.points, n_required)
            except LLMSchemaError as e:
                last_error = str(e)
                log.warning("judge %s (attempt %d)", e, attempt + 1)
                continue
            statuses = [p.status for p in points]
            wrong = [e.claim for e in out.extra_claims if e.kind == "wrong"]
            return Verdict(
                correctness=correctness_of(statuses, wrong),
                faithful=not out.extra_claims,
                citation_supported=not out.citation_unsupported,
                references_match=out.references_match,
                explanation=out.explanation,
                points=[p.model_dump() for p in points],
                extra_claims=[e.model_dump() for e in out.extra_claims],
                wrong_claims=wrong,
                unsupported_claims=[e.claim for e in out.extra_claims if e.kind == "unsupported"],
                citation_unsupported=list(out.citation_unsupported),
                required_covered=statuses.count("covered"),
                required_total=n_required,
                model=resp.model,
                input_tokens=tokens_in,
                output_tokens=tokens_out,
                cached=resp.cached,
                point_fixes=tuple(fixes),
            )
        raise LLMSchemaError(f"judge output did not match its schema ({last_error})")


def valid_judge_text(text: str) -> bool:
    try:
        JudgeOutput.model_validate_json(text)
    except ValueError:
        return False
    return True
