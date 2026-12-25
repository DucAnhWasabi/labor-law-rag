"""Question-by-question check of drafted near_scope questions (mode C of quiz_web).

A near_scope question sounds like the Labour Code answers it, but the Code does not
settle it (it leaves it to another document, or says nothing). Drafted ones are added
unverified; for each, the reviewer answers "can the Code answer this question?":

    no      -> the item becomes verified and enters the eval set
    yes     -> pick the clause(s) that answer it; the item stays unverified
    partial -> the Code answers part of it (clauses optional); stays unverified
    unsure  -> stays unverified

Only "no" puts an item in the eval set (runs use verified items only). The drafted
notes carry the keywords searched over the whole Code (`[kw: a | b]`) and the nearest
clause(s) found (`nearest: d91-k4, d12-k3`); the page shows those clauses.

The keyword table (every keyword's matching clauses over the whole Code, and the
nearest clauses verbatim) is written by:

    python -m app.evaluation.near_review scan [--dataset PATH] [--out PATH]

Every answer is an entry in the item's log in the review progress file
(`<dataset>.review.json`, key `near_review`), written through `ReviewStore`; the
item's `verified` is always derived from its newest entry, so "back" removes the newest
entry of the whole review.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import replace
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation.dataset import EvalItem
from app.evaluation.review_store import ReviewError, ReviewStore, fold
from app.law.chunks import Chunk

KEY = "near_review"
NO, YES, PARTIAL, UNSURE = "no", "yes", "partial", "unsure"
VALUES = (NO, YES, PARTIAL, UNSURE)
LABELS = {
    NO: "Không",
    YES: "Có",
    PARTIAL: "Trả lời được một phần",
    UNSURE: "Không chắc",
}
_KW = re.compile(r"\[kw:\s*([^\]]+)\]")
_NEAREST = re.compile(r"nearest:\s*([\w\-]+(?:\s*,\s*[\w\-]+)*)")


def keywords(item: EvalItem) -> list[str]:
    m = _KW.search(item.notes)
    return [k.strip() for k in m.group(1).split("|") if k.strip()] if m else []


def nearest(item: EvalItem) -> list[str]:
    m = _NEAREST.search(item.notes)
    return [c.strip() for c in m.group(1).split(",")] if m else []


def phrase_hits(chunks: list[Chunk], phrase: str) -> list[Chunk]:
    """Clauses whose heading, lead-in or text contain the phrase (accents optional)."""
    q = " ".join(fold(phrase).split())
    return [c for c in chunks if q in " ".join(fold(f"{c.heading} {c.intro} {c.content}").split())]


def log_of(store: ReviewStore, item_id: str) -> list[dict]:
    return store.meta.get(item_id, {}).get(KEY, {}).get("log", [])


def decision(store: ReviewStore, item_id: str) -> dict | None:
    log = log_of(store, item_id)
    return log[-1] if log else None


def queue(store: ReviewStore) -> list[EvalItem]:
    """near_scope items not yet verified, or already reviewed here (dataset order)."""
    return [
        i for i in store.items if i.type == "near_scope" and (not i.verified or log_of(store, i.id))
    ]


def current(store: ReviewStore) -> EvalItem | None:
    return next((i for i in queue(store) if decision(store, i.id) is None), None)


def progress(store: ReviewStore) -> dict[str, int]:
    items = queue(store)
    values = [(decision(store, i.id) or {}).get("value") for i in items]
    return {
        "total": len(items),
        "done": sum(v is not None for v in values),
        **{v: values.count(v) for v in VALUES},
    }


def _derive(item: EvalItem, log: list[dict]) -> EvalItem:
    return replace(item, verified=bool(log) and log[-1]["value"] == NO)


def _next_seq(meta: dict) -> int:
    seqs = [e["seq"] for m in meta.values() for e in m.get(KEY, {}).get("log", [])]
    return max(seqs, default=0) + 1


def _apply(items: list[EvalItem], meta: dict, item_id: str) -> None:
    n = next(k for k, i in enumerate(items) if i.id == item_id)
    review = meta[item_id].get(KEY, {"log": []})
    items[n] = _derive(items[n], review["log"])
    if KEY in meta[item_id] and not review["log"]:
        del meta[item_id][KEY]


def record(store: ReviewStore, item_id: str, value: str, chunks: list[str] | None = None) -> None:
    item = store.get(item_id)
    chunks = list(dict.fromkeys(chunks or []))
    if item.type != "near_scope":
        raise ReviewError(f"{item_id}: chế độ C chỉ duyệt câu near_scope.")
    if value not in VALUES:
        raise ReviewError(f"Giá trị phải là một trong {VALUES}.")
    if value == YES and not chunks:
        raise ReviewError("Chọn ít nhất một khoản trả lời được câu hỏi.")
    unknown = [c for c in chunks if c not in store.by_id]
    if unknown:
        raise ReviewError(f"Không có khoản {', '.join(unknown)} trong Bộ luật.")

    def mutate(items, _dropped, meta):
        m = meta.setdefault(item_id, {"status": "pending"})
        m.setdefault(KEY, {"log": []})["log"].append(
            {"value": value, "chunks": chunks, "seq": _next_seq(meta), "at": store.clock()}
        )
        _apply(items, meta, item_id)

    store._commit(f"Duyệt near_scope {item_id}", mutate)


def back(store: ReviewStore) -> str | None:
    """Removes the newest answer of the whole review; returns its item id."""
    newest = None
    for item_id, m in store.meta.items():
        for e in m.get(KEY, {}).get("log", []):
            if newest is None or e["seq"] > newest[1]:
                newest = (item_id, e["seq"])
    if newest is None:
        return None
    item_id, seq = newest

    def mutate(items, _dropped, meta):
        log = meta[item_id][KEY]["log"]
        log[:] = [e for e in log if e["seq"] != seq]
        _apply(items, meta, item_id)

    store._commit(f"Quay lại {item_id}", mutate)
    return item_id


# ----- keyword table ------------------------------------------------------------------
def scan_markdown(items: list[EvalItem], chunks: list[Chunk], source: str) -> str:
    by_id = {c.chunk_id: c for c in chunks}
    n_articles = len({c.article for c in chunks})
    lines = [
        "# Keyword search for the drafted near_scope questions",
        "",
        f"Produced by `python -m app.evaluation.near_review scan` from `{source}` and the "
        f"parsed Code ({n_articles} Điều, {len(chunks)} clauses). A keyword matches a "
        "clause when its heading, lead-in or text contains the whole phrase (case and "
        "accents ignored). The nearest clause was chosen by the assistant from these "
        "matches and is quoted verbatim from the parsed Code.",
        "",
    ]
    for it in items:
        lines += [f"## {it.id} ({it.split}): {it.question}", ""]
        for k in keywords(it):
            hits = [c.chunk_id for c in phrase_hits(chunks, k)]
            shown = ", ".join(hits) if hits else "(none)"
            lines.append(f"- “{k}”: {len(hits)} clauses: {shown}")
        lines.append("")
        for cid in nearest(it):
            c = by_id.get(cid)
            if c is None:
                lines.append(f"- nearest {cid}: NOT IN THE CODE")
                continue
            text = " ".join(f"{c.intro} {c.content}".split())
            lines.append(f"- nearest **{cid}** ({c.heading}): {text}")
        lines += ["", f"Draft reference answer: {it.reference_answer}", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    from app.config import get_settings
    from app.law.chunks import build_chunks
    from app.law.loader import load_law

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("command", choices=("scan",))
    ap.add_argument("--dataset", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    s = get_settings()
    path = args.dataset or Path(s.eval_dir) / "datasets" / "qa_v3.jsonl"
    loaded = load_law(Path(s.law_raw_dir))
    chunks = build_chunks(loaded.law, loaded.meta)
    items = [i for i in ds.load(path) if i.type == "near_scope" and keywords(i)]
    out = args.out or path.with_suffix(".near_scope.md")
    md = scan_markdown(items, chunks, path.name)
    ds.write_atomic(out, md)
    print(f"{len(items)} near_scope questions with keywords -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
