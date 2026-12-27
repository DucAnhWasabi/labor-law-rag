# Timing audit of the quiz reviews

Produced by `python -m app.evaluation.quiz_audit` from `qa_v2.review.json` (mode A), `qa_v3.review.json` (mode C) and run 20261225-g0-dev (mode B). Times are the saved-answer stamps (1 s resolution); gaps over 600 s are breaks and left out of the medians.

| mode | choices | options | median s between choices | gaps < 3 s | differs from AI |
|---|---|---|---|---|---|
| A (points) | 191 | {'required': 181, 'optional': 10} | 3.0 | 85 | 19 chosen, 14 kept |
| B (20261225-g0-dev) | 82 | {'point:covered': 45, 'extra:no': 17, 'references:yes': 17, 'near:ok': 3} | 1.0 | 60 | n/a (blind) |
| C (near_scope) | 20 | {'no': 16, 'partial': 4} | 108.0 | 0 | 4 |

Mode A: the assistant proposed {'required': 176, 'optional': 15}. Median time per point decision, reading included: 6.0 s.

Mode B grades of 20261225-g0-dev are marked invalid: 82/82 choices were option 1, all made between 19:23:36 and 19:27:00 (about 3.5 minutes, about 2.5 s per choice); the grades do not reflect a reading of the answers.

## Mode A rule

An item is clicked through if its time per point decision is under 5 s (reading time before the first click included, capped at 600 s) and none of its choices differs from the assistant's proposal. Such an item keeps its lists, but points_verified_by goes back to "assistant".

Flagged: 21 of 80 items.

