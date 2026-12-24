"""Dev/test split: 50/50 per type (stratified), fixed seed.

Smoke questions, and questions close to them, may only be in dev: they were looked at
while building the pipeline. An item is forced into dev when its notes carry a
"[smoke" tag ("[smoke:Q3]", "[smoke-like:Q4]") or its gold chunks overlap the gold
chunks of a smoke question.

The split is assigned once. Re-running refuses to move items unless --force is given,
because moving a test item into dev after looking at results leaks the test set.

    python -m app.evaluation.split [--dataset PATH] [--seed 20261224] [--force]
"""

from __future__ import annotations

import argparse
import random
import sys
from collections import Counter
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation.dataset import EvalItem

DEFAULT_SEED = 20261224
SMOKE_TAG = "[smoke"
# Gold chunks of the smoke questions in app.rag.smoke (Q5 and Q6 must be refused).
SMOKE_GOLD: frozenset[str] = frozenset(
    {"d25-k1", "d25-k2", "d25-k3", "d25-k4", "d139-k1", "d35-k1", "d17-k1"}
)


class SplitError(ValueError):
    pass


def forced_dev(item: EvalItem) -> bool:
    return SMOKE_TAG in item.notes or bool(SMOKE_GOLD & set(item.gold_chunks))


def assign_splits(items: list[EvalItem], seed: int = DEFAULT_SEED) -> dict[str, str]:
    """Returns {item id: "dev" | "test"}. Each type gets floor(n/2) test items
    (an odd item goes to dev); forced-dev items count toward dev's half."""
    rng = random.Random(seed)
    out: dict[str, str] = {}
    for t in ds.TYPES:
        group = sorted((i for i in items if i.type == t), key=lambda i: i.id)
        forced = [i for i in group if forced_dev(i)]
        free = [i for i in group if not forced_dev(i)]
        n_dev = len(group) - len(group) // 2
        if len(forced) > n_dev:
            raise SplitError(
                f"type {t}: {len(forced)} items must be in dev but dev holds only {n_dev}"
            )
        rng.shuffle(free)
        dev_free = n_dev - len(forced)
        for i in forced + free[:dev_free]:
            out[i.id] = "dev"
        for i in free[dev_free:]:
            out[i.id] = "test"
    return out


def main(argv: list[str] | None = None) -> int:
    from app.config import get_settings

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--dataset", type=Path, default=ds.default_path(get_settings().eval_dir))
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--force", action="store_true", help="re-split items that have a split")
    args = ap.parse_args(argv)

    items = ds.load(args.dataset)
    problems = ds.validate(items)
    if problems:
        print("\n".join(problems))
        return 1
    assigned = assign_splits(items, args.seed)
    moved = [i.id for i in items if i.split and i.split != assigned[i.id]]
    if moved and not args.force:
        print(f"Refusing to move {len(moved)} item(s) between splits: {moved[:10]}")
        print("Use --force only if no result on these items was looked at.")
        return 1
    for i in items:
        i.split = assigned[i.id]
    ds.save(args.dataset, items)
    counts = Counter((i.type, i.split) for i in items)
    print(f"seed={args.seed} dataset={args.dataset}")
    for t in ds.TYPES:
        forced = sum(1 for i in items if i.type == t and forced_dev(i))
        print(
            f"  {t:<12} dev={counts[(t, 'dev')]:>3} test={counts[(t, 'test')]:>3}"
            f"  (forced into dev: {forced})"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
