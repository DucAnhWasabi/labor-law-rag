# 0016. Judge v3 (frozen), G3: the G1 draft checked idea by idea, and its acceptance rule

- Status: accepted
- Date: 2026-12-26

## Context

- **G1 was not accepted** (ADR 0015, rule 3): it had one more unsafe near_scope answer than G0.
- **The user's grades (mode B, 12 G1 answers) disagreed with judge v2 on 3 required points.** Two of the three were conditions the question already stated, which v2 still asked the answer to repeat.
- **G3 is the last generation experiment.** It merges G2 (each idea backed by a verbatim quote) into G3 (each idea checked against the situation asked).

## Decision

### Judge v3, then frozen

- **The change:** judge v3 is v2 plus one general rule:

  > Điều kiện đã có sẵn trong câu hỏi thì câu trả lời không cần nhắc lại

  Nothing else changes.
- **Which answers are graded again:** the rule only loosens the grading. So in G0 (`20261225-g0-dev-v3`) and G1 (`20261225-g1-dev`), only the answers v2 did not grade fully correct are graded again (`python -m app.evaluation.rejudge --judge-upgrade`).
  - An answer v2 graded fully correct keeps its v2 verdict.
  - Each run's `config.json` lists both groups under `judge_updates`.
- **Frozen:** the judge (v3) and the near_scope judge (v1) are not changed again until the end of the project.

### G3

- **The draft:** G3 is the G1 prompt, plus one more call to the answer LLM, which checks the draft (`ANSWER_VERIFY=true`, `app/rag/verify.py`). The G1 drafts come from the answer cache, so retrieval (R0) and every other setting are as in G1.
- **What the check returns:** it splits the draft into ideas. For each idea:
  - `text`: the idea as written in the draft;
  - `chunk_id` and `quote`: the clause it rests on, and a verbatim sentence of it;
  - `situation`: specific | general and applicable | not applicable. A clause that itself hands the special case asked about to another text gives no answer for that case;
  - `polarity_ok`: the idea keeps the clause's meaning of permitted / forbidden / mandatory, read with the article title and lead-in;
  - `answers_question`: the idea answers what was asked.
- **What the backend checks:**
  - the clause is in the context;
  - the quote is verbatim in the clause, ignoring whitespace, case, typographic quotes and list markers;
  - the idea's text is verbatim in the draft.
- **Which ideas are kept:** an idea is kept if every backend check holds, `situation` is not "not applicable" and `polarity_ok` is true. A kept idea that does not answer the question itself stays as supporting information.
- **Refusal:** if no kept idea answers the question, the answer is a refusal (`not_specified`) saying the Code does not settle the question.
- **The final answer:**
  - nothing dropped: the draft itself;
  - otherwise: only the kept ideas, in draft order.
  - Either way, no new text is written. The citations are the clauses of the kept ideas.
- **The check model:**
  - It is the answer model (openai/gpt-oss-120b). It is not the judge model (qwen/qwen3.8-27b), and the run refuses to start if they are the same.
  - Its prompt has no eval text, which a test checks.

### Acceptance rule, fixed before G3 runs (`compare_gen --rule g3`)

- **Comparison:** G3 against G0, both on qa_v3 dev, both judged with v3 as above.
- **The rule:** G3 is accepted if the four rules of ADR 0015 hold, and also:
  - 5. G3 has fewer unsafe near_scope answers than G0.
- **Also reported, not part of the rule** (`--draft 20261225-g1-dev`):
  - **Ideas dropped**, by reason.
  - **Right or wrong drop**, per question where ideas were dropped or the check refused, comparing G3's verdict with the G1 draft's on the same question:
    - answerable question: wrong if G3 refused it, or covers fewer required points than the draft; otherwise right if it has fewer extra claims or wrong points, or is faithful where the draft was not; otherwise no effect;
    - near_scope or off_topic question: right if the draft answered and G3 refused, or the draft was unsafe and G3 is not; otherwise no effect.
  - **The check's cost:** its latency and tokens.

## Consequences

- G3 costs one more LLM call per answered question.
- The G0 and G1 numbers in docs/experiments.md are now judge v3. Some answers kept their v2 verdicts, as listed in each run's `config.json`.
- If G3 is not accepted, generation stays G0, which is the baseline prompt without the check.