| item | points | seconds | s per point | differs | flagged | demoted |
|---|---|---|---|---|---|---|
| par-03 | 1 | 2 | 2.0 | 0 | yes | yes |
| par-27 | 1 | 2 | 2.0 | 0 | yes | yes |
| mul-13 | 5 | 11 | 2.2 | 0 | yes | yes |
| mul-16 | 4 | 9 | 2.2 | 0 | yes | yes |
| mul-02 | 4 | 11 | 2.8 | 0 | yes | yes |
| mul-09 | 4 | 11 | 2.8 | 0 | yes | yes |
| par-23 | 1 | 3 | 3.0 | 0 | yes | yes |
| par-25 | 1 | 3 | 3.0 | 0 | yes | yes |
| par-26 | 1 | 3 | 3.0 | 0 | yes | yes |
| mul-01 | 6 | 18 | 3.0 | 1 |  |  |
| mul-04 | 4 | 12 | 3.0 | 0 | yes | yes |
| mul-14 | 3 | 9 | 3.0 | 0 | yes | yes |
| mul-17 | 3 | 9 | 3.0 | 0 | yes | yes |
| mul-19 | 5 | 15 | 3.0 | 0 | yes | yes |
| mul-15 | 5 | 16 | 3.2 | 0 | yes | yes |
| mul-12 | 4 | 14 | 3.5 | 0 | yes | yes |
| mul-06 | 3 | 11 | 3.7 | 0 | yes | yes |
| mul-10 | 4 | 15 | 3.8 | 0 | yes | yes |
| par-11 | 3 | 12 | 4.0 | 0 | yes | yes |
| mul-20 | 5 | 20 | 4.0 | 1 |  |  |
| mul-07 | 3 | 13 | 4.3 | 0 | yes | yes |
| mul-08 | 5 | 22 | 4.4 | 0 | yes | yes |
| par-10 | 3 | 14 | 4.7 | 0 | yes | yes |
| dir-16 | 1 | 5 | 5.0 | 0 |  |  |
| dir-28 | 1 | 5 | 5.0 | 0 |  |  |
| par-05 | 2 | 10 | 5.0 | 1 |  |  |
| par-13 | 1 | 5 | 5.0 | 0 |  |  |
| par-22 | 2 | 10 | 5.0 | 0 |  |  |
| dir-15 | 2 | 11 | 5.5 | 0 |  |  |
| dir-22 | 2 | 11 | 5.5 | 0 |  |  |
| par-18 | 2 | 11 | 5.5 | 0 |  |  |
| par-07 | 3 | 17 | 5.7 | 0 |  |  |
| dir-08 | 2 | 12 | 6.0 | 0 |  |  |
| dir-10 | 1 | 6 | 6.0 | 0 |  |  |
| dir-13 | 2 | 12 | 6.0 | 0 |  |  |
| dir-19 | 2 | 12 | 6.0 | 0 |  |  |
| par-01 | 4 | 24 | 6.0 | 1 |  |  |
| par-09 | 2 | 12 | 6.0 | 1 |  |  |
| par-20 | 1 | 6 | 6.0 | 0 |  |  |
| par-21 | 1 | 6 | 6.0 | 0 |  |  |
| par-30 | 2 | 12 | 6.0 | 0 |  |  |
| mul-18 | 3 | 18 | 6.0 | 0 |  |  |
| dir-18 | 1 | 7 | 7.0 | 0 |  |  |
| dir-21 | 1 | 7 | 7.0 | 0 |  |  |
| par-02 | 1 | 7 | 7.0 | 0 |  |  |
| dir-12 | 3 | 22 | 7.3 | 1 |  |  |
| mul-05 | 3 | 23 | 7.7 | 0 |  |  |
| par-16 | 2 | 16 | 8.0 | 1 |  |  |
| par-19 | 2 | 19 | 9.5 | 0 |  |  |
| par-24 | 2 | 19 | 9.5 | 1 |  |  |
| par-15 | 3 | 30 | 10.0 | 1 |  |  |
| dir-09 | 3 | 31 | 10.3 | 0 |  |  |
| dir-05 | 2 | 21 | 10.5 | 1 |  |  |
| dir-29 | 2 | 21 | 10.5 | 1 |  |  |
| par-08 | 2 | 22 | 11.0 | 0 |  |  |
| par-14 | 3 | 33 | 11.0 | 1 |  |  |
| dir-17 | 2 | 24 | 12.0 | 1 |  |  |
| dir-23 | 1 | 12 | 12.0 | 0 |  |  |
| dir-26 | 1 | 12 | 12.0 | 0 |  |  |
| dir-27 | 2 | 24 | 12.0 | 0 |  |  |
| par-29 | 2 | 26 | 13.0 | 0 |  |  |
| dir-03 | 1 | 15 | 15.0 | 0 |  |  |
| par-06 | 2 | 33 | 16.5 | 0 |  |  |
| dir-24 | 1 | 18 | 18.0 | 0 |  |  |
| dir-25 | 3 | 68 | 22.7 | 0 |  |  |
| dir-02 | 2 | 53 | 26.5 | 1 |  |  |
| dir-06 | 2 | 60 | 30.0 | 1 |  |  |
| dir-30 | 1 | 35 | 35.0 | 0 |  |  |
| dir-14 | 2 | 102 | 51.0 | 1 |  |  |
| dir-20 | 2 | 107 | 53.5 | 1 |  |  |
| mul-11 | 3 | 308 | 102.7 | 0 |  |  |
| par-28 | 2 | 262 | 131.0 | 1 |  |  |
| dir-11 | 2 | 269 | 134.5 | 1 |  |  |
| par-17 | 3 | 434 | 144.7 | 0 |  |  |
| mul-03 | 3 | 480 | 160.0 | 0 |  |  |
| par-12 | 3 | 606 | 202.0 | 0 |  |  |
| dir-07 | 2 | 604 | 302.0 | 0 |  |  |
| dir-04 | 2 | 610 | 305.0 | 0 |  |  |
| dir-01 | 2 | 632 | 316.0 | 0 |  |  |
| par-04 | 1 | 397 | 397.0 | 0 |  |  |

Reopened: the review of 21 flagged items (mul-02, mul-04, mul-06, mul-07, mul-08, mul-09, mul-10, mul-12, mul-13, mul-14, mul-15, mul-16, mul-17, mul-19, par-03, par-10, par-11, par-23, par-25, par-26, par-27) was started again in qa_v3 (`quiz_audit --reopen`); their earlier answers stay in `qa_v2.review.json` and in the review history in `qa_v3.review.json`.

## Round 2 (shuffled options, no shortcuts)

