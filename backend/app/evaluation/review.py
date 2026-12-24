"""Review CLI for draft eval questions.

For each question it shows the question, the reference answer, the verbatim text of the
gold and acceptable clauses (heading, câu dẫn, content), the neighbouring clauses, and
any clause the reference answer names outside gold/acceptable. Commands (type `h` in
the CLI for the Vietnamese help):

    a                 accept (verified = true), next question
    s                 defer ("để sau"), next question
    d                 drop (moved to *.dropped.jsonl), next question
    u                 undo the most recent operation
    q                 quit
    g+ ID[,ID...]     add gold chunks         g- ID[,ID...]  remove gold chunks
    c+ ID[,ID...]     add acceptable chunks   c- ID[,ID...]  remove acceptable chunks
    t TYPE            change the type (the dev/test split never changes)
    e q|r|n           edit the question / reference answer / notes
    f WORDS | f 35    find clauses by keywords (accents optional) or by Điều number
    v ID              show one clause in full
    h                 help

All reading, writing, validation and progress tracking is done by
`app.evaluation.review_store.ReviewStore`, shared with the web UI (review_web.py). Every
change is validated (near_scope / off_topic: no gold or acceptable chunks; other types:
at least one gold chunk; a test item may not get smoke gold) and saved at once,
atomically. Editing resets verified to false; only `a` sets it. Quitting or a crash
loses nothing; the next start resumes at the first unverified question.

    python -m app.evaluation.review [--dataset PATH] [--id ITEM_ID] [--all]
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Callable
from functools import partial
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation.dataset import EvalItem
from app.evaluation.review_store import ReviewError, ReviewStore, fold
from app.law.chunks import Chunk

__all__ = ["HELP", "Reviewer", "fold", "main"]

NEIGHBOUR_CHARS = 400
SEARCH_LIMIT = 15

HELP = """\
Lệnh:
  a                 duyệt câu này (verified = true), sang câu tiếp
  s                 để sau, sang câu tiếp (giữ chưa duyệt)
  d                 bỏ câu này (chuyển sang file .dropped.jsonl), sang câu tiếp
  u                 hoàn tác thao tác gần nhất
  q                 thoát (mọi thay đổi đã được lưu)
  g+ ID[,ID...]     thêm khoản gold          g- ID[,ID...]   bớt khoản gold
  c+ ID[,ID...]     thêm khoản chấp nhận     c- ID[,ID...]   bớt khoản chấp nhận
  t TYPE            đổi type: direct | paraphrase | multi_chunk | near_scope | off_topic
                    (dev/test giữ nguyên)
  e q|r|n           sửa câu hỏi (q) / đáp án mẫu (r) / ghi chú (n)
  e b|o             (tập v2) sửa ý bắt buộc (b) / ý không bắt buộc (o);
                    nhập các ý trên một dòng, ngăn cách bằng " | "
  f TỪ KHÓA         tìm khoản theo từ khóa (gõ có dấu hoặc không dấu)
  f 35  |  f Điều 35  liệt kê các khoản của Điều 35
  v ID              xem nguyên văn một khoản, ví dụ: v d36-k2
  h                 xem lại hướng dẫn này
