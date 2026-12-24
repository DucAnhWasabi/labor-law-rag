"""Review logic shared by the review CLI (review.py) and the web UI (review_web.py).

One `ReviewStore` owns the three files of a dataset:

- `qa_v1.jsonl`          the questions (source of truth for `verified`)
- `qa_v1.dropped.jsonl`  dropped questions, with the reason in their notes
- `qa_v1.review.json`    review progress per item: status (pending | deferred |
                         verified | dropped), time of the last decision, time of the last
                         edit, and whether the item differs from the frozen draft
                         `qa_v1.draft.jsonl` (and in which fields)

Every operation validates the changed item, then writes the files atomically
(`dataset.write_atomic`). An invalid change raises `ReviewError` with Vietnamese messages
and writes nothing. Before each operation the store checks that no other program
changed the files since it read them; if one did, it reloads and refuses the operation.

`undo()` restores the files as they were before the most recent operation (a stack of
in-memory snapshots, so several undos go back several steps; it is empty after a
restart). Only `accept` sets verified = true; every edit sets it back to false.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation.dataset import EvalItem
from app.evaluation.refs import Ref, find_refs
from app.evaluation.split import forced_dev
from app.law.chunks import Chunk

PENDING, DEFERRED, VERIFIED, DROPPED = "pending", "deferred", "verified", "dropped"
STATUS_LABELS = {
    PENDING: "chưa duyệt",
    DEFERRED: "để sau",
    VERIFIED: "đã duyệt",
    DROPPED: "đã bỏ",
}
# Fields compared with the draft to decide whether an item was edited.
CONTENT_FIELDS = (
    "question",
    "type",
    "gold_chunks",
    "acceptable_chunks",
    "required_points",
    "optional_points",
    "reference_answer",
)
EDITABLE = frozenset({*CONTENT_FIELDS, "notes"})
CHUNK_FIELDS = {"gold_chunks": "gold", "acceptable_chunks": "chấp nhận"}
UNDO_DEPTH = 50
META_VERSION = 1


class ReviewError(Exception):
    """An operation was refused; `messages` are Vietnamese, for the reviewer."""

    def __init__(self, messages: list[str] | str) -> None:
        self.messages = [messages] if isinstance(messages, str) else list(messages)
        super().__init__("; ".join(self.messages))


def fold(text: str) -> str:
    """Lower case without Vietnamese diacritics ("Điều" -> "dieu")."""
    text = text.lower().replace("đ", "d")
    return "".join(
        ch for ch in unicodedata.normalize("NFD", text) if unicodedata.category(ch) != "Mn"
    )


def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def _read(path: Path) -> str | None:
    return path.read_text(encoding="utf-8") if path.exists() else None


@dataclass(frozen=True)
class _Snapshot:
    label: str
    files: dict[Path, str | None]


class ReviewStore:
    def __init__(
        self,
        path: Path,
        chunks: list[Chunk],
        *,
        clock: Callable[[], str] = now_iso,
    ) -> None:
        self.path = Path(path)
        self.dropped_path = ds.dropped_path(self.path)
        self.meta_path = ds.review_meta_path(self.path)
        self.draft_path = ds.draft_path(self.path)
        self.chunks = chunks
        self.by_id = {c.chunk_id: c for c in chunks}
        self._pos = {c.chunk_id: n for n, c in enumerate(chunks)}
        self._folded = [fold(f"{c.heading} {c.intro} {c.content}") for c in chunks]
        self.clock = clock
        draft = ds.load(self.draft_path) if self.draft_path.exists() else []
        self.draft = {i.id: i for i in draft}
        self._undo: list[_Snapshot] = []
        self.reload()

    # ----- files -----------------------------------------------------------------
    @property
    def _files(self) -> tuple[Path, Path, Path]:
        return (self.path, self.dropped_path, self.meta_path)

    def _fingerprint(self) -> tuple[str | None, ...]:
        return tuple(_read(p) for p in self._files)

    def reload(self) -> None:
        self.items: list[EvalItem] = ds.load(self.path)
        self.dropped: list[EvalItem] = (
            ds.load(self.dropped_path) if self.dropped_path.exists() else []
        )
        raw = _read(self.meta_path)
        self.meta: dict[str, dict] = json.loads(raw)["items"] if raw else {}
        self._seen = self._fingerprint()

    def changed_outside(self) -> bool:
        return self._fingerprint() != self._seen

    def refresh(self) -> bool:
        """Reloads if another program changed the files; returns True if it did.

        The undo history is cleared then: its snapshots predate the outside change.
        """
        if not self.changed_outside():
            return False
        self.reload()
        self._undo.clear()
        return True

    def _check_fresh(self) -> None:
        if self.refresh():
            raise ReviewError(
                "Tệp dữ liệu vừa bị chương trình khác thay đổi (CLI hoặc một tab khác?). "
                "Đã tải lại bản mới nhất; thao tác vừa rồi chưa được thực hiện, hãy làm lại."
            )

    def _write(self, items: list[EvalItem], dropped: list[EvalItem], meta: dict) -> None:
        if dropped or self.dropped_path.exists():
            ds.write_atomic(self.dropped_path, ds.dumps(dropped))
        ds.save(self.path, items)
        body = {"version": META_VERSION, "items": dict(sorted(meta.items()))}
        ds.write_atomic(self.meta_path, json.dumps(body, ensure_ascii=False, indent=1) + "\n")

    def _commit(
        self, label: str, mutate: Callable[[list[EvalItem], list[EvalItem], dict], None]
    ) -> None:
        """Runs `mutate` on copies; validates; writes; records an undo snapshot."""
        self._check_fresh()
        items, dropped, meta = (
            copy.deepcopy(self.items),
            copy.deepcopy(self.dropped),
            copy.deepcopy(self.meta),
        )
        mutate(items, dropped, meta)
        for it in items:
            entry = meta.setdefault(it.id, {"status": PENDING})
            entry.update(self._edited(it))
        snapshot = _Snapshot(label, dict(zip(self._files, self._seen, strict=True)))
        self._write(items, dropped, meta)
        self.items, self.dropped, self.meta = items, dropped, meta
        self._seen = self._fingerprint()
        self._undo.append(snapshot)
        del self._undo[:-UNDO_DEPTH]

    # ----- undo ------------------------------------------------------------------
    @property
    def last_action(self) -> str | None:
        return self._undo[-1].label if self._undo else None

    def undo(self) -> str:
        """Restores the files as they were before the last operation; returns its label."""
        self._check_fresh()
        if not self._undo:
            raise ReviewError("Không còn thao tác nào để hoàn tác.")
        snap = self._undo.pop()
        for path, text in snap.files.items():
            if text is None:
                path.unlink(missing_ok=True)
            else:
                ds.write_atomic(path, text)
        self.reload()
        return snap.label

    # ----- queries ---------------------------------------------------------------
    def get(self, item_id: str) -> EvalItem:
        for it in self.items:
            if it.id == item_id:
                return it
        raise ReviewError(f"Không có câu {item_id!r} trong tập dữ liệu.")

    def status(self, item_id: str) -> str:
        item = next((i for i in self.items if i.id == item_id), None)
        if item is None:
            return DROPPED if any(i.id == item_id for i in self.dropped) else PENDING
        if item.verified:
            return VERIFIED
        return DEFERRED if self.meta.get(item_id, {}).get("status") == DEFERRED else PENDING

    def _edited(self, item: EvalItem) -> dict:
        draft = self.draft.get(item.id)
        if draft is None:
            return {"edited": bool(self.draft), "changed_fields": ["new"] if self.draft else []}
        changed = [
            f for f in CONTENT_FIELDS if f in item.fields and getattr(item, f) != getattr(draft, f)
        ]
        return {"edited": bool(changed), "changed_fields": changed}

    def is_edited(self, item_id: str) -> bool:
        item = next((i for i in self.items if i.id == item_id), None)
        if item is None:
            return bool(self.meta.get(item_id, {}).get("edited"))
        return self._edited(item)["edited"]

    def stats(self) -> dict[str, int]:
        statuses = [self.status(i.id) for i in self.items]
        edited = sum(self.is_edited(i.id) for i in self.items)
        edited += sum(bool(self.meta.get(i.id, {}).get("edited")) for i in self.dropped)
        return {
            "total": len(self.items) + len(self.dropped),
            "verified": statuses.count(VERIFIED),
            "deferred": statuses.count(DEFERRED),
            "pending": statuses.count(PENDING),
            "remaining": statuses.count(PENDING) + statuses.count(DEFERRED),
            "dropped": len(self.dropped),
            "edited": edited,
        }

    def neighbours(self, shown: list[str]) -> list[Chunk]:
        out: list[Chunk] = []
        for g in shown:
            if g not in self._pos:
                continue
            for n in (self._pos[g] - 1, self._pos[g] + 1):
                if 0 <= n < len(self.chunks):
                    c = self.chunks[n]
                    if c.chunk_id not in shown and c not in out:
                        out.append(c)
        return out

    def find(self, query: str) -> list[Chunk]:
        """Clauses of one Điều ("35", "Điều 35") or containing every keyword (accents optional)."""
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

    def named_refs(self, item: EvalItem) -> list[tuple[Ref, list[Chunk]]]:
        """Clauses the reference answer names outside gold/acceptable, with their chunks.

        An article-level reference ("Điều 91") maps to all clauses of that Điều; a
        reference to something that does not exist maps to [].
        """
        shown = set(item.gold_chunks) | set(item.acceptable_chunks)
        out: list[tuple[Ref, list[Chunk]]] = []
        for r in find_refs(item.reference_answer):
            if r.chunk_id in shown:
                continue
            c = self.by_id.get(r.chunk_id)
            if c is not None:
                out.append((r, [c]))
            elif r.clause is None:
                out.append((r, [c for c in self.chunks if c.article == r.article]))
            else:
                out.append((r, []))
        return out

    # ----- operations ------------------------------------------------------------
    def _check(self, item: EvalItem) -> None:
        problems = ds.validate([item], set(self.by_id), lang="vi")
        if item.split == "test" and forced_dev(item):
            problems.append(
                f"{item.id}: câu thuộc tập test không được có khoản gold trùng câu smoke "
                "hay nhãn [smoke (sẽ làm lộ câu smoke sang tập test)"
            )
        if problems:
            raise ReviewError(problems)

    def update(self, item_id: str, **changes) -> EvalItem:
        """Edits fields of one item (verified -> false). Raises ReviewError if invalid."""
        unknown = sorted(set(changes) - EDITABLE)
        if unknown:
            raise ValueError(f"not editable: {unknown}")
        item = self.get(item_id)
        for f in ("question", "reference_answer", "notes"):
            if f in changes:
                changes[f] = changes[f].strip()
        for f in ("required_points", "optional_points"):
            if f in changes:
                if item.schema != 2:
                    raise ReviewError("Tập dữ liệu v1 không có ý bắt buộc / không bắt buộc.")
                changes[f] = [p.strip() for p in changes[f] if p.strip()]
        changes = {k: v for k, v in changes.items() if getattr(item, k) != v}
        if not changes:
            raise ReviewError("Không có thay đổi nào để lưu.")
        if "reference_answer" in changes and not changes["reference_answer"]:
            raise ReviewError("Đáp án mẫu không được để trống.")
        candidate = replace(item, **changes, verified=False)
        self._check(candidate)

        def mutate(items, _dropped, meta):
            n = next(k for k, i in enumerate(items) if i.id == item_id)
            items[n] = candidate
            entry = meta.setdefault(item_id, {"status": PENDING})
            if entry.get("status") == VERIFIED:
                entry["status"] = PENDING
            entry["edited_at"] = self.clock()

        self._commit(f"Sửa {item_id} ({', '.join(sorted(changes))})", mutate)
        return candidate

    def add_chunk(self, item_id: str, field: str, chunk_id: str) -> EvalItem:
        item = self.get(item_id)
        if chunk_id not in self.by_id:
            raise ReviewError(f"Không có khoản {chunk_id!r} trong Bộ luật.")
        other = "acceptable_chunks" if field == "gold_chunks" else "gold_chunks"
        if chunk_id in getattr(item, field):
            raise ReviewError(f"{chunk_id} đã có trong danh sách {CHUNK_FIELDS[field]}.")
        if chunk_id in getattr(item, other):
            raise ReviewError(f"{chunk_id} đang ở danh sách {CHUNK_FIELDS[other]}; xóa ở đó trước.")
        return self.update(item_id, **{field: [*getattr(item, field), chunk_id]})

    def remove_chunk(self, item_id: str, field: str, chunk_id: str) -> EvalItem:
        item = self.get(item_id)
        current = getattr(item, field)
        if chunk_id not in current:
            raise ReviewError(f"{chunk_id} không có trong danh sách {CHUNK_FIELDS[field]}.")
        return self.update(item_id, **{field: [g for g in current if g != chunk_id]})

    def change_type(
        self, item_id: str, new_type: str, *, gold: list[str] | None = None, **other
    ) -> EvalItem:
        """Changes the type; the dev/test split never changes.

        To a refusal type: gold and acceptable chunks are cleared (callers ask first).
        To an answerable type: the item must already have gold, or `gold` gives it.
        """
        item = self.get(item_id)
        if new_type not in ds.TYPES:
            raise ReviewError(f"type phải là một trong: {', '.join(ds.TYPES)}.")
        changes: dict = {"type": new_type, **other}
        if new_type in ds.REFUSAL:
            changes.update(gold_chunks=[], acceptable_chunks=[])
            if item.schema == 2:
                changes.update(required_points=[], optional_points=[])
        elif gold:
            changes["gold_chunks"] = list(gold)
        elif not item.gold_chunks:
            raise ReviewError(f"Câu loại {new_type} cần ít nhất một khoản gold: chọn khoản trước.")
        return self.update(item_id, **changes)

    def accept(self, item_id: str) -> None:
        """The only operation that sets verified = true."""
        self.get(item_id)

        def mutate(items, _dropped, meta):
            next(i for i in items if i.id == item_id).verified = True
            entry = meta.setdefault(item_id, {})
            entry.update(status=VERIFIED, reviewed_at=self.clock())

        self._commit(f"Duyệt {item_id}", mutate)

    def defer(self, item_id: str) -> None:
        """Leaves the item for later (and un-verifies it if it was verified)."""
        self.get(item_id)

        def mutate(items, _dropped, meta):
            next(i for i in items if i.id == item_id).verified = False
            entry = meta.setdefault(item_id, {})
            entry.update(status=DEFERRED, reviewed_at=self.clock())

        self._commit(f"Để sau {item_id}", mutate)

    def drop(self, item_id: str, reason: str) -> None:
        """Moves the item to the dropped file with the reason in its notes."""
        reason = reason.strip()
        if not reason:
            raise ReviewError("Nhập lý do bỏ câu này.")
        item = self.get(item_id)
        edited = self._edited(item)

        def mutate(items, dropped, meta):
            items[:] = [i for i in items if i.id != item_id]
            gone = replace(item, verified=False, notes=f"{item.notes} [dropped: {reason}]".strip())
            dropped[:] = [i for i in dropped if i.id != item_id] + [gone]
            entry = meta.setdefault(item_id, {})
            entry.update(status=DROPPED, reviewed_at=self.clock(), drop_reason=reason, **edited)

        self._commit(f"Bỏ {item_id}", mutate)
