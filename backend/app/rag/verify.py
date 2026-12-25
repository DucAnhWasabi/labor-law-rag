"""Answer verification (G3, ADR 0016): one more LLM call checks the draft answer idea by
idea before it is returned.

The verifier splits the draft into ideas. For each idea it gives:

- `text`: the idea as written in the draft (copied verbatim);
- `chunk_id` and `quote`: the clause it rests on and a verbatim sentence of that clause;
- `situation`: "specific" (the clause is about the situation asked), "general" (a general
  rule that applies to it) or "not_applicable". A clause that itself hands a special case
  to another text (a Government decree, a Minister...) gives no answer for that case;
- `polarity_ok`: the idea keeps the clause's meaning of permitted / forbidden /
  mandatory, read together with the article title and lead-in;
- `answers_question`: the idea answers what was asked (not only related information).

The backend then checks what code can check: the chunk is in the context, the quote is
verbatim in the chunk (whitespace and case aside), the idea's text is verbatim in the
draft. An idea is kept when every check holds and the verifier said situation is not
"not_applicable" and polarity_ok. If no kept idea answers the question, the answer is a
refusal saying the Code does not settle the question. Otherwise the final answer is made
of the kept ideas only, in draft order (the draft itself when nothing was dropped), so
no new information is written; its citations are the kept ideas' clauses.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import asdict, dataclass, field

from pydantic import BaseModel, ValidationError

from app.law.chunks import Chunk
from app.providers import ChatMessage, LLMProvider, LLMSchemaError

log = logging.getLogger(__name__)

VERIFY_VERSION = 1
SCHEMA_RETRIES = 1
SITUATIONS = ("specific", "general", "not_applicable")

MSG_NOT_SPECIFIED = (
    "Bộ luật Lao động không quy định cụ thể điều được hỏi trong các điều khoản tìm được, nên "
    "hệ thống không đưa ra câu trả lời."
)

VERIFY_SYSTEM_PROMPT = """\
Bạn kiểm tra bản nháp câu trả lời của một hệ thống hỏi đáp về Bộ luật Lao động Việt Nam \
trước khi bản nháp được gửi cho người hỏi.
Bạn nhận: câu hỏi; bản nháp; nguyên văn các khoản đã đưa cho hệ thống, nhóm theo Điều \
(mỗi Điều có tiêu đề, câu dẫn nếu có; mỗi khoản có mã id).

Tách bản nháp thành từng ý: mỗi ý là một khẳng định pháp lý (một quyền, nghĩa vụ, điều \
kiện, giới hạn, ngoại lệ, thủ tục hoặc hệ quả). Không bỏ sót ý nào của bản nháp. Với \
mỗi ý trả về:

- text: chép NGUYÊN VĂN đoạn của bản nháp nêu ý đó, đúng từng chữ và dấu, không sửa, \
không thêm, không tóm tắt.
- chunk_id: mã id của khoản làm căn cứ cho ý. Ý không có căn cứ trong các khoản thì để "".
- quote: chép NGUYÊN VĂN một câu hoặc một đoạn của khoản đó ủng hộ ý, đúng từng chữ. \
Không có căn cứ thì để "".
- situation:
  "specific": khoản nói đúng tình huống, đối tượng mà câu hỏi hỏi.
  "general": khoản là quy định chung và áp dụng được cho tình huống được hỏi.
  "not_applicable": khoản không áp dụng được cho tình huống được hỏi. Nếu chính khoản \
đó, hoặc Điều chứa nó, giao một trường hợp đặc thù cho văn bản khác quy định (Chính phủ, \
Bộ trưởng, luật khác...) và câu hỏi hỏi đúng trường hợp đặc thù ấy, thì chọn \
"not_applicable": không được suy ra đáp án cho trường hợp đặc thù từ quy định chung.
- polarity_ok: true nếu ý giữ đúng nghĩa cho phép, cấm hay bắt buộc của khoản, có đọc cùng \
tiêu đề Điều và câu dẫn; false nếu ý biến điều bị cấm thành được phép, điều bắt buộc thành \
tùy chọn, hoặc ngược lại.
- answers_question: true nếu ý trả lời đúng điều câu hỏi hỏi; false nếu ý chỉ là thông \
tin liên quan, hoặc trả lời một điều khác với điều được hỏi.
- reason: một câu ngắn bằng tiếng Việt giải thích các nhận định trên.

