"""Write frontend/src/sample/samples.json: sample data for the UI (dev server only).

    backend/.venv/Scripts/python scripts/make_ui_samples.py      # from the repo root

The responses come from the real API code. All law text is what the parser reads from the
.docx. Only two things are scripted: which clauses retrieval returns (the top results of
the real index for these questions) and the text of the answer. No LLM is called.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.law.chunks import build_chunks  # noqa: E402
from app.law.loader import load_law  # noqa: E402
from app.main import create_app  # noqa: E402
from app.providers import LLMResponse  # noqa: E402
from app.providers.fake import FakeEmbedding  # noqa: E402
from app.rag.articles import InMemoryArticleStore  # noqa: E402
from app.rag.pipeline import AskPipeline  # noqa: E402
from app.rag.retrieval import ScoredChunk  # noqa: E402

OUT = ROOT / "frontend" / "src" / "sample" / "samples.json"

# name -> question, date, retrieved clauses, scripted LLM output
CASES = {
    "answer": (
        "Công ty có được trừ lương khi nhân viên làm hỏng thiết bị không?",
        "2026-12-28",
        ["d102-k1", "d129-k1", "d102-k3"],
        {
            "answer": "Có, nhưng chỉ để bồi thường thiệt hại do làm hư hỏng dụng cụ, thiết bị, "
            "tài sản của công ty (Khoản 1 Điều 102).\n"
            "Nếu thiệt hại không nghiêm trọng, do sơ suất và có giá trị không quá 10 tháng lương "
            "tối thiểu vùng thì mức bồi thường nhiều nhất là 03 tháng tiền lương (Khoản 1 Điều "
            "129).\n"
            "Mỗi tháng không được trừ quá 30% tiền lương thực trả sau khi trích nộp bảo hiểm và "
            "thuế thu nhập cá nhân (Khoản 3 Điều 102).",
            "citations": ["d102-k1", "d129-k1", "d102-k3"],
            "refused": False,
        },
    ),
    "warning": (
        "Công ty tạm ngừng việc vì mất điện thì trả lương thế nào?",
        "2027-03-15",
        ["d99-k3", "d99-k1", "d99-k2"],
        {
            "answer": "Hai bên thỏa thuận về tiền lương ngừng việc. Nếu ngừng việc từ 14 ngày làm "
            "việc trở xuống thì tiền lương được thỏa thuận không thấp hơn mức lương tối thiểu "
            "(Khoản 3 Điều 99).",
            "citations": ["d99-k3"],
            "refused": False,
        },
    ),
    "refusal": (
        "Mức đóng bảo hiểm xã hội bắt buộc là bao nhiêu phần trăm tiền lương?",
        "2026-12-28",
        ["d102-k3", "d168-k1", "d168-k3"],
        {
            "answer": "Bộ luật Lao động chỉ quy định người sử dụng lao động và người lao động phải "
            "tham gia bảo hiểm xã hội bắt buộc, không nêu tỷ lệ phần trăm phải đóng.",
            "citations": [],
            "refused": True,
        },
    ),
    "version": (
        "Công ty tạm ngừng việc vì mất điện thì trả lương thế nào?",
        "2020-06-01",
        [],
        {},
    ),
}


class Scripted:
    """Retriever and LLM in one: returns what the current case says."""

    def __init__(self, chunks) -> None:
        self.by_id = {c.chunk_id: c for c in chunks}
        self.ids: list[str] = []
        self.reply: dict = {}

    def search(self, vector, k):
        return [ScoredChunk(self.by_id[i], 0.0, r) for r, i in enumerate(self.ids, start=1)]

    def generate(self, system, messages, *, json_schema=None, max_tokens=1024):
        return LLMResponse(json.dumps(self.reply, ensure_ascii=False), 0, 0, "sample", "end_turn")


def main() -> int:
    settings = Settings(ask_rate_per_minute=0, ask_rate_per_day=0, answer_cache_ttl_seconds=0)
    loaded = load_law(settings.law_raw_dir)
    chunks = build_chunks(loaded.law, loaded.meta)
    stub = Scripted(chunks)
    app = create_app(load_pipeline=False, settings=settings)
    app.state.articles = InMemoryArticleStore(chunks)
    app.state.pipeline = AskPipeline(
        embedder=FakeEmbedding(8), retriever=stub, llm=stub, meta=loaded.meta
    )
    out: dict = {"answers": {}, "articles": {}}
    with TestClient(app) as client:
        out["meta"] = client.get("/meta").json()
        numbers = set()
        for name, (question, as_of, ids, reply) in CASES.items():
            stub.ids, stub.reply = ids, reply
            r = client.post("/ask", json={"question": question, "as_of": as_of})
            r.raise_for_status()
            body = r.json()
            # Not used by the UI, and different on every run.
            for key in ("latency_ms", "llm_usage", "retrieval", "config_version"):
                body.pop(key)
            body["answer_id"] = f"00000000-0000-4000-8000-{len(out['answers']):012d}"
            out["answers"][name] = body
            numbers |= {c["article"] for c in body["citations"] + body["nearest"]}
        for n in sorted(numbers):
            out["articles"][n] = client.get(f"/articles/{n}").json()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", "utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(CASES)} answers, articles {sorted(numbers)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
