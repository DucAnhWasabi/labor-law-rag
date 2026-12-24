"""Parse report for human review.

python -m app.law.report              # structure, amendments, integrity, token stats
python -m app.law.report --no-tokens  # skip tokenizer download
"""

from __future__ import annotations

import argparse
import statistics
import sys

from app.config import get_settings
from app.law.chunks import Chunk, build_chunks
from app.law.loader import load_law
from app.law.parser import NON_SEARCHABLE_ARTICLES

REVIEW_CLAUSES = [(59, "2"), (61, "3"), (139, "1"), (154, "8a")]


def count_tokens(texts: list[str]) -> list[int]:
    """Token counts with the pinned embedding-model tokenizer (special tokens included)."""
    from tokenizers import Tokenizer

    s = get_settings()
    tok = Tokenizer.from_pretrained(s.embedding_model, revision=s.embedding_model_revision)
    return [len(e.ids) for e in tok.encode_batch(texts)]


def _count_tokens(chunks: list[Chunk]) -> list[int]:
    return count_tokens([c.embed_text for c in chunks])


def _pct(values: list[int], q: float) -> int:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-tokens", action="store_true")
    args = ap.parse_args()

    settings = get_settings()
    loaded = load_law(settings.law_raw_dir)
    law, meta, integ = loaded.law, loaded.meta, loaded.integrity

    print("== Structure ==")
    print(
        f"Chương: {len(law.chapters)}  Mục: {sum(len(c.sections) for c in law.chapters)}  "
        f"Điều: {len(law.articles)}  Khoản: {sum(len(a.clauses) for a in law.articles)}  "
        f"Điểm: {sum(len(c.points) for a in law.articles for c in a.clauses)}"
    )
    print(f"Điều without Khoản: {sum(1 for a in law.articles if not a.clauses)}")
    for n, why in NON_SEARCHABLE_ARTICLES.items():
        print(f"searchable=false: Điều {n} ({why})")

    print("\n== Footnotes ==")
    for fn in law.footnotes.values():
        where = "preamble" if fn.id in law.preamble_footnote_ids else ""
        for c in law.chapters:
            if fn.id in c.footnote_ids:
                where = f"Chương {c.number} heading"
        for a in law.articles:
            for cl in a.clauses:
                if fn.id in cl.footnote_ids:
                    where = f"Điều {a.number} khoản {cl.number}"
        print(f"[{fn.id}] scope={fn.scope} date={fn.effective_from} at={where}")

    print(f"\n== Clauses with text_effective_from != {meta.default_effective_from} ==")
    for a in law.articles:
        for c in a.clauses:
            if c.text_effective_from != meta.default_effective_from:
                pts = f" amended_points={c.amended_points}" if c.amended_points else ""
                print(f"Điều {a.number} khoản {c.number}: {c.text_effective_from}{pts}")
                for by in c.amended_by:
                    print(f"    amended_by: {by}")

    print("\n== Integrity (source vs parsed tree, whitespace-insensitive) ==")
    print(
        f"OK. {integ.paragraphs} source paragraphs; {integ.identical} identical; "
        f"{len(integ.differing_only_by_marks)} differ only by footnote marks:"
    )
    for idx, text, marks in integ.differing_only_by_marks:
        print(f"  para {idx}: removed {marks} -> {text[:70]}")

    print("\n== Review clauses (verbatim) ==")
    for art, cl in REVIEW_CLAUSES:
        c = law.clause(art, cl)
        print(
            f"\n--- Điều {art} khoản {cl} | text_effective_from={c.text_effective_from} "
            f"amended_points={c.amended_points}"
        )
        print(c.text)

    chunks = build_chunks(law, meta)
    print(f"\n== Chunks: {len(chunks)} (searchable: {sum(c.searchable for c in chunks)}) ==")
    if args.no_tokens:
        return 0
    counts = _count_tokens(chunks)
    print(
        f"Tokenizer: {settings.embedding_model}@{settings.embedding_model_revision} "
        "(special tokens included)"
    )
    print(
        f"min={min(counts)} p50={_pct(counts, 0.5)} p90={_pct(counts, 0.9)} "
        f"p95={_pct(counts, 0.95)} p99={_pct(counts, 0.99)} max={max(counts)} "
        f"mean={statistics.mean(counts):.1f}"
    )
    buckets = [64, 128, 256, 512, 1024, 2048, 8192]
    lo = 0
    for hi in buckets:
        n = sum(lo < x <= hi for x in counts)
        print(f"  ({lo:>4}, {hi:>4}]: {n:>4} {'#' * (n // 5)}")
        lo = hi
    over = sum(x > buckets[-1] for x in counts)
    print(f"  > {buckets[-1]}: {over}")
    print("\nTop 10 longest chunks:")
    for c, n in sorted(zip(chunks, counts, strict=True), key=lambda t: -t[1])[:10]:
        flag = "" if c.searchable else " [searchable=false]"
        print(f"  {n:>5} tokens  {c.chunk_id:<10} {c.article_title[:60]}{flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
