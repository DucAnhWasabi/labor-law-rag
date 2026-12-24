"""Dataset format, the dev/test split, and the checked-in draft dataset."""

import json
from collections import Counter

import pytest

from app.config import Settings
from app.evaluation import dataset as ds
from app.evaluation.dataset import EvalItem
from app.evaluation.split import SplitError, assign_splits, forced_dev
from app.law.chunks import build_chunks
from app.law.loader import load_law

DATASET = ds.default_path(Settings().eval_dir)


def _items(type_: str, n: int, forced: int = 0) -> list[EvalItem]:
    return [
        EvalItem(
            f"{type_}-{i:02d}",
            f"q{i}",
            type_,
            ["d1-k1"] if type_ in ds.ANSWERABLE else [],
            notes="[smoke-like:Q1]" if i < forced else "",
        )
        for i in range(n)
    ]


def test_roundtrip_and_validation(tmp_path) -> None:
    items = _items("direct", 2) + _items("off_topic", 1)
    path = tmp_path / "d.jsonl"
    ds.save(path, items)
    assert ds.load(path) == items
    bad = [
        EvalItem("x", "q", "direct", []),  # answerable without gold
        EvalItem("x", "q", "off_topic", ["d1-k1"]),  # refusal type with gold
        EvalItem("y", "q", "nope", []),
        EvalItem("z", "q", "direct", ["d999-k1"]),
    ]
    bad += [
        EvalItem("w", "q", "direct", ["d1-k1"], acceptable_chunks=["d1-k1"]),  # both lists
        EvalItem("v", "q", "near_scope", [], acceptable_chunks=["d1-k1"]),
        EvalItem("u", "q", "direct", ["d1-k1"], acceptable_chunks=["d888-k1"]),
    ]
    problems = ds.validate(bad, {"d1-k1"})
    assert any("both gold and acceptable" in p for p in problems)
    assert any(p.startswith("v: near_scope must have no gold or acceptable") for p in problems)
    assert any("d888-k1" in p for p in problems)
    assert any("needs gold" in p for p in problems)
    assert any("duplicate id" in p for p in problems)
    assert any("unknown type" in p for p in problems)
    assert any("d999-k1" in p for p in problems)


def test_json_field_order_and_acceptable_roundtrip(tmp_path) -> None:
    item = EvalItem("a", "q", "direct", ["d1-k1"], acceptable_chunks=["d1-k2"])
    assert list(json.loads(item.to_json())) == list(ds.FIELDS)
    ds.save(tmp_path / "x.jsonl", [item])
    assert ds.load(tmp_path / "x.jsonl")[0].acceptable_chunks == ["d1-k2"]


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ds.DatasetError):
        ds.parse_item({"id": "x", "question": "q"})


def test_forced_dev() -> None:
    assert forced_dev(EvalItem("a", "q", "direct", ["d5-k1"], notes="[smoke:Q2]"))
    assert forced_dev(EvalItem("a", "q", "direct", ["d35-k1", "d36-k2"]))  # smoke gold overlap
    assert not forced_dev(EvalItem("a", "q", "direct", ["d36-k2"]))


def test_split_is_stratified_seeded_and_honours_forced_dev() -> None:
    items = _items("direct", 10, forced=3) + _items("near_scope", 5)
    a = assign_splits(items, seed=1)
    assert a == assign_splits(items, seed=1)
    per = Counter((i.type, a[i.id]) for i in items)
    assert per[("direct", "dev")] == 5 and per[("direct", "test")] == 5
    assert per[("near_scope", "dev")] == 3 and per[("near_scope", "test")] == 2  # odd -> dev
    assert all(a[f"direct-{i:02d}"] == "dev" for i in range(3))


def test_split_fails_when_too_many_must_be_in_dev() -> None:
    with pytest.raises(SplitError):
        assign_splits(_items("direct", 4, forced=3))


# --- the checked-in draft dataset -----------------------------------------------------


@pytest.fixture(scope="module")
def draft() -> list[EvalItem]:
    return ds.load(DATASET)


def test_draft_dataset_is_valid(draft) -> None:
    loaded = load_law(Settings().law_raw_dir)
    ids = {c.chunk_id for c in build_chunks(loaded.law, loaded.meta)}
    assert ds.validate(draft, ids) == []


def test_draft_dataset_shape(draft) -> None:
    """Drafted as 30/30/20/14/6, split 50/50 per type. Review may drop items (they move to
    the .dropped file), so the balance may be off by the number dropped per type."""
    dropped_path = ds.dropped_path(DATASET)
    dropped = Counter(i.type for i in ds.load(dropped_path)) if dropped_path.exists() else {}
    for t in ds.TYPES:
        per = Counter(i.split for i in draft if i.type == t)
        assert set(per) <= {"dev", "test"}
        assert abs(per["dev"] - per["test"]) <= 1 + dropped.get(t, 0), t
    assert all(i.split == "dev" for i in draft if forced_dev(i))
    assert all(i.split in ds.SPLITS for i in draft)
