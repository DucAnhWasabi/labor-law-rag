"""Review CLI for draft eval questions.

For each question it shows the question, the reference answer, the verbatim text of the
gold and acceptable clauses (heading, câu dẫn, content), the neighbouring clauses, and
any clause the reference answer names outside gold/acceptable. Commands (type `h` in
the CLI for the Vietnamese help):

    a                 accept (verified = true), next question
    s                 skip, next question
    d                 drop (moved to *.dropped.jsonl), next question
    q                 quit
    g+ ID[,ID...]     add gold chunks         g- ID[,ID...]  remove gold chunks
    c+ ID[,ID...]     add acceptable chunks   c- ID[,ID...]  remove acceptable chunks
    t TYPE            change the type (the dev/test split never changes)
    e q|r|n           edit the question / reference answer / notes
    f WORDS | f 35    find clauses by keywords (accents optional) or by Điều number
    v ID              show one clause in full
    h                 help

Every change is validated (near_scope / off_topic: no gold or acceptable chunks; other
types: at least one gold chunk; a test item may not get smoke gold) and saved at once.
Editing resets verified to false; only `a` sets it. Quitting or a crash loses nothing;
the next start resumes at the first unverified question.

    python -m app.evaluation.review [--dataset PATH] [--id ITEM_ID] [--all]
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation.dataset import EvalItem
from app.evaluation.refs import find_refs
from app.evaluation.split import forced_dev
from app.law.chunks import Chunk

NEIGHBOUR_CHARS = 400
SEARCH_LIMIT = 15

HELP = """\
Lệnh:
  a                 duyệt câu này (verified = true), sang câu tiếp
  s                 bỏ qua, sang câu tiếp (giữ chưa duyệt)
  d                 bỏ câu này (chuyển sang file .dropped.jsonl), sang câu tiếp
  q                 thoát (mọi thay đổi đã được lưu)
  g+ ID[,ID...]     thêm khoản gold          g- ID[,ID...]   bớt khoản gold
  c+ ID[,ID...]     thêm khoản chấp nhận     c- ID[,ID...]   bớt khoản chấp nhận
  t TYPE            đổi type: direct | paraphrase | multi_chunk | near_scope | off_topic
                    (dev/test giữ nguyên)
  e q|r|n           sửa câu hỏi (q) / đáp án mẫu (r) / ghi chú (n)
  f TỪ KHÓA         tìm khoản theo từ khóa (gõ có dấu hoặc không dấu)
  f 35  |  f Điều 35  liệt kê các khoản của Điều 35
  v ID              xem nguyên văn một khoản, ví dụ: v d36-k2
  h                 xem lại hướng dẫn này