ID khoản: d<Điều>-k<Khoản>, ví dụ d35-k1; Điều không chia khoản: d106."""


def _ids(arg: str) -> list[str]:
    return [g.strip() for g in re.split(r"[,\s]+", arg) if g.strip()]


class Reviewer:
    """Terminal front end of a ReviewStore."""

    def __init__(
        self,
        store: ReviewStore,
        *,
        input_fn: Callable[[str], str] = input,
        print_fn: Callable[[str], None] = print,
    ) -> None:
        self.store = store
        self.input = input_fn
        self.print = print_fn

    # ----- display -------------------------------------------------------------
    def _clause(self, c: Chunk, *, full: bool = True) -> str:
        text = c.content if full else _short(c.content)
        intro = f"\n    câu dẫn: {c.intro}" if c.intro else ""
        tag = f" [{c.change_type}, từ {c.text_effective_from}]" if c.change_type else ""
        body = text.replace("\n", "\n    ")
        return f"  [{c.chunk_id}] {c.heading}{tag}{intro}\n    {body}"

    def show(self, item: EvalItem) -> None:
        st = self.store
        stats = st.stats()
        p = self.print
        p("=" * 90)
        p(
            f"{item.id}  type={item.type}  split={item.split or '-'}  "
            f"{st.status(item.id)}{'  (đã sửa so với bản nháp)' if st.is_edited(item.id) else ''}"
            f"  (đã duyệt {stats['verified']}/{len(st.items)})"
        )
        if item.notes:
            p(f"ghi chú: {item.notes}")
        p(f"\nCÂU HỎI: {item.question}")
        p(f"\nĐÁP ÁN MẪU: {item.reference_answer}")
        if item.schema == 2:
            for title, pts in (
                (
                    "Ý BẮT BUỘC (thiếu thì người hỏi có thể hiểu sai quyền lợi/nghĩa vụ)",
                    item.required_points,
                ),
                ("Ý KHÔNG BẮT BUỘC", item.optional_points),
            ):
                p(f"\n{title}:" + ("" if pts else " (không có)"))
                for n, x in enumerate(pts, 1):
                    p(f"  {n}. {x}")
        for title, ids in (
            ("KHOẢN GOLD (nguyên văn)", item.gold_chunks),
            ("KHOẢN CHẤP NHẬN (không bắt buộc)", item.acceptable_chunks),
        ):
            if ids:
                p(f"\n{title}:")
                for g in ids:
                    c = st.by_id.get(g)
                    p(self._clause(c) if c else f"  [{g}] KHÔNG TỒN TẠI")
        nb = st.neighbours(item.gold_chunks + item.acceptable_chunks)
        if nb:
            p("\nKHOẢN LÂN CẬN:")
            for c in nb:
                p(self._clause(c, full=False))
        named = st.named_refs(item)
        if named:
            p("\nĐÁP ÁN MẪU CÒN NHẮC (không thuộc gold/chấp nhận):")
            for r, found in named:
                if r.clause is not None and found:
                    p(self._clause(found[0], full=False))
                elif found:
                    p(f"  {r}: {', '.join(c.chunk_id for c in found)}")
                else:
                    p(f"  {r}: KHÔNG TỒN TẠI")

    # ----- search --------------------------------------------------------------
    def find(self, query: str) -> list[Chunk]:
        return self.store.find(query)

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
    def _run(self, fn: Callable[[], object], done: str = "Đã lưu.") -> bool:
        try:
            fn()
        except ReviewError as e:
            self.print("Không lưu: " + "; ".join(e.messages))
            return False
        self.print(done)
        return True

    def edit_chunks(self, item: EvalItem, field: str, op: str, arg: str) -> None:
        ids = _ids(arg)
        if not ids:
            self.print("Thiếu ID khoản, ví dụ: g+ d35-k1")
            return
        unknown = [g for g in ids if g not in self.store.by_id]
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
        self._run(
            lambda: self.store.update(item.id, **{field: new}),
            "Đã lưu (câu này chuyển về chưa duyệt).",
        )

    def change_type(self, item: EvalItem, new_type: str) -> None:
        if new_type not in ds.TYPES:
            self.print(f"type phải là một trong: {', '.join(ds.TYPES)}")
            return
        if new_type == item.type:
            self.print("type không đổi.")
            return
        gold = None
        if new_type in ds.REFUSAL and (item.gold_chunks or item.acceptable_chunks):
            self.print(
                f"{new_type} không được có khoản gold/chấp nhận. Sẽ xóa: gold="
                f"{item.gold_chunks} chấp nhận={item.acceptable_chunks}"
            )
            if self.input("Đồng ý? (y/n): ").strip().lower() != "y":
                self.print("Không đổi.")
                return
        elif new_type in ds.ANSWERABLE and not item.gold_chunks:
            gold = _ids(self.input(f"{new_type} cần ít nhất một khoản gold. Nhập ID: "))
            if not gold:
                self.print("Không đổi.")
                return
        self._run(
            lambda: self.store.change_type(item.id, new_type, gold=gold),
            f"Đã lưu. type: {new_type}; split giữ nguyên: {item.split}",
        )

    def edit_text(self, item: EvalItem, which: str) -> None:
        points = {"b": "required_points", "o": "optional_points"}.get(which)
        if points is not None:
            self.print("Hiện tại: " + " | ".join(getattr(item, points)))
            value = self.input(
                'Các ý mới, ngăn cách bằng " | " (trống = giữ nguyên, "-" = xóa hết): '
            )
            value = value.strip()
            if value:
                new = [] if value == "-" else [x.strip() for x in value.split("|")]
                self._run(lambda: self.store.update(item.id, **{points: new}))
            return
        field = {"q": "question", "r": "reference_answer", "n": "notes"}.get(which)
        if field is None:
            self.print(
                "Dùng: e q|r|n (câu hỏi / đáp án mẫu / ghi chú) | e b|o (ý bắt buộc / không)"
            )
            return
        self.print(f"Hiện tại: {getattr(item, field)}")
        value = self.input("Giá trị mới (để trống = giữ nguyên): ").strip()
        if value:
            self._run(lambda: self.store.update(item.id, **{field: value}))

    # ----- loop ----------------------------------------------------------------
    def review(self, queue_ids: list[str]) -> str:
        """Reviews the items with these ids in order; returns "quit" or "done"."""
        self.print(HELP)
        n = 0
        while n < len(queue_ids):
            item_id = queue_ids[n]
            if self.store.status(item_id) == "dropped":
                n += 1
                continue
            self.show(self.store.get(item_id))
            while True:
                line = self.input("\nLệnh (h = trợ giúp): ").strip()
                cmd, _, arg = line.partition(" ")
                cmd, arg = cmd.lower(), arg.strip()
                item = self.store.get(item_id) if self.store.status(item_id) != "dropped" else None
                if cmd == "q":
                    return "quit"
                if cmd == "u":
                    try:
                        label = self.store.undo()
                    except ReviewError as e:
                        self.print("; ".join(e.messages))
                        continue
                    self.print(f"Đã hoàn tác: {label}")
                    # An undone accept/defer/drop of the previous item goes back to it.
                    back = next((k for k in range(n, -1, -1) if queue_ids[k] in label.split()), n)
                    n = back
                    break
                if item is None:
                    n += 1
                    break
                if cmd == "a":
                    if self._run(partial(self.store.accept, item_id), "Đã duyệt."):
                        n += 1
                        break
                elif cmd == "s":
                    self._run(partial(self.store.defer, item_id), "Để sau.")
                    n += 1
                    break
                elif cmd == "d":
                    reason = self.input("Lý do bỏ câu này: ").strip()
                    if self._run(partial(self.store.drop, item_id, reason), "Đã bỏ."):
                        n += 1
                        break
                elif cmd in ("g+", "g-", "c+", "c-"):
                    field = "gold_chunks" if cmd[0] == "g" else "acceptable_chunks"
                    self.edit_chunks(item, field, cmd[1], arg)
                    self.show(self.store.get(item_id))
                elif cmd == "t":
                    self.change_type(item, arg)
                    self.show(self.store.get(item_id))
                elif cmd == "e":
                    self.edit_text(item, arg.lower())
                    self.show(self.store.get(item_id))
                elif cmd == "f":
                    self._print_found(arg)
                elif cmd == "v":
                    c = self.store.by_id.get(arg)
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
    store = ReviewStore(args.dataset, build_chunks(loaded.law, loaded.meta))
    problems = ds.validate(store.items, set(store.by_id), lang="vi")
    if problems:
        print("Dữ liệu có lỗi:\n" + "\n".join(problems))
    queue = [
        i.id
        for i in store.items
        if (args.all or not i.verified) and (not args.id or i.id == args.id)
    ]
    if not queue:
        print("Không còn câu nào để duyệt.")
        return 0
    outcome = Reviewer(store).review(queue)
    st = store.stats()
    print(
        f"{outcome}: đã duyệt {st['verified']}/{len(store.items)}, để sau {st['deferred']}, "
        f"đã bỏ {st['dropped']}, đã sửa {st['edited']}; dữ liệu: {args.dataset}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
