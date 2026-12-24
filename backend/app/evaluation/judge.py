"""LLM judge: correctness against the reference answer, faithfulness to the cited
clauses, and whether each Điều/Khoản named in the answer text says what the answer
attributes to it.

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


JUDGE_SYSTEM_PROMPT = """\
Bạn là người chấm điểm cho một hệ thống hỏi đáp về Bộ luật Lao động Việt Nam.
Bạn nhận: câu hỏi, đáp án mẫu (do người soạn từ nguyên văn luật), câu trả lời của hệ \
thống, nguyên văn các khoản mà hệ thống đã trích dẫn, và nguyên văn các Điều/Khoản mà \
lời văn câu trả lời có nhắc tới.

Chấm ba tiêu chí, độc lập với nhau:

1. correctness - so với đáp án mẫu:
   - "correct": nêu đủ các ý chính của đáp án mẫu (con số, thời hạn, điều kiện, chủ thể \
được áp dụng) và không có ý nào sai.
   - "partial": đúng một phần, thiếu ý chính, hoặc có ý phụ sai.
   - "incorrect": sai ý chính, nhầm chủ thể (ví dụ nhầm người lao động với người sử dụng \
lao động), hoặc không trả lời câu hỏi.
   Không trừ điểm vì cách diễn đạt khác hay vì có thêm chi tiết đúng.

2. faithful - mọi khẳng định trong câu trả lời đều được nguyên văn các khoản đã trích dẫn \
hỗ trợ. Khẳng định không có trong các khoản đó (kể cả khi đúng ngoài đời) thì faithful \
là false.

3. references_match - với từng Điều/Khoản mà lời văn câu trả lời nhắc tới, nội dung câu \
trả lời gán cho nó có đúng với nguyên văn của chính Điều/Khoản đó không:
   - "yes": tất cả đều khớp.
   - "no": có ít nhất một Điều/Khoản bị gán sai nội dung hoặc không tồn tại.
   - "none": lời văn không nhắc số Điều/Khoản nào.

Chỉ dựa vào nội dung được cung cấp. Viết explanation ngắn gọn bằng tiếng Việt, nêu lý do \
cho từng tiêu chí."""

JUDGE_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "explanation": {"type": "string"},
        "correctness": {"type": "string", "enum": ["correct", "partial", "incorrect"]},
        "faithful": {"type": "boolean"},
        "references_match": {"type": "string", "enum": ["yes", "no", "none"]},
    },
    "required": ["explanation", "correctness", "faithful", "references_match"],
    "additionalProperties": False,
}


class JudgeOutput(BaseModel):
    explanation: str
    correctness: Literal["correct", "partial", "incorrect"]
    faithful: bool
    references_match: Literal["yes", "no", "none"]


@dataclass(frozen=True)
class Verdict:
    correctness: str
    faithful: bool
    references_match: str
    explanation: str
    model: str
    input_tokens: int
    output_tokens: int
    cached: bool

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
    answer: str,
    cited: list[Chunk],
    referenced: list[tuple[Ref, Chunk | None]],
) -> str:
    cited_txt = "\n\n".join(_clause_block(c) for c in cited) or "(không trích dẫn khoản nào)"
    ref_lines = []
    for ref, chunk in referenced:
        if chunk is None:
            ref_lines.append(f"- {ref}: KHÔNG TỒN TẠI trong Bộ luật")
        else:
            ref_lines.append(_clause_block(chunk))
    refs_txt = "\n\n".join(ref_lines) or "(lời văn không nhắc số Điều/Khoản nào)"
    return (
        f"<cau_hoi>{question}</cau_hoi>\n\n"
        f"<dap_an_mau>{reference_answer}</dap_an_mau>\n\n"
        f"<cau_tra_loi>{answer}</cau_tra_loi>\n\n"
        f"<khoan_duoc_trich_dan>\n{cited_txt}\n</khoan_duoc_trich_dan>\n\n"
        f"<dieu_khoan_nhac_trong_loi_van>\n{refs_txt}\n</dieu_khoan_nhac_trong_loi_van>"
    )


class Judge:
    def __init__(self, llm: LLMProvider, *, max_tokens: int = 4000) -> None:
        self.llm = llm
        self.max_tokens = max_tokens

    def grade(self, message: str) -> Verdict:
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
            return Verdict(
                correctness=out.correctness,
                faithful=out.faithful,
                references_match=out.references_match,
                explanation=out.explanation,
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
