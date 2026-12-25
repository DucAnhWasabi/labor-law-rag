"""Question-by-question human review of the required / optional points of qa_v2
(mode A of quiz_web).

For each answerable item the reviewer sees the points one at a time, in an order that
does not reveal which list a point came from. For each point they answer "if an answer
left this out, could the asker misunderstand a right or an obligation?":

    required | optional | wrong (then edit or delete it) | unsure (left for later)

Only after the choice is the assistant's proposal shown; when the two differ, the
reviewer picks which one to keep. After the last point: "is an important point
missing?" (then add it). When every point has a decision other than "unsure" and that
last question is answered, the item's lists are rebuilt from the decisions and
`points_verified_by` becomes "human". "Unsure" points keep the assistant's proposal
and the item comes back after the others.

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
def snapshot_of(item: EvalItem) -> dict:
    """The item's points before the review, and a presentation order fixed per item
    (seeded by its id) so required points do not all come first."""
    points = [{"text": p, "ai": REQUIRED} for p in item.required_points]
    points += [{"text": p, "ai": OPTIONAL} for p in item.optional_points]
    order = list(range(len(points)))
    random.Random(f"points:{item.id}").shuffle(order)
    return {
        "points": points,
        "order": order,
        "points_verified_by": item.points_verified_by,
        "verified": item.verified,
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
    def human_verified(self) -> bool:
        return self.finished and not self.unsure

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
    for e in review["log"]:
        if e["kind"] == "point":
            decisions[e["idx"]] = e
        elif e["kind"] == "add":
            added.append(e)
        elif e["kind"] == "missing_done":
            missing_done = True
        elif e["kind"] == "demote":
            demoted = e["reason"]
    return State(review["snapshot"], decisions, added, missing_done, demoted)


def next_step(st: State) -> tuple[str, int | None]:
    """("point", index) | ("missing", None) | ("done", None).

    First pass: points without a decision, in presentation order, then the missing
    question. Second pass (item deferred): its "unsure" points again."""
    for i in st.order:
        if i not in st.decisions:
            return "point", i
    if not st.missing_done:
        return "missing", None
    if st.unsure:
        return "point", st.unsure[0]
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
    human = not st.unsure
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
    seqs = [e["seq"] for m in meta.values() for e in m.get(KEY, {}).get("log", [])]
    return max(seqs, default=0) + 1


def _apply(store: ReviewStore, items: list[EvalItem], meta: dict, item_id: str) -> None:
    n = next(k for k, i in enumerate(items) if i.id == item_id)
    review = meta[item_id].get(KEY)
    new = derived(items[n], state(items[n], review))
    store._check(new)
    items[n] = new
    if review is not None and not review["log"]:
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
    return item_id


def queue(store: ReviewStore) -> list[EvalItem]:
    """Answerable v2 items in dataset order."""
    return [i for i in store.items if i.answerable and i.schema == 2]


def current(store: ReviewStore) -> EvalItem | None:
    """The first item still to review; deferred items ("unsure" points) come after
    all others. None when every item is human-verified."""
    items = queue(store)
    states = {i.id: state(i, review_of(store, i.id)) for i in items}
    first = [i for i in items if not states[i.id].finished]
    later = [i for i in items if states[i.id].deferred]
    return (first or later or [None])[0]


def progress(store: ReviewStore) -> dict[str, int]:
    items = queue(store)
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
