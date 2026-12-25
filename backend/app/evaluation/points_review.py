"""Question-by-question human review of the required / optional points of qa_v2
(mode A of quiz_web).

For each answerable item the reviewer sees the points one at a time, in an order that
does not reveal which list a point came from. For each point they answer "if an answer
left this out, could the asker misunderstand a right or an obligation?":

    required | optional | wrong (then edit or delete it) | unsure (left for later)

Only after the choice is the assistant's proposal shown; when the two differ, the
reviewer picks which one to keep. After the last point: "is an important point
missing?" (then add it). When every point has a decision other than "unsure" and that
last question is answered, the item's lists are rebuilt from the decisions. A review
started with this version then shows the whole required / optional lists once more and
asks the reviewer to confirm them (a "confirm" entry); only then does
`points_verified_by` become "human". "Unsure" points keep the assistant's proposal and
the item comes back after the others.

`reopen` starts an item's review again from its snapshot (the assistant's proposal):
the old log moves to the review's `history`, nothing is deleted. `reopen_from` does
that into another dataset (qa_v2 -> qa_v3): the source review is kept and marked
`moved_to`, and from then on every change to the item is copied back to the source
dataset line, so the two files hold the same points.

Every answer is saved at once: it is an entry in the item's log in the review progress
file (`qa_v2.review.json`, key `points_review`), written through `ReviewStore`. The
dataset lists are always derived from (snapshot, log), so "back" simply removes the
newest entry, across items and after a restart.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, replace

from app.evaluation.dataset import EvalItem
from app.evaluation.review_store import ReviewError, ReviewStore
from app.law.chunks import Chunk

REQUIRED, OPTIONAL, DELETED, UNSURE = "required", "optional", "deleted", "unsure"
WRONG = "wrong"
CLASSES = (REQUIRED, OPTIONAL)
CLASS_LABELS = {REQUIRED: "bắt buộc", OPTIONAL: "không bắt buộc"}
KEY = "points_review"


# ----- state ------------------------------------------------------------------------
def _order(item_id: str, n: int, round_: int) -> list[int]:
    order = list(range(n))
    seed = f"points:{item_id}" if round_ == 0 else f"points:{item_id}:{round_}"
    random.Random(seed).shuffle(order)
    return order


def snapshot_of(item: EvalItem) -> dict:
    """The item's points before the review, and a presentation order fixed per item
    (seeded by its id) so required points do not all come first. `confirm`: the lists
    must be confirmed once at the end."""
    points = [{"text": p, "ai": REQUIRED} for p in item.required_points]
    points += [{"text": p, "ai": OPTIONAL} for p in item.optional_points]
    return {
        "points": points,
        "order": _order(item.id, len(points), 0),
        "points_verified_by": item.points_verified_by,
        "verified": item.verified,
        "confirm": True,
    }


@dataclass(frozen=True)
class State:
    snapshot: dict
    decisions: dict[int, dict]  # point index -> latest "point" entry
    added: list[dict]
    missing_done: bool
    # Reason of the latest "demote" entry: the human review is not counted (e.g. the
    # answers came faster than the points can be read), so the item stays "assistant".
    demoted: str | None = None
    confirmed: bool = False

    @property
    def points(self) -> list[dict]:
        return self.snapshot["points"]

    @property
    def order(self) -> list[int]:
        return self.snapshot["order"]

    @property
    def all_decided(self) -> bool:
        return all(i in self.decisions for i in range(len(self.points)))

    @property
    def unsure(self) -> list[int]:
        return [i for i in self.order if self.decisions.get(i, {}).get("final") == UNSURE]

    @property
    def finished(self) -> bool:
        """Every point decided and the "missing point?" question answered."""
        return self.all_decided and self.missing_done

    @property
    def needs_confirm(self) -> bool:
        return bool(self.snapshot.get("confirm")) and not self.confirmed

    @property
    def human_verified(self) -> bool:
        return self.finished and not self.unsure and not self.needs_confirm

    @property
    def deferred(self) -> bool:
        return self.finished and bool(self.unsure)


def review_of(store: ReviewStore, item_id: str) -> dict | None:
    return store.meta.get(item_id, {}).get(KEY)


def state(item: EvalItem, review: dict | None) -> State:
    review = review or {"snapshot": snapshot_of(item), "log": []}
    decisions: dict[int, dict] = {}
    added: list[dict] = []
    missing_done = False
    demoted = None
    confirmed = False
    for e in review["log"]:
        if e["kind"] == "point":
            decisions[e["idx"]] = e
        elif e["kind"] == "add":
            added.append(e)
        elif e["kind"] == "missing_done":
            missing_done = True
        elif e["kind"] == "demote":
            demoted = e["reason"]
        elif e["kind"] == "confirm":
            confirmed = True
    return State(review["snapshot"], decisions, added, missing_done, demoted, confirmed)


def next_step(st: State) -> tuple[str, int | None]:
    """("point", index) | ("missing", None) | ("confirm", None) | ("done", None).

    First pass: points without a decision, in presentation order, then the missing
    question. Second pass (item deferred): its "unsure" points again. Last: confirm
    the whole lists once (reviews that ask for it)."""
    for i in st.order:
        if i not in st.decisions:
            return "point", i
    if not st.missing_done:
        return "missing", None
    if st.unsure:
        return "point", st.unsure[0]
    if st.needs_confirm:
        return "confirm", None
    return "done", None


def derived(item: EvalItem, st: State) -> EvalItem:
    """The item as the review so far makes it. Until the item is finished, the lists
    are the snapshot's (the assistant's proposal)."""
    snap = st.snapshot
    if not st.finished:
        return replace(
            item,
            required_points=[p["text"] for p in st.points if p["ai"] == REQUIRED],
            optional_points=[p["text"] for p in st.points if p["ai"] == OPTIONAL],
            points_verified_by=snap["points_verified_by"],
            verified=snap["verified"],
        )
    lists: dict[str, list[str]] = {REQUIRED: [], OPTIONAL: []}
    for i, p in enumerate(st.points):  # original order
        d = st.decisions[i]
        if d["final"] == UNSURE:
            lists[p["ai"]].append(p["text"])
        elif d["final"] in CLASSES:
            lists[d["final"]].append(d["text"])
    for a in st.added:
        lists[a["final"]].append(a["text"])
    human = st.human_verified
    by = "assistant" if st.demoted else "human" if human else snap["points_verified_by"]
    return replace(
        item,
        required_points=lists[REQUIRED],
        optional_points=lists[OPTIONAL],
        points_verified_by=by,
        verified=True if human else snap["verified"],
    )


# ----- store operations ---------------------------------------------------------------
def _next_seq(meta: dict) -> int:
    seqs = [0]
    for m in meta.values():
        r = m.get(KEY, {})
        seqs += [e["seq"] for e in r.get("log", [])]
        seqs += [e["seq"] for h in r.get("history", []) for e in h["log"]]
    return max(seqs) + 1


def _apply(store: ReviewStore, items: list[EvalItem], meta: dict, item_id: str) -> None:
    n = next(k for k, i in enumerate(items) if i.id == item_id)
    review = meta[item_id].get(KEY)
    new = derived(items[n], state(items[n], review))
    store._check(new)
    items[n] = new
    if review is not None and not review["log"] and not review.get("history"):
        del meta[item_id][KEY]


def record(store: ReviewStore, item_id: str, entry: dict) -> None:
    """Saves one answer (an entry of the item's log) and re-derives the item."""
    item = store.get(item_id)
    if not item.answerable or item.schema != 2:
        raise ReviewError(f"{item_id}: chỉ duyệt ý cho câu có đáp án của tập v2.")
    if entry["kind"] == "point" and entry["final"] in CLASSES and not entry["text"].strip():
        raise ReviewError("Ý không được để trống.")
    if entry["kind"] == "add" and not entry["text"].strip():
        raise ReviewError("Nhập nội dung ý cần thêm.")
    review = review_of(store, item_id)
    if review and review.get("moved_to"):
        raise ReviewError(f"{item_id}: ý của câu này đang được duyệt trong {review['moved_to']}.")
    if entry["kind"] == "confirm" and next_step(state(item, review))[0] != "confirm":
        raise ReviewError(f"{item_id}: chưa tới bước xác nhận danh sách ý.")

    def mutate(items, _dropped, meta):
        m = meta.setdefault(item_id, {"status": "pending"})
        review = m.setdefault(KEY, {"snapshot": snapshot_of(item), "log": []})
        review["log"].append(
            {
                **entry,
                "text": entry.get("text", "").strip(),
                "seq": _next_seq(meta),
                "at": store.clock(),
            }
        )
        _apply(store, items, meta, item_id)

    store._commit(f"Duyệt ý {item_id}", mutate)
    mirror(store, item_id)


def mirror(store: ReviewStore, item_id: str) -> list[str]:
    """Copies the item's dataset line to the dataset its review was moved from, if any
    (`reopen_from`); returns the ids copied."""
    review = review_of(store, item_id) or {}
    src = next((h["from"] for h in reversed(review.get("history", [])) if h.get("from")), None)
    if src is None:
        return []
    from app.evaluation import dataset as ds

    return ds.sync_lines(store.path, store.path.parent / src, {item_id})


def _reopened(old: dict, item_id: str, reason: str, at: str, source: str | None) -> dict:
    history = list(old.get("history", []))
    closed = {"snapshot": old["snapshot"], "log": old["log"], "reason": reason, "closed_at": at}
    if source:
        closed["from"] = source
    history.append(closed)
    snap = dict(old["snapshot"])
    snap["order"] = _order(item_id, len(snap["points"]), len(history))
    snap["confirm"] = True
    return {"snapshot": snap, "log": [], "history": history}


def reopen(store: ReviewStore, item_id: str, reason: str) -> None:
    """Starts the item's review again from its snapshot. The old answers are kept in
    the review's history; the lists go back to the snapshot's until the new review is
    finished."""
    if not reason.strip():
        raise ReviewError("Ghi lý do.")
    review = review_of(store, item_id)
    if review is None:
        raise ReviewError(f"{item_id}: chưa có lần duyệt ý nào để mở lại.")
    if review.get("moved_to"):
        raise ReviewError(f"{item_id}: ý của câu này đang được duyệt trong {review['moved_to']}.")

    def mutate(items, _dropped, meta):
        old = meta[item_id][KEY]
        meta[item_id][KEY] = _reopened(old, item_id, reason.strip(), store.clock(), None)
        _apply(store, items, meta, item_id)

    store._commit(f"Mở lại {item_id}", mutate)
    mirror(store, item_id)


def reopen_from(src: ReviewStore, dst: ReviewStore, item_id: str, reason: str) -> None:
    """Moves the item's points review from `src` (e.g. qa_v2) to `dst` (qa_v3) and
    starts it again there. The item must be the same in both datasets. The source
    review keeps its log and is marked `moved_to`; later changes are mirrored back."""
    from app.evaluation import dataset as ds

    if not reason.strip():
        raise ReviewError("Ghi lý do.")
    old = review_of(src, item_id)
    if old is None or old.get("moved_to"):
        raise ReviewError(f"{item_id}: không có lần duyệt ý nào trong {src.path.name} để mở lại.")
    if ds.dumps([src.get(item_id)]) != ds.dumps([dst.get(item_id)]):
        raise ReviewError(f"{item_id}: {src.path.name} và {dst.path.name} đang khác nhau.")
    if review_of(dst, item_id) is not None:
        raise ReviewError(f"{item_id}: {dst.path.name} đã có lần duyệt ý của câu này.")
    at = dst.clock()

    def into(items, _dropped, meta):
        m = meta.setdefault(item_id, {"status": "pending"})
        m[KEY] = _reopened(old, item_id, reason.strip(), at, src.path.name)
        _apply(dst, items, meta, item_id)

    def mark(_items, _dropped, meta):
        meta[item_id][KEY]["moved_to"] = dst.path.name
        meta[item_id][KEY]["moved_at"] = at

    dst._commit(f"Mở lại {item_id} (từ {src.path.name})", into)
    src._commit(f"Chuyển {item_id} sang {dst.path.name}", mark)
    mirror(dst, item_id)
    src.reload()


def demote(store: ReviewStore, item_id: str, reason: str) -> None:
    """Keeps the item's decisions but does not count them as a human review:
    points_verified_by becomes "assistant". The reason is saved in the item's log."""
    if not reason.strip():
        raise ReviewError("Ghi lý do.")
    record(store, item_id, {"kind": "demote", "reason": reason.strip()})


def back(store: ReviewStore) -> str | None:
    """Removes the newest answer of the whole review; returns its item id (None if
    there is nothing to undo)."""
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
        _apply(store, items, meta, item_id)

    store._commit(f"Quay lại {item_id}", mutate)
    mirror(store, item_id)
    return item_id


def queue(store: ReviewStore, reopened: bool = False) -> list[EvalItem]:
    """Answerable v2 items in dataset order, without those whose review moved to
    another dataset. `reopened`: only the items whose review was started again."""
    out = []
    for i in store.items:
        r = review_of(store, i.id) or {}
        if not i.answerable or i.schema != 2 or r.get("moved_to"):
            continue
        if reopened and not r.get("history"):
            continue
        out.append(i)
    return out


def current(store: ReviewStore, reopened: bool = False) -> EvalItem | None:
    """The first item still to review; deferred items ("unsure" points) come after
    all others. None when every item is human-verified."""
    items = queue(store, reopened)
    steps = {i.id: next_step(state(i, review_of(store, i.id))) for i in items}
    deferred = {i.id for i in items if state(i, review_of(store, i.id)).deferred}
    first = [i for i in items if steps[i.id][0] != "done" and i.id not in deferred]
    later = [i for i in items if i.id in deferred]
    return (first or later or [None])[0]


def open_reviews(dataset_path, ids) -> list[str]:
    """The ids among `ids` whose points review in this dataset's review file has
    started but is not finished: their lists may still change."""
    import json
    from pathlib import Path

    from app.evaluation import dataset as ds

    meta_path = ds.review_meta_path(Path(dataset_path))
    if not meta_path.exists():
        return []
    meta = json.loads(meta_path.read_text("utf-8"))["items"]
    items = {i.id: i for i in ds.load(Path(dataset_path))}
    out = []
    for item_id in ids:
        r = meta.get(item_id, {}).get(KEY)
        if r is None or r.get("moved_to") or item_id not in items:
            continue
        if next_step(state(items[item_id], r))[0] != "done":
            out.append(item_id)
    return out


def progress(store: ReviewStore, reopened: bool = False) -> dict[str, int]:
    items = queue(store, reopened)
    states = [state(i, review_of(store, i.id)) for i in items]
    done = sum(st.human_verified for st in states)
    return {
        "total": len(items),
        "done": done,
        "deferred": sum(st.deferred for st in states),
        "remaining": len(items) - done,
    }


# ----- highlighting -------------------------------------------------------------------
_WORD = re.compile(r"\w+", re.UNICODE)
_SENTENCE_SPLIT = re.compile(r"(?<=[;:])\s+|(?<=[^\s\d]\.)\s+")  # not after "2." numbering
MIN_SCORE = 0.75
MIN_MARGIN = 0.15


def _words(text: str) -> set[str]:
    return {w.lower() for w in _WORD.findall(text)}


def _numbers(text: str) -> set[str]:
    return {w.lstrip("0") or "0" for w in re.findall(r"\d+", text)}


def sentences(c: Chunk) -> list[str]:
    out = []
    for line in c.content.split("\n"):
        out += [s for s in _SENTENCE_SPLIT.split(line.strip()) if s.strip()]
    return out


def locate(point: str, chunks: list[Chunk]) -> tuple[str, str] | None:
    """(chunk_id, sentence) of the clause text the point restates, or None unless the
    match is clear: the sentence holds at least 75% of the point's words and every
    number in it, and no other sentence comes within 0.15 of that score."""
    words, nums = _words(point), _numbers(point)
    if not words:
        return None
    scored = []
    for c in chunks:
        for s in sentences(c):
            score = len(words & _words(s)) / len(words)
            scored.append((score, nums <= _numbers(s), c.chunk_id, s))
    if not scored:
        return None
    scored.sort(key=lambda x: -x[0])
    best = scored[0]
    second = scored[1][0] if len(scored) > 1 else 0.0
    if best[0] >= MIN_SCORE and best[1] and best[0] - second >= MIN_MARGIN:
        return best[2], best[3]
    return None