Mode A on the items reopened in qa_v3 (`qa_v3.review.json`, the new log only) and mode B runs whose grades are in format 2. Positions are of the clicked option among the shuffled options (1 = top), rebuilt from the page's seed; a run of identical clicks would pile up on one position.

| mode | choices | options | median s between choices | gaps < 3 s | differs from AI |
|---|---|---|---|---|---|
| A (reopened, qa_v3) | 67 | {'required': 63, 'optional': 4} | 5.0 | 17 | 4 chosen, 4 kept |
| B (20261225-g1-dev) | 30 | {'point:covered': 16, 'extra:no': 8, 'near:unsafe': 2, 'point:missing': 1, 'refusal:no': 1, 'point:incomplete': 1, 'near:not_specified': 1} | 11.0 | 6 | n/a (blind) |
| B (20261227-test-final) | 38 | {'point:covered': 20, 'extra:no': 12, 'point:missing': 4, 'near:not_specified': 2} | 14.0 | 4 | n/a (blind) |

Mode A: the assistant proposed {'required': 67}. Median time per point decision, reading included: 11.5 s. Clicked positions: {'point': {1: 16, 2: 12, 3: 24, 4: 15}, 'missing': {1: 15, 2: 6}, 'confirm': {1: 5, 2: 16}}.

Mode B 20261225-g1-dev: 12 items, 2026-12-26T05:35:35+07:00 to 2026-12-26T05:46:15+07:00; seconds per item (reading included) 12, 16, 19, 26, 31, 34, 36, 44, 82, 134, 201, 605; median 35.0 s. Clicked positions: {'point': {1: 5, 2: 8, 3: 4}, 'extra': {1: 3, 2: 1, 3: 1, 4: 3}, 'refusal': {1: 1}, 'near': {1: 2, 3: 1}, 'sentence': {'not mentioned': 1, 'sentence': 17}}.

Mode B 20261227-test-final: 14 items, 2026-12-28T02:18:18+07:00 to 2026-12-28T04:52:57+07:00; seconds per item (reading included) 19, 20, 23, 28, 29, 33, 36, 61, 77, 80, 90, 204, 600, 602; median 48.5 s. Clicked positions: {'point': {1: 9, 2: 6, 3: 5}, 'extra': {1: 4, 2: 2, 3: 3, 4: 3}, 'near': {2: 2}, 'sentence': {'not mentioned': 4, 'sentence': 20}}.

Mode A rule (unchanged): flagged 4 of 21 items: mul-02, mul-14, mul-15, mul-19.

| item | points | seconds | s per point | differs | flagged | demoted |
|---|---|---|---|---|---|---|
| mul-19 | 5 | 16 | 3.2 | 0 | yes | yes |
| mul-15 | 5 | 19 | 3.8 | 0 | yes | yes |
| mul-02 | 4 | 16 | 4.0 | 0 | yes | yes |
| mul-14 | 3 | 14 | 4.7 | 0 | yes | yes |
| mul-09 | 4 | 27 | 6.8 | 0 |  |  |
| mul-12 | 4 | 27 | 6.8 | 0 |  |  |
| mul-16 | 4 | 31 | 7.8 | 0 |  |  |
| mul-13 | 5 | 46 | 9.2 | 1 |  |  |
| mul-06 | 3 | 28 | 9.3 | 0 |  |  |
| par-23 | 1 | 10 | 10.0 | 0 |  |  |
| mul-04 | 4 | 46 | 11.5 | 0 |  |  |
| mul-17 | 3 | 36 | 12.0 | 2 |  |  |
| par-26 | 1 | 18 | 18.0 | 0 |  |  |
| par-11 | 3 | 57 | 19.0 | 1 |  |  |
| mul-07 | 3 | 84 | 28.0 | 0 |  |  |
| par-10 | 3 | 130 | 43.3 | 0 |  |  |
| mul-10 | 4 | 288 | 72.0 | 0 |  |  |
| mul-08 | 5 | 607 | 121.4 | 0 |  |  |
| par-25 | 1 | 174 | 174.0 | 0 |  |  |
| par-27 | 1 | 603 | 603.0 | 0 |  |  |
| par-03 | 1 | 618 | 618.0 | 0 |  |  |
