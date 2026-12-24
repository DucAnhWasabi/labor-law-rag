"""Review CLI for draft eval questions.

For each unverified question it shows the question, the reference answer, the verbatim
text of the gold clauses (heading, câu dẫn, content), the neighbouring clauses, and any
clause the reference answer names that is not gold. Actions:

    a  accept (verified = true)        e  edit a field, then review again
    d  drop (moved to *.dropped.jsonl) s  skip for now
    q  quit

The dataset is saved after every action, so quitting (or a crash) loses nothing; the
next start resumes at the first unverified question. Only verified questions are
scored by app.evaluation.run.

    python -m app.evaluation.review [--dataset PATH] [--id ITEM_ID] [--all]
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation.dataset import EvalItem
from app.evaluation.refs import find_refs
from app.law.chunks import Chunk

NEIGHBOUR_CHARS = 400

EDITABLE = {
    "q": "question",
    "r": "reference_answer",
    "g": "gold_chunks",
    "t": "type",
    "n": "notes",
}


class Reviewer:
    def __init__(
        self,
        path: Path,
        items: list[EvalItem],
        chunks: list[Chunk],
        *,
        input_fn: Callable[[str], str] = input,
        print_fn: Callable[[str], None] = print,
    ) -> None:
        self.path = Path(path)
        self.items = items
        self.chunks = chunks
        self.by_id = {c.chunk_id: c for c in chunks}
        self.pos = {c.chunk_id: n for n, c in enumerate(chunks)}
        self.input = input_fn
        self.print = print_fn

    # ----- display -------------------------------------------------------------
    def _clause(self, c: Chunk, *, full: bool = True) -> str:
        text = c.content if full else _short(c.content)
        intro = f"\n    câu dẫn: {c.intro}" if c.intro else ""
        tag = f" [{c.change_type}, từ {c.text_effective_from}]" if c.change_type else ""
        body = text.replace("\n", "\n    ")
        return f"  [{c.chunk_id}] {c.heading}{tag}{intro}\n    {body}"

    def neighbours(self, gold: list[str]) -> list[Chunk]:
        out: list[Chunk] = []
        for g in gold:
            if g not in self.pos:
                continue
            for n in (self.pos[g] - 1, self.pos[g] + 1):
                if 0 <= n < len(self.chunks):
                    c = self.chunks[n]
                    if c.chunk_id not in gold and c not in out:
                        out.append(c)
        return out

    def show(self, item: EvalItem) -> None:
        done = sum(i.verified for i in self.items)
        p = self.print
        p("=" * 90)
        p(
            f"{item.id}  type={item.type}  split={item.split or '-'}  "
            f"(đã duyệt {done}/{len(self.items)})"
        )
        if item.notes:
            p(f"ghi chú: {item.notes}")
        p(f"\nCÂU HỎI: {item.question}")
        p(f"\nĐÁP ÁN MẪU: {item.reference_answer}")
        if item.gold_chunks:
            p("\nKHOẢN GOLD (nguyên văn):")
            for g in item.gold_chunks:
                c = self.by_id.get(g)
                p(self._clause(c) if c else f"  [{g}] KHÔNG TỒN TẠI")
            nb = self.neighbours(item.gold_chunks)
            if nb:
                p("\nKHOẢN LÂN CẬN:")
                for c in nb:
                    p(self._clause(c, full=False))
        named = [r for r in find_refs(item.reference_answer) if r.chunk_id not in item.gold_chunks]
        if named:
            p("\nĐÁP ÁN MẪU CÒN NHẮC (không thuộc gold):")
            for r in named:
                c = self.by_id.get(r.chunk_id)
                if c is not None:
                    p(self._clause(c, full=False))
                elif r.clause is None:
                    arts = [c for c in self.chunks if c.article == r.article]
                    p(f"  {r}: {len(arts)} khoản" if arts else f"  {r}: KHÔNG TỒN TẠI")
                else:
                    p(f"  {r}: KHÔNG TỒN TẠI")

    # ----- actions -------------------------------------------------------------
    def save(self) -> None:
        ds.save(self.path, self.items)

    def edit(self, item: EvalItem) -> None:
        keys = "  ".join(f"{k}={v}" for k, v in EDITABLE.items())
        key = self.input(f"Sửa trường nào? ({keys}): ").strip().lower()
        if key not in EDITABLE:
            self.print("Không có trường đó.")
            return
        name = EDITABLE[key]
        current = getattr(item, name)
        shown = ", ".join(current) if isinstance(current, list) else current
        self.print(f"Hiện tại: {shown}")
        value = self.input("Giá trị mới (để trống = giữ nguyên): ").strip()
        if not value:
            return
        if name == "gold_chunks":
            new = [g.strip() for g in value.split(",") if g.strip()]
            bad = [g for g in new if g not in self.by_id]
            if bad:
                self.print(f"Không có khoản: {bad}. Không lưu.")
                return
            candidate = EvalItem(**{**item.__dict__, "gold_chunks": new})
        elif name == "type":
            if value not in ds.TYPES:
                self.print(f"type phải là một trong {ds.TYPES}. Không lưu.")
                return
            candidate = EvalItem(**{**item.__dict__, "type": value})
            self.print("Lưu ý: đổi type có thể làm lệch tỷ lệ dev/test theo type.")
        else:
            candidate = EvalItem(**{**item.__dict__, name: value})
        problems = ds.validate([candidate], set(self.by_id))
        if problems:
            self.print(f"Không lưu: {problems}")
            return
        setattr(item, name, getattr(candidate, name))
        item.verified = False
        self.save()

    def drop(self, item: EvalItem) -> None:
        reason = self.input("Lý do bỏ câu này: ").strip() or "no reason given"
        item.notes = f"{item.notes} [dropped: {reason}]".strip()
        item.verified = False
        ds.append(ds.dropped_path(self.path), item)
        self.items.remove(item)
        self.save()

    def review(self, queue: list[EvalItem]) -> str:
        """Returns "quit" or "done"."""
        for item in queue:
            while True:
                self.show(item)
                choice = self.input("\n[a] duyệt  [e] sửa  [d] bỏ  [s] bỏ qua  [q] thoát: ")
                choice = choice.strip().lower()
                if choice == "a":
                    item.verified = True
                    self.save()
                    break
                if choice == "e":
                    self.edit(item)
                    continue
                if choice == "d":
                    self.drop(item)
                    break
                if choice == "s":
                    break
                if choice == "q":
                    return "quit"
        return "done"


def _short(text: str) -> str:
    text = text.replace("\n", " / ")
    return text if len(text) <= NEIGHBOUR_CHARS else text[:NEIGHBOUR_CHARS] + "..."


def main(argv: list[str] | None = None) -> int:
    from app.config import get_settings
    from app.law.chunks import build_chunks
    from app.law.loader import load_law

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    s = get_settings()
    ap.add_argument("--dataset", type=Path, default=ds.default_path(s.eval_dir))
    ap.add_argument("--id", help="review only this item")
    ap.add_argument("--all", action="store_true", help="include verified items")
    args = ap.parse_args(argv)

    loaded = load_law(s.law_raw_dir)
    chunks = build_chunks(loaded.law, loaded.meta)
    items = ds.load(args.dataset)
    problems = ds.validate(items, {c.chunk_id for c in chunks})
    if problems:
        print("Dataset problems:\n" + "\n".join(problems))
    queue = [i for i in items if (args.all or not i.verified) and (not args.id or i.id == args.id)]
    if not queue:
        print("Nothing to review.")
        return 0
    outcome = Reviewer(args.dataset, items, chunks).review(queue)
    verified = sum(i.verified for i in items)
    print(f"{outcome}: {verified}/{len(items)} verified; saved to {args.dataset}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
