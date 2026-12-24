# 0010. Local web UI for reviewing eval questions

- Status: accepted
- Date: 2026-12-24

## Context
Reviewing 100 questions in the terminal CLI (ADR 0008, 0009) is hard to read: long
clause text, chunk ids typed by hand, no overview of progress. The reviewer also wants
statistics afterwards: when each item was decided and whether it was edited.

## Decision
- One review core, `app/evaluation/review_store.py` (`ReviewStore`): reading, atomic
  writing (temp file + fsync + rename, retried briefly on Windows locks), validation
  (Vietnamese messages; nothing is written on error), progress tracking and undo. The
  CLI (`review.py`) and the web UI (`review_web.py`) are thin front ends over it.
- Web UI: Streamlit, one question per screen, local only. The launcher
  (`python -m app.evaluation.review_web`) binds 127.0.0.1, and the page refuses to
  render on any non-loopback server address. Base font 18px.
- Streamlit is in the `dev` extra only. The Docker image installs a new `test` extra
  (pytest, httpx, ruff) instead of `dev`, so Streamlit is not in the image; the web UI
  tests skip there.
- Progress lives next to the dataset in `qa_v1.review.json`: per item status
  (pending, deferred, verified, dropped), time of the decision, time of the last edit,
  and whether the item differs from the frozen draft `qa_v1.draft.jsonl` (question,
  type, gold, acceptable or reference answer; notes do not count). `verified` in the
  dataset stays the source of truth for scoring.
- Undo restores the three files (dataset, dropped, progress) as they were before the
  last operation, in steps, in memory. Before any operation the store checks that no
  other program changed the files; if one did, it reloads and refuses the operation.

## Consequences
- The CLI and the web UI cannot drift apart; both can be used, though not at once on
  the same file (the outside-change check makes the second one reload instead of
  overwriting).
- Undo history is lost when the UI restarts; the files themselves are always saved.
- `qa_v1.draft.jsonl` must never be edited; "edited" statistics are measured against it.
