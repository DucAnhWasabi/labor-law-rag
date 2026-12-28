"""The answers saved for the same question at different times, side by side. No LLM call.

    python scripts/answer_variability.py      # needs the git history

Every live run of the UI test (frontend/e2e/live.spec.ts) overwrote
docs/screenshots/live-timings.json, so git holds one version per run. The model, prompt and
retrieval were the frozen ones in all of them. Writes eval/variability/live-answers.md.
"""

import json
import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "docs/screenshots/live-timings.json"
OUT = ROOT / "eval/variability/live-answers.md"


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, encoding="utf-8"
    ).stdout


def main() -> None:
    runs = {}  # run_at -> (commit, rows)
    for commit in git("log", "--reverse", "--format=%h", "--", SOURCE).split():
        data = json.loads(git("show", f"{commit}:{SOURCE}"))
        runs.setdefault(data["run_at"], (commit, data["rows"]))
    answers = defaultdict(list)
    for run_at, (commit, rows) in sorted(runs.items()):
        for r in rows:
            answers[r["question"]].append((run_at, commit, r))

    lines = [
        "# The same question, asked again",
        "",
        "Written by `python scripts/answer_variability.py` from the versions of "
        f"`{SOURCE}` in git. Live answers of the frozen configuration, not of the test split. "
        "A few questions show that answers change, not how often or how much.",
        "",
        "| question | live runs | different answers | different sets of cited clauses |",
        "|---|---|---|---|",
    ]
    for q, seen in answers.items():
        texts = {r["answer"] for *_, r in seen}
        cited = {tuple(sorted(r["citations"])) for *_, r in seen}
        lines.append(f"| {q} | {len(seen)} | {len(texts)} | {len(cited)} |")
    for q, seen in answers.items():
        lines += ["", f"## {q}"]
        for run_at, commit, r in seen:
            text = " ".join(r["answer"].split())
            lines += ["", f"- {run_at[:16]}Z, commit `{commit}`, cites {', '.join(r['citations'])}"]
            lines += ["", f"  > {text}"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", "utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(runs)} runs")


if __name__ == "__main__":
    main()
