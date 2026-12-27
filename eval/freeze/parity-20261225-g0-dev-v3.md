# /ask against the frozen run 20261225-g0-dev-v3

Produced by `python -m app.evaluation.parity` (what is compared, and how, is in `backend/app/evaluation/parity.py`). No LLM call was made.

- code: 27d5eb3ff5547a0d51691d4e40a19f8c2970fb85
- result: **identical**

| check, through POST /ask | same |
|---|---|
| top-8: chunk ids, order and version status | 56 / 56 |
| request to the LLM (sha256 of every byte) | 56 / 56 |
| answer, citations, refusal on replay | 56 / 56 |
| largest difference of a similarity score | 0.000000 |
| settings and prompt hashes against eval-freeze-v1 | same |

Questions that differ: none.
