"""G3 answer check (ADR 0016): ideas kept only when the clause is in the context, the
quote is verbatim in it, the text is verbatim in the draft, the clause applies and the
polarity holds; no kept idea that answers the question -> refusal; the final answer is
made of kept ideas only. Synthetic texts, not from the eval set."""

import datetime as dt
import json

import pytest

from app.config import Settings
from app.law.chunks import build_chunks
from app.law.loader import load_law
from app.providers import LLMResponse
from app.providers.fake import FakeEmbedding
from app.rag import verify as vf
from app.rag.pipeline import AskPipeline
from app.rag.retrieval import ScoredChunk

AS_OF = dt.date(2026, 12, 24)
DRAFT = (
    "Theo Khoản 2 Điều 25, thời gian thử việc không quá 60 ngày đối với công việc có chức "
    "danh nghề nghiệp cần trình độ chuyên môn, kỹ thuật từ cao đẳng trở lên. Tiền lương "
    "thử việc ít nhất phải bằng 85% mức lương của công việc đó (Điều 26)."
)
IDEA_60 = "thời gian thử việc không quá 60 ngày đối với công việc có chức danh nghề nghiệp"
IDEA_85 = "Tiền lương thử việc ít nhất phải bằng 85% mức lương của công việc đó"


@pytest.fixture(scope="module")
def corpus():
    loaded = load_law(Settings().law_raw_dir)
    return {c.chunk_id: c for c in build_chunks(loaded.law, loaded.meta)}, loaded.meta


def _idea(text, cid, quote, situation="specific", polarity=True, answers=True):
    return {
        "text": text,
        "chunk_id": cid,
        "quote": quote,
        "situation": situation,
        "polarity_ok": polarity,
        "answers_question": answers,
        "reason": "r",
    }


GOOD = [
    _idea(IDEA_60, "d25-k2", "Không quá 60 ngày đối với công việc có chức danh nghề nghiệp"),
    _idea(IDEA_85, "d26", "ít nhất phải bằng 85% mức lương của công việc đó", answers=False),
]


class SeqLLM:
    """Returns the scripted outputs in order; records the system prompts."""

    def __init__(self, *outputs):
        self.outputs = [json.dumps(o, ensure_ascii=False) for o in outputs]
        self.systems = []

    def generate(self, system, messages, *, json_schema=None, max_tokens=1024):
        self.systems.append(system)
        return LLMResponse(
            text=self.outputs.pop(0),
            input_tokens=100,
            output_tokens=20,
            model="scripted",
            stop_reason="end_turn",
        )


def _verify(corpus, ideas):
    chunks, _ = corpus
    v, _ = vf.Verifier(SeqLLM({"ideas": ideas})).verify(
        "Q?", DRAFT, ["d25-k2"], "ctx", {k: chunks[k] for k in ("d25-k2", "d26")}
    )
    return v


def test_all_kept_returns_the_draft_verbatim(corpus) -> None:
    v = _verify(corpus, GOOD)
    assert not v.refused and v.answer == DRAFT and v.citations == ["d25-k2", "d26"]
    assert v.dropped == []


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        (
            _idea(IDEA_85, "d26", "ít nhất phải bằng 90% mức lương", answers=False),
            "quote_not_in_chunk",
        ),
        (_idea(IDEA_85, "d999", "ít nhất phải bằng 85%", answers=False), "chunk_not_in_context"),
        (_idea("Tiền lương thử việc bằng 100%", "d26", "85%", answers=False), "text_not_in_draft"),
        (_idea(IDEA_85, "d26", "85% mức lương", situation="not_applicable"), "not_applicable"),
        (_idea(IDEA_85, "d26", "85% mức lương", polarity=False), "polarity"),
    ],
)
def test_failing_idea_is_dropped_and_answer_made_of_kept_ideas(corpus, bad, reason) -> None:
    v = _verify(corpus, [GOOD[0], bad])
    assert [i.dropped_because for i in v.dropped] == [[reason]]
    assert not v.refused and v.answer == IDEA_60 and v.citations == ["d25-k2"]
    assert "85%" not in v.answer  # nothing from the dropped idea, nothing new


def test_no_kept_idea_answering_the_question_refuses(corpus) -> None:
    ideas = [
        _idea(IDEA_60, "d25-k2", "Không quá 60 ngày", situation="not_applicable"),
        GOOD[1],  # kept, but does not answer what was asked
    ]
    v = _verify(corpus, ideas)
    assert v.refused and v.answer == vf.MSG_NOT_SPECIFIED and v.citations == []


def test_norm_ignores_whitespace_case_quotes_and_list_markers() -> None:
    assert vf.norm("- Ít  nhất\n45 ngày;") == vf.norm("ít nhất 45 ngày")
    assert vf.norm("a) \u201cbáo trước\u201d") == vf.norm('"báo trước"')


def test_prompt_has_no_eval_text_and_states_the_rules() -> None:
    p = vf.VERIFY_SYSTEM_PROMPT
    for rule in ("NGUYÊN VĂN", "not_applicable", "câu dẫn", "answers_question", "polarity_ok"):
        assert rule in p
    data = Settings().eval_dir / "datasets"
    for name in ("qa_v2.jsonl", "qa_v3.jsonl"):
        for line in (data / name).read_text("utf-8").splitlines():
            q = json.loads(line)["question"]
            assert q not in p


def test_pipeline_runs_the_check_after_the_draft(corpus) -> None:
    chunks, meta = corpus

    class Retr:
        def search(self, vector, k):
            return [
                ScoredChunk(chunk=chunks[c], score=0.9, rank=n + 1)
                for n, c in enumerate(["d25-k2", "d26"])
            ]

    draft = {"answer": DRAFT, "citations": ["d25-k2", "d26"], "refused": False}
    llm = SeqLLM(draft, {"ideas": [GOOD[0], _idea(IDEA_85, "d26", "x", answers=False)]})
    p = AskPipeline(
        embedder=FakeEmbedding(16),
        retriever=Retr(),
        llm=llm,
        meta=meta,
        verifier=vf.Verifier(llm),
    )
    r = p.ask("Q?", AS_OF)
    assert llm.systems[1] == vf.VERIFY_SYSTEM_PROMPT
    assert not r.refused and r.answer == IDEA_60
    assert [c.chunk_id for c in r.citations] == ["d25-k2"]
    assert r.verification["ideas"][1]["dropped_because"] == ["quote_not_in_chunk"]
    assert r.verification["draft"] == DRAFT
    assert r.verify_usage.input_tokens == 100 and r.latency_ms.verify_ms >= 0

    llm2 = SeqLLM(
        draft, {"ideas": [_idea(IDEA_60, "d25-k2", "60 ngày", situation="not_applicable")]}
    )
    p2 = AskPipeline(
        embedder=FakeEmbedding(16),
        retriever=Retr(),
        llm=llm2,
        meta=meta,
        verifier=vf.Verifier(llm2),
    )
    r2 = p2.ask("Q?", AS_OF)
    assert r2.refused and r2.refusal_reason == "not_specified"