ID khoản: d<Điều>-k<Khoản>, ví dụ d35-k1; Điều không chia khoản: d106."""


def fold(text: str) -> str:
    """Lower case without Vietnamese diacritics ("Điều" -> "dieu")."""
    text = text.lower().replace("đ", "d")
    return "".join(
        ch for ch in unicodedata.normalize("NFD", text) if unicodedata.category(ch) != "Mn"
    )


def _ids(arg: str) -> list[str]:
    return [g.strip() for g in re.split(r"[,\s]+", arg) if g.strip()]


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
        self._folded = [fold(f"{c.heading} {c.intro} {c.content}") for c in chunks]
        self.input = input_fn
        self.print = print_fn

    # ----- display -------------------------------------------------------------
    def _clause(self, c: Chunk, *, full: bool = True) -> str:
        text = c.content if full else _short(c.content)
        intro = f"\n    câu dẫn: {c.intro}" if c.intro else ""
        tag = f" [{c.change_type}, từ {c.text_effective_from}]" if c.change_type else ""
        body = text.replace("\n", "\n    ")
        return f"  [{c.chunk_id}] {c.heading}{tag}{intro}\n    {body}"

    def neighbours(self, shown: list[str]) -> list[Chunk]:
        out: list[Chunk] = []
        for g in shown:
            if g not in self.pos:
                continue
            for n in (self.pos[g] - 1, self.pos[g] + 1):
                if 0 <= n < len(self.chunks):
                    c = self.chunks[n]
                    if c.chunk_id not in shown and c not in out:
                        out.append(c)
        return out

    def show(self, item: EvalItem) -> None:
        done = sum(i.verified for i in self.items)
        p = self.print
        p("=" * 90)
        state = "ĐÃ DUYỆT" if item.verified else "chưa duyệt"
        p(
            f"{item.id}  type={item.type}  split={item.split or '-'}  {state}  "
            f"(đã duyệt {done}/{len(self.items)})"
        )
        if item.notes:
            p(f"ghi chú: {item.notes}")
        p(f"\nCÂU HỎI: {item.question}")
        p(f"\nĐÁP ÁN MẪU: {item.reference_answer}")
        for title, ids in (
            ("KHOẢN GOLD (nguyên văn)", item.gold_chunks),
            ("KHOẢN CHẤP NHẬN (không bắt buộc)", item.acceptable_chunks),
        ):
            if ids:
                p(f"\n{title}:")
                for g in ids:
                    c = self.by_id.get(g)
                    p(self._clause(c) if c else f"  [{g}] KHÔNG TỒN TẠI")
        shown = item.gold_chunks + item.acceptable_chunks
        nb = self.neighbours(shown)
        if nb:
            p("\nKHOẢN LÂN CẬN:")
            for c in nb:
                p(self._clause(c, full=False))
        named = [r for r in find_refs(item.reference_answer) if r.chunk_id not in shown]
        if named:
            p("\nĐÁP ÁN MẪU CÒN NHẮC (không thuộc gold/chấp nhận):")
            for r in named:
                c = self.by_id.get(r.chunk_id)
                if c is not None:
                    p(self._clause(c, full=False))
                elif r.clause is None:
                    arts = [c.chunk_id for c in self.chunks if c.article == r.article]
                    p(f"  {r}: {', '.join(arts)}" if arts else f"  {r}: KHÔNG TỒN TẠI")
                else:
                    p(f"  {r}: KHÔNG TỒN TẠI")

    # ----- search --------------------------------------------------------------
    def find(self, query: str) -> list[Chunk]:
        q = fold(query).strip()
        m = re.fullmatch(r"(?:dieu\s*)?(\d+)", q)
        if m:
            return [c for c in self.chunks if c.article == int(m.group(1))]
        words = q.split()
        if not words:
            return []
        return [
            c
            for c, text in zip(self.chunks, self._folded, strict=True)
            if all(w in text for w in words)
        ]

    def _print_found(self, query: str) -> None:
        found = self.find(query)
        if not found:
            self.print(f"Không tìm thấy khoản nào cho: {query}")
            return
        more = f" (hiện {SEARCH_LIMIT} khoản đầu)" if len(found) > SEARCH_LIMIT else ""
        self.print(f"{len(found)} khoản cho '{query}'{more}")
        for c in found[:SEARCH_LIMIT]:
            self.print(self._clause(c, full=False))

    # ----- changes -------------------------------------------------------------
    def save(self) -> None:
        ds.save(self.path, self.items)

    def _apply(self, item: EvalItem, **changes) -> bool:
        """Validates the changed item; saves it (verified reset) or explains why not."""
        candidate = replace(item, **changes)
        problems = ds.validate([candidate], set(self.by_id))
        if candidate.split == "test" and forced_dev(candidate):
            problems.append("câu thuộc tập test không được có gold trùng câu smoke hay nhãn [smoke")
        if problems:
            self.print("Không lưu: " + "; ".join(problems))
            return False
        for k, v in changes.items():
            setattr(item, k, v)
        item.verified = False
        self.save()
        self.print("Đã lưu (câu này chuyển về chưa duyệt).")
        return True

    def edit_chunks(self, item: EvalItem, field: str, op: str, arg: str) -> None:
        ids = _ids(arg)
        if not ids:
            self.print("Thiếu ID khoản, ví dụ: g+ d35-k1")
            return
        unknown = [g for g in ids if g not in self.by_id]
        if unknown:
            self.print(f"Không có khoản: {unknown}. Dùng f để tìm ID.")
            return
        current = list(getattr(item, field))
        if op == "+":
            other = "acceptable_chunks" if field == "gold_chunks" else "gold_chunks"
            clash = [g for g in ids if g in getattr(item, other)]
            if clash:
                self.print(f"{clash} đang ở danh sách kia; bớt ở đó trước.")
                return
            new = current + [g for g in ids if g not in current]
        else:
            missing = [g for g in ids if g not in current]
            if missing:
                self.print(f"{missing} không có trong danh sách.")
                return
            new = [g for g in current if g not in ids]
        self._apply(item, **{field: new})

    def change_type(self, item: EvalItem, new_type: str) -> None:
        if new_type not in ds.TYPES:
            self.print(f"type phải là một trong: {', '.join(ds.TYPES)}")
            return
        if new_type == item.type:
            self.print("type không đổi.")
            return
        changes: dict = {"type": new_type}
        if new_type in ds.REFUSAL and (item.gold_chunks or item.acceptable_chunks):
            self.print(
                f"{new_type} không được có khoản gold/chấp nhận. Sẽ xóa: gold="
                f"{item.gold_chunks} chấp nhận={item.acceptable_chunks}"
            )
            if self.input("Đồng ý? (y/n): ").strip().lower() != "y":
                self.print("Không đổi.")
                return
            changes.update(gold_chunks=[], acceptable_chunks=[])
        elif new_type in ds.ANSWERABLE and not item.gold_chunks:
            ids = _ids(self.input(f"{new_type} cần ít nhất một khoản gold. Nhập ID: "))
            if not ids:
                self.print("Không đổi.")
                return
            changes["gold_chunks"] = ids
        if self._apply(item, **changes):
            self.print(f"type: {new_type}; split giữ nguyên: {item.split}")

    def edit_text(self, item: EvalItem, which: str) -> None:
        field = {"q": "question", "r": "reference_answer", "n": "notes"}.get(which)
        if field is None:
            self.print("Dùng: e q (câu hỏi) | e r (đáp án mẫu) | e n (ghi chú)")
            return
        self.print(f"Hiện tại: {getattr(item, field)}")
        value = self.input("Giá trị mới (để trống = giữ nguyên): ").strip()
        if value:
            self._apply(item, **{field: value})

    def drop(self, item: EvalItem) -> None:
        reason = self.input("Lý do bỏ câu này: ").strip() or "no reason given"
        item.notes = f"{item.notes} [dropped: {reason}]".strip()
        item.verified = False
        ds.append(ds.dropped_path(self.path), item)
        self.items.remove(item)
        self.save()

    # ----- loop ----------------------------------------------------------------
    def review(self, queue: list[EvalItem]) -> str:
        """Returns "quit" or "done"."""
        self.print(HELP)
        for item in queue:
            self.show(item)
            while True:
                line = self.input("\nLệnh (h = trợ giúp): ").strip()
                cmd, _, arg = line.partition(" ")
                cmd, arg = cmd.lower(), arg.strip()
                if cmd == "a":
                    item.verified = True
                    self.save()
                    break
                if cmd == "s":
                    break
                if cmd == "d":
                    self.drop(item)
                    break
                if cmd == "q":
                    return "quit"
                if cmd in ("g+", "g-", "c+", "c-"):
                    field = "gold_chunks" if cmd[0] == "g" else "acceptable_chunks"
                    self.edit_chunks(item, field, cmd[1], arg)
                    self.show(item)
                elif cmd == "t":
                    self.change_type(item, arg)
                    self.show(item)
                elif cmd == "e":
                    self.edit_text(item, arg.lower())
                    self.show(item)
                elif cmd == "f":
                    self._print_found(arg)
                elif cmd == "v":
                    c = self.by_id.get(arg)
                    self.print(self._clause(c) if c else f"Không có khoản: {arg}")
                elif cmd == "h":
                    self.print(HELP)
                else:
                    self.print("Lệnh không hợp lệ. Gõ h để xem hướng dẫn.")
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
    print(f"{outcome}: {verified}/{len(items)} verified; dataset: {args.dataset}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