Chỉ dựa vào câu hỏi, bản nháp và các khoản được cung cấp."""

VERIFY_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "ideas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "chunk_id": {"type": "string"},
                    "quote": {"type": "string"},
                    "situation": {"type": "string", "enum": list(SITUATIONS)},
                    "polarity_ok": {"type": "boolean"},
                    "answers_question": {"type": "boolean"},
                    "reason": {"type": "string"},
                },
                "required": [
                    "text",
                    "chunk_id",
                    "quote",
                    "situation",
                    "polarity_ok",
                    "answers_question",
                    "reason",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["ideas"],
    "additionalProperties": False,
}


class _Idea(BaseModel):
    text: str
    chunk_id: str
    quote: str
    situation: str
    polarity_ok: bool
    answers_question: bool
    reason: str


class _Out(BaseModel):
    ideas: list[_Idea]


@dataclass
class Idea:
    text: str
    chunk_id: str
    quote: str
    situation: str
    polarity_ok: bool
    answers_question: bool
    reason: str
    kept: bool = False
    dropped_because: list[str] = field(default_factory=list)


@dataclass
class Verification:
    draft: str
    draft_citations: list[str]
    ideas: list[Idea]
    refused: bool
    answer: str
    citations: list[str]
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cached: bool = False
    version: int = VERIFY_VERSION

    @property
    def dropped(self) -> list[Idea]:
        return [i for i in self.ideas if not i.kept]

    def as_dict(self) -> dict:
        return asdict(self)


_QUOTES = str.maketrans(
    {"\u201c": '"', "\u201d": '"', "\u2018": "'", "\u2019": "'", "\u2013": "-", "\u2014": "-"}
)


def norm(text: str) -> str:
    """For verbatim checks: NFC, typographic quotes and dashes folded, whitespace
    collapsed, lower case; leading list markers and trailing punctuation dropped."""
    t = unicodedata.normalize("NFC", text).translate(_QUOTES).lower()
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"^(?:[-*•]|\d+[.)]|[a-zđ][.)])\s+", "", t)
    return t.strip(" .;:,")


def build_verify_message(context: str, question: str, draft: str) -> str:
    return (
        f"<ngu_canh>\n{context}\n</ngu_canh>\n\n"
        f"<cau_hoi>{question}</cau_hoi>\n\n"
        f"<ban_nhap>\n{draft}\n</ban_nhap>"
    )


def check(ideas: list[Idea], draft: str, chunks: dict[str, Chunk]) -> None:
    """Sets kept / dropped_because on each idea (code checks and the verifier's verdicts)."""
    d = norm(draft)
    for i in ideas:
        why = []
        c = chunks.get(i.chunk_id)
        if c is None:
            why.append("chunk_not_in_context")
        elif not norm(i.quote) or norm(i.quote) not in norm(f"{c.heading} {c.intro} {c.content}"):
            why.append("quote_not_in_chunk")
        if not norm(i.text) or norm(i.text) not in d:
            why.append("text_not_in_draft")
        if i.situation == "not_applicable":
            why.append("not_applicable")
        if not i.polarity_ok:
            why.append("polarity")
        i.dropped_because = why
        i.kept = not why


def compose(draft: str, ideas: list[Idea]) -> str:
    """The draft when no idea was dropped; else the kept ideas in draft order."""
    if all(i.kept for i in ideas):
        return draft
    d = norm(draft)
    kept = sorted((i for i in ideas if i.kept), key=lambda i: d.find(norm(i.text)))
    out: list[str] = []
    for i in kept:
        t = i.text.strip()
        if t not in out:
            out.append(t)
    return "\n".join(out)


class Verifier:
    def __init__(self, llm: LLMProvider, max_tokens: int = 16000) -> None:
        self.llm = llm
        self.max_tokens = max_tokens

    def verify(
        self,
        question: str,
        draft: str,
        draft_citations: list[str],
        context: str,
        chunks: dict[str, Chunk],
    ) -> tuple[Verification, float]:
        """Returns the verification and the pacing wait (ms) of the calls."""
        messages = [
            ChatMessage(role="user", content=build_verify_message(context, question, draft))
        ]
        tokens_in = tokens_out = 0
        wait = 0.0
        last = ""
        for attempt in range(1 + SCHEMA_RETRIES):
            try:
                resp = self.llm.generate(
                    VERIFY_SYSTEM_PROMPT,
                    messages,
                    json_schema=VERIFY_SCHEMA,
                    max_tokens=self.max_tokens,
                )
            except LLMSchemaError as e:
                wait += getattr(e, "pacing_wait_ms", 0.0)
                last = str(e)
                log.warning("verifier schema error (attempt %d): %s", attempt + 1, last)
                continue
            wait += resp.pacing_wait_ms
            tokens_in += resp.input_tokens
            tokens_out += resp.output_tokens
            try:
                out = _Out.model_validate_json(resp.text)
            except ValidationError as e:
                last = f"{e.error_count()} validation error(s)"
                log.warning("verifier output fails the schema (attempt %d): %s", attempt + 1, last)
                continue
            ideas = [Idea(**i.model_dump()) for i in out.ideas]
            check(ideas, draft, chunks)
            answering = [i for i in ideas if i.kept and i.answers_question]
            if not answering:
                answer, citations, refused = MSG_NOT_SPECIFIED, [], True
            else:
                answer = compose(draft, ideas)
                citations = list(dict.fromkeys(i.chunk_id for i in ideas if i.kept))
                refused = False
            v = Verification(
                draft=draft,
                draft_citations=list(draft_citations),
                ideas=ideas,
                refused=refused,
                answer=answer,
                citations=citations,
                model=resp.model,
                input_tokens=tokens_in,
                output_tokens=tokens_out,
                cached=resp.cached,
            )
            return v, wait
        raise LLMSchemaError(
            f"verifier output did not match its schema after {1 + SCHEMA_RETRIES} attempts ({last})"
        )
