"""Retrieval check without the embedding model: precomputed vectors against the frozen top-8.

    python -m app.evaluation.vectors build    # needs bge-m3 and the ingested database
    python -m app.evaluation.vectors load     # ingest the Code into DATABASE_URL from the file
    python -m app.evaluation.vectors check [--out FILE]

`eval/vectors/bge-m3-dev.npz` holds the vectors of every searchable chunk (as stored by the
ingestion) and of the dev questions, each under the sha256 of the text it was made from.
A chunk whose text changed has no vector, so `load` fails instead of using an old one.

`check` sends each question vector to the database the API uses, through the same retriever,
and compares the top-8 (ids, order, scores to 1e-4) with the frozen run. Exit code 1 if
anything differs. Used by CI and after a restore (scripts/restore.sh). Dev split only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_engine
from app.evaluation import dataset as ds
from app.evaluation import report
from app.law.chunks import build_chunks
from app.law.loader import load_law
from app.providers import EmbeddingIdentity
from app.rag.ingest import _sha, ingest
from app.rag.retrieval import PgVectorRetriever
from app.rag.store import ChunkRow

RUN_ID = "20261225-g0-dev-v3"
SCORE_TOLERANCE = 1e-4


def vector_file(eval_dir: Path) -> Path:
    return eval_dir / "vectors" / "bge-m3-dev.npz"


class PrecomputedEmbedding:
    """EmbeddingProvider that only knows the texts in the file."""

    def __init__(self, path: Path) -> None:
        import numpy as np

        with np.load(path, allow_pickle=False) as f:
            self.identity = EmbeddingIdentity(*(str(x) for x in f["identity"]))
            self._vectors = dict(zip((str(k) for k in f["sha256"]), f["vectors"], strict=True))
        self.dim = len(next(iter(self._vectors.values())))

    def embed(self, texts: list[str]) -> list[list[float]]:
        missing = [t for t in texts if _sha(t) not in self._vectors]
        if missing:
            raise KeyError(f"{len(missing)} text(s) have no precomputed vector: {missing[0][:80]}")
        return [self._vectors[_sha(t)].tolist() for t in texts]


def frozen_run(eval_dir: Path) -> tuple[dict[str, dict], dict[str, str]]:
    """(record per id, question per id) of the frozen dev run."""
    run = eval_dir / "runs" / RUN_ID
    config = json.loads((run / "config.json").read_text("utf-8"))
    if config["split"] != "dev":
        raise ValueError("only a dev run may be used here")
    records = report.last_records(report.load_records(run / "results.jsonl"))
    items = {i.id: i for i in ds.load(eval_dir / config["dataset"]) if i.split == "dev"}
    return records, {k: items[k].question for k in records}


def build(s: Settings) -> int:
    import numpy as np

    from app.providers import get_embedding_provider

    embedder = get_embedding_provider(s)
    _, questions = frozen_run(Path(s.eval_dir))
    with Session(get_engine()) as session:
        rows = session.execute(
            select(ChunkRow.embed_text_hash, ChunkRow.embedding)
            .where(ChunkRow.embedding.is_not(None))
            .order_by(ChunkRow.ordinal)
        ).all()
    vectors = {h: np.asarray(v, dtype=np.float32) for h, v in rows}
    # One at a time, as /ask does: padding in a batch can change the last bits.
    for q in questions.values():
        vectors[_sha(q)] = np.asarray(embedder.embed([q])[0], dtype=np.float32)
    path = vector_file(Path(s.eval_dir))
    path.parent.mkdir(parents=True, exist_ok=True)
    i = embedder.identity
    np.savez_compressed(
        path,
        identity=np.array([i.provider, i.model, i.revision]),
        sha256=np.array(list(vectors)),
        vectors=np.stack(list(vectors.values())),
    )
    print(f"wrote {path}: {len(rows)} chunks, {len(questions)} dev questions")
    return 0


def load(s: Settings) -> int:
    loaded = load_law(s.law_raw_dir)
    chunks = build_chunks(loaded.law, loaded.meta)
    with Session(get_engine()) as session:
        plan = ingest(session, chunks, PrecomputedEmbedding(vector_file(Path(s.eval_dir))))
    print(f"chunks={len(chunks)} written={len(plan.write)} embedded={len(plan.embed)}")
    return 0


def check(s: Settings, out: Path | None) -> int:
    eval_dir = Path(s.eval_dir)
    embedder = PrecomputedEmbedding(vector_file(eval_dir))
    records, questions = frozen_run(eval_dir)
    loaded = load_law(s.law_raw_dir)
    expected = len(build_chunks(loaded.law, loaded.meta))
    engine = get_engine()
    with Session(engine) as session:
        stored = session.scalar(select(func.count()).select_from(ChunkRow)) or 0
        database = session.scalar(select(func.current_database()))
        migration = session.scalar(text("SELECT version_num FROM alembic_version"))
    retriever = PgVectorRetriever(engine, embedder.identity)
    status = retriever.status()
    different, worst = [], 0.0
    for item_id, record in records.items():
        frozen = record["retrieval"]
        hits = retriever.search(embedder.embed([questions[item_id]])[0], s.retrieval_top_k)
        same_ids = [h.chunk.chunk_id for h in hits] == [f["chunk_id"] for f in frozen]
        diff = max(
            (abs(h.score - f["score"]) for h, f in zip(hits, frozen, strict=False)), default=1.0
        )
        worst = max(worst, diff)
        if not same_ids or diff > SCORE_TOLERANCE:
            different.append(item_id)
    ok = not different and status.ok and stored == expected and len(records) > 0
    result = {
        "checked_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "frozen_run": RUN_ID,
        "database": database,
        "migration": migration,
        "chunks_in_database": stored,
        "chunks_in_the_code": expected,
        "searchable_with_vector": f"{status.matching}/{status.searchable}",
        "dev_questions": len(records),
        "top_8_same": len(records) - len(different),
        "max_score_diff": round(worst, 6),
        "different": different,
        "ok": ok,
    }
    print(json.dumps(result, indent=1))
    if out is not None:
        out.write_text(json.dumps(result, indent=1) + "\n", "utf-8", newline="\n")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["build", "load", "check"])
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    s = get_settings()
    if args.command == "build":
        return build(s)
    if args.command == "load":
        return load(s)
    return check(s, args.out)


if __name__ == "__main__":
    sys.exit(main())
