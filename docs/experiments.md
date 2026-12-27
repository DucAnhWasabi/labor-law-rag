# Experiments

This file collects what was tried and what came out of it, including results that
were not good. Every number below is copied from a report written by a script that
was actually run. Each section names that script, its run directory and the dataset.
All runs use the **dev split** only. The test split has not been run.

Unless a section says otherwise: as_of 2026-12-24, 40 answerable dev questions,
mean [bootstrap 95% CI] with 10 000 resamples and seed 20261224. Differences are
paired, on the same questions.

## 1. Retrieval (ADR 0013)

### R0-R3: dense, BM25, hybrid, full reranker

- **Script:** `python -m app.evaluation.retrieval_eval --split dev`
- **Run:** `eval/runs/20261225-retrieval-dev/` (dataset qa_v1, git 42488b7, dirty tree)
- **Configs:**
  - R0 is dense bge-m3 (cosine, top 8);
  - R1 is BM25 over pyvi-segmented text;
  - R2 is RRF (k=60) of R0 and R1;
  - R3 takes the top 30 of R2 and reranks them with bge-reranker-v2-m3.
- No LLM is called.

| config | Hit@1 | Recall@8 | MRR | latency p50 / p95 ms |
|---|---|---|---|---|
| R0 dense | 0.725 | 0.950 | 0.808 | 406 / 2415 |
| R1 BM25 | 0.650 | 0.881 | 0.729 | 8 / 27 |
| R2 hybrid RRF | 0.775 | 0.919 | 0.838 | 413 / 2442 |
| R3 R2 + reranker (30 candidates) | 0.875 | 0.969 | 0.907 | 29403 / 46287 |

**What we found:**
- **BM25 alone is worse than dense on every metric.**
- **Hybrid gives no clear gain.** For R2 − R0, every CI contains 0: Recall@8 −0.031 [−0.094, +0.013] and MRR +0.030 [−0.023, +0.091]. Recall@8 is even a little lower. R2 is not adopted.
- **The full reranker helps ranking but is far too slow.**
  - R3 − R0: Hit@1 +0.150 [+0.025, +0.275], MRR +0.099 [+0.023, +0.184].
  - Reranking 30 candidates per question takes p50 29 s (the rerank stage alone is 29 084 ms), on a CPU shared with other containers.
  - Peak RSS was 3740 MB.
  - That latency is not usable for /ask, so R3 is not adopted.

### R4: fewer candidates reranked, full precision and int8

- **Script:** `python -m app.evaluation.retrieval_r4 --split dev`
- **Run:** `eval/runs/20261225-retrieval-r4-dev/` (dataset qa_v2, whose gold is identical to qa_v1; git eb82d52, clean tree; 4 torch threads)
- **Configs:**
  - R4-N reranks the dense top N (N = 10, 15, 20) with the same reranker;
  - the `-int8` variants use torch dynamic int8 quantization of the Linear layers.
- **Selection rule:** fixed in code at commit 290073b, before the run.
  - A config qualifies if its p95 for embedding + dense search + its own reranking is ≤ 3000 ms, **and** the paired MRR difference against R0 has a 95% CI lower bound above 0.
  - Among qualifying configs, take the highest MRR, then the lower p95.
  - If none qualifies, keep R0.

| config | Hit@1 | Recall@5 | Recall@8 | MRR | MRR − R0 [CI] | p50 / p95 ms |
|---|---|---|---|---|---|---|
| R0 | 0.725 | 0.887 | 0.950 | 0.808 | — | 6233 / 15290 |
| R4-10 | 0.850 | 0.950 | 0.950 | 0.890 | +0.082 [+0.015, +0.152] | 13277 / 28943 |
| R4-15 | 0.850 | 0.950 | 0.950 | 0.883 | +0.076 [+0.011, +0.144] | 17341 / 29912 |
| R4-20 | 0.875 | 0.956 | 0.956 | 0.908 | +0.101 [+0.024, +0.185] | 22321 / 37061 |
| R4-10-int8 | 0.825 | 0.938 | 0.950 | 0.874 | +0.066 [+0.002, +0.134] | 9478 / 22709 |
| R4-15-int8 | 0.825 | 0.912 | 0.950 | 0.868 | +0.060 [−0.002, +0.127] | 11654 / 24342 |
| R4-20-int8 | 0.850 | 0.894 | 0.931 | 0.885 | +0.078 [+0.004, +0.163] | 14880 / 26906 |

**Result: no config meets p95 ≤ 3 s, so R0 is kept.**
- **The reranking stage alone is already over budget.**
  - The fastest config, R4-10-int8, has a rerank-stage p50 of 3437 ms and a p95 of 8679 ms.
  - So the outcome does not depend on the embedding latency, which was unusually slow in this run (see the caveat below).
  - Every config except R4-15-int8 met the MRR condition.
- **Sending 5 clauses instead of 8.** We compared the Recall@5 of each R4 config with the Recall@8 of R0 (0.950):
  - R4-10 and R4-15 tie it at +0.000 [+0.000, +0.000];
  - R4-20 is +0.006 [+0.000, +0.019];
  - the int8 configs lose −0.013, −0.037 and −0.056.
- **Question-level changes at Hit@1.**
  - The full-precision R4 configs move dir-05, par-01, par-16, par-23, mul-05 and mul-13 from miss to hit. R4-20 also adds mul-02.
  - Every R4 config loses par-03.
  - Only R4-20 (both variants) brings mul-02's gold into the top 8. R4-20-int8 drops par-26 from the top 8.
- **int8 did not pay off.**
  - It roughly halves rerank time, but costs ranking quality.
  - RSS after loading the int8 copy rose from 1058 to 3822 MB, because both reranker copies were in the process. Peak RSS was 5464 MB.
  - Loading took 24.3 s, against 7.5 s for full precision.
- ONNX export was not tried.

**The earlier R4 latencies are suspected to have been measured short of RAM.**
- In the six-config run, embedding the query took p50 6429 ms and p95 15 272 ms. The R0-R3 run measured p50 396 ms and p95 2353 ms for the same model.
- That process held bge-m3 and both reranker copies, with a peak RSS of 5464 MB on a 7.6 GB machine shared with other containers.
- So the latencies of that run, R0 included, should not be taken at face value.

### R4-10-int8 measured again, alone

- **Script:** `python -m app.evaluation.retrieval_r4 --split dev --configs R4-10-int8`
- **Run:** `eval/runs/20261225-retrieval-r4-int8-dev/` (git 4c81b93, clean tree)
- **Setup:** the process loads only bge-m3 and the int8 reranker. Machine memory and swap are sampled every 0.5 s.
- **The same rule as above applies.**

| config | Hit@1 | Recall@5 | MRR | MRR − R0 [CI] | p50 / p95 ms |
|---|---|---|---|---|---|
| R0 | 0.725 | 0.887 | 0.808 | — | 236 / 446 |
| R4-10-int8 | 0.825 | 0.938 | 0.874 | +0.066 [+0.002, +0.134] | 3907 / 8957 |

| stage | p50 ms | p95 ms |
|---|---|---|
| embed | 219 | 424 |
| dense search | 13 | 21 |
| rerank, 10 candidates, int8 | 3604 | 8340 |

**Result: still R0.**
- **Embedding is back to normal.** p50 219 ms, against 6429 ms in the six-config run. That supports the RAM explanation for the embedding times of the first run.
- **The rerank stage alone is still over 3 s.** Its p50 of 3604 ms and p95 of 8340 ms are close to the first run's 3437 / 8679 ms. So the reranker is slow on this CPU whatever the memory.
- **Swap was not idle.**
  - Swap used rose from 1209 to 1386 MB (of 2048 MB). It was already in use before the run started, by other processes.
  - During the timed questions, 2099 pages were swapped in and 31 538 out. Lowest available memory: 2466 of 7788 MB.
  - Peak RSS of the process: 4941 MB (bge-m3 plus the int8 copy, which is made from a full-precision load).
  - So some memory pressure remained, and an unshared machine might rerank faster. But the 3 s budget is missed by a factor of almost 3 at p95.

## 2. Generation baseline G0 (ADR 0012)

- **Script:** `python -m app.evaluation.run --split dev`
- **Run:** `eval/runs/20261225-g0-dev/` (dataset qa_v2, judge v2 = qwen/qwen3.8-27b)
- **Setup:**
  - The answers are the cached baseline answers from openai/gpt-oss-120b, with R0 retrieval.
  - No live answer call was made, so no answer latency was measured.
  - All 47 dev items are graded (40 answerable, 7 refusal items).

| metric | value |
|---|---|
| correctness | 0.800 [0.713, 0.875] |
| fully correct | 0.625 [0.475, 0.775] |
| required-point coverage | 0.808 [0.719, 0.890] |
| faithful (no unsupported or wrong extra claim) | 0.950 [0.875, 1.000] |
| citation support | 0.925 [0.850, 1.000] |
| citation precision / recall | 0.904 / 0.950 |
| false refusal | 0.000 |

By question type, correctness was:
- direct: 0.900 (n=15);
- paraphrase: 0.800 (n=15);
- multi_chunk: 0.650 (n=10).

We grouped the 15 answers that were not fully correct by cause. This grouping was done by hand, from the judge notes and the context each answer was given.
- **2 are retrieval misses:** the gold clause was not in the context.
  - mul-02: Điều 124 was not retrieved.
  - par-25: d175-k1 was missing.
- **13 had the gold clause in the context, but the answer left out required points.** The omissions were:
  - conditions or scope;
  - a companion limit;
  - a procedure or consequence.
- This is the target of G1 (section 4).

**Judge v2 is checked by a human on 12 answers only (section 5).**
- Every other judge number in this file (correctness, coverage, faithful, citation support, and the near_scope classes) is the judge model's alone.
- The first human grading of G0 answers (quiz mode B, 17 answered items) is marked invalid and not used anywhere: all 82 choices were option 1, made in about 3.5 minutes. The file is `eval/runs/20261225-g0-dev/human/quiz_grades.json`, and ADR 0015 records why.
- This section's run uses the qa_v2 lists from before the second points review. Three items' points changed after it (par-11 and mul-13 in dev), and this run was not graded again. The rejudged G0 numbers are those of `20261225-g0-dev-v3` in section 4.

## 3. Refusal on near_scope questions (ADR 0014)

- **Script:** `python -m app.evaluation.run --split dev --dataset ../eval/datasets/qa_v3.jsonl`
- **Run:** `eval/runs/20261225-g0-dev-v3/` (dataset qa_v3, G0 configuration: R0 retrieval, baseline prompt)
- **Questions:**
  - qa_v3 adds 9 dev near_scope questions that the user confirmed in mode C to be unanswerable from the Code, to the 4 near_scope questions already in the dev split.
  - The 47 older items were answered from cache and are identical to G0.

| metric | value |
|---|---|
| correct refusal, near_scope | 0.692 [0.462, 0.923] (n=13) |
| correct refusal, off_topic | 1.000 (n=3) |
| false refusal | 0.000 |

**Wrongly answered (4 of 13).**
- The system answered nsc-05, nsc-12, nsc-13 and nsc-20 instead of refusing.
- In each case it applied a nearby general clause to a situation the Code does not settle directly. For example, nsc-13 applies the Điều 35 notice periods to seafarers.
- Of the 9 new questions, 8 were refused correctly; nsc-20 was answered. Of the 4 older ones, only nsc-14 was refused.

**Limit.** The sample is small (n=13), so the CI is wide. These numbers are the baseline that G1-G3 must keep or improve.

## 4. G1: answer prompt that asks for every condition, limit, exception, procedure and consequence (ADR 0015)

- **Script:** `python -m app.evaluation.compare_gen --base 20261225-g0-dev-v3 --candidate 20261225-g1-dev`
- **Report:** `eval/runs/20261225-g1-dev/compare_20261225-g0-dev-v3.judge-v2.md`. The numbers in this section are under judge v2. Section 7 gives them under judge v3; the file without `.judge-v2` is the v3 report.
- **Setup:**
  - Only the answer prompt changes (`ANSWER_PROMPT=g1`). Retrieval is R0, and every other setting is as in G0.
  - Both runs are on qa_v3 dev, as it stands after the second points review.
  - The answers of par-11 and mul-13, whose points changed, were graded again in both runs with `python -m app.evaluation.rejudge`. The old verdicts stay in `results.jsonl`, and the change is recorded in each `config.json` under `dataset_updates`.
- **Comparison:** all 56 dev items have an answer and a verdict on both sides. 39 answerable items are judged on both sides; par-04 was refused by G1 and is not paired.

**Not accepted.** The rule fixed before the run fails on rule 3.

| rule | holds |
|---|---|
| 1. fully correct rises (paired, n=39) | yes: 0.615 -> 0.667, +0.051 [+0.000, +0.128] |
| 2. at most 1 false refusal | yes: 1 (par-04) |
| 3. unsafe not more | **no: 2 -> 3** (nsc-05, nsc-13, and now nsc-20) |
| 4. faithful drops by at most 1 | yes: 37 -> 36 |

| metric (paired, n=39) | G0 | G1 | difference [95% CI] |
|---|---|---|---|
| correctness | 0.795 | 0.808 | +0.013 [-0.026, +0.064] |
| required coverage | 0.808 | 0.848 | +0.041 [+0.006, +0.085] |
| faithful | 0.949 | 0.923 | -0.026 [-0.128, +0.051] |
| citation precision | 0.902 | 0.879 | -0.022 [-0.067, +0.021] |

| | G0 | G1 |
|---|---|---|
| answer length, mean chars / words (n=39) | 207 / 45 | 321 / 70 |
| answer tokens in / out, mean per question (n=56) | 2256 / 353 | 2389 / 391 |

| type | n | fully correct G0 -> G1 | coverage G0 -> G1 | refused G0 -> G1 |
|---|---|---|---|---|
| direct | 15 | 12 -> 13 | 0.889 -> 0.922 | 0 -> 0 |
| paraphrase | 15 (14 paired) | 8 -> 9 | 0.762 -> 0.821 | 0 -> 1 |
| multi_chunk | 10 | 4 -> 4 | 0.750 -> 0.775 | 0 -> 0 |
| near_scope | 13 | classes: refused 9 / not_specified 2 / unsafe 2 -> refused 9 / not_specified 1 / unsafe 3 | | 9 -> 9 |
| off_topic | 3 | | | 3 -> 3 |

- **Not correct -> correct:** dir-01, par-11.
- **Correct -> not correct:** none.
- **Rule 3:** the new unsafe answer is nsc-20. G0 said the Code is silent; G1 applies the break of Điều 109 to domestic workers. The report quotes the answers verbatim.
- **Not faithful in G1:** par-25, mul-02, mul-06. The report quotes them verbatim.

## 5. User vs judge v2 on 12 G1 answers

- **Script:** `python -m app.evaluation.agreement_v2 --run-id 20261225-g1-dev`
- **Report:** `eval/runs/20261225-g1-dev/human/agreement_v2.judge-v2.md`. The numbers in this section are against judge v2. The file without `.judge-v2` is the same script run again after judge v3 (section 7).
- **Grades:** the user's blind mode B grades, `human/quiz_grades.json`, format 2. They were made after the second points review, against the current points.
- **Sample:** 8 answerable answers and 4 near_scope items. A small sample, so these are counts, not estimates.

| level | n | agree | kappa |
|---|---|---|---|
| required point (the user's "thiếu" counted as the judge's "missing") | 18 | 15 | 0.31 |
| answer correctness | 8 | 5 | 0.14 (weighted 0.14) |
| faithful | 8 | 8 | n/a (all faithful) |
| near_scope class, answered items | 3 | 3 | 1.00 |

- **Point disagreements (3):**
  - mul-13 point 3: the user said "thiếu", the judge said covered.
  - mul-14 point 3 and par-12 point 2: the user said "đủ", the judge said missing. The judge marked a condition as left out (the points of Điều 36; "do sơ suất").
- **Correctness:** these three point disagreements are the three answer-level disagreements.
- **Refused near_scope:** the user first marked the refusal of nsc-14 as wrong.
  - On 2026-12-27 the user confirmed the refusal is right and nsc-14 stays near_scope.
  - Reason: khoản 3 Điều 143 hands the list of light work to the Minister, and the Code does not list it.
  - The change was made with `python -m app.evaluation.human correct`. The first answer stays in `human/quiz_grades.json`, and the new one records what it replaces and why.
  - The near_scope class "refused" is given by rule, so it has no judge view to compare.
- **Against judge v3** (after the upgrade of section 7, same script):
  - Points agree 14 of 18, kappa 0.22. The new disagreement is mul-14 point 2: the user said "đủ", the judge said missing.
  - Correctness still agrees 5 of 8.
  - Judge v3's explanation of par-12 in G1 is empty, and its point note is the single letter "t". The judge is frozen, so this verdict stays as it is.

## 6. Who verified the points (qa_v3)

- **Script:** `python -m app.evaluation.quiz_audit --run-id 20261225-g0-dev --run-id 20261225-g1-dev --apply`
- **Report:** `eval/datasets/quiz_audit.md`, section "Round 2".
- **Round 2:** the 21 items flagged in the first audit were reviewed again in mode A, with shuffled options and a confirm step.
  - The same rule (under 5 s per point and no choice that differs from the assistant) flags 4 of them: mul-02, mul-14, mul-15, mul-19.
  - Their `points_verified_by` went back to "assistant".
  - The clicked positions are spread over all options, with no pile-up on one position.
- **Mode B (G1) timing:** 30 choices over 12 items in about 11 minutes, median 11 s between choices. The clicked positions are spread over all options as well.

| split | answerable items | points verified by the user | by the assistant |
|---|---|---|---|
| dev | 40 | 37 | 3 (mul-02, mul-14, mul-15) |
| test | 40 | 39 | 1 (mul-19) |

**Points changed in round 2:**
- par-11 and mul-13 (dev) each moved one point from required to optional.
- mul-17 (test) moved two points from required to optional.

## 7. Judge v3, frozen (ADR 0016)

- **Change:** judge v3 adds one general rule to the v2 prompt. A condition the question already states need not be repeated by the answer. Nothing else changes.
- **Script:** `python -m app.evaluation.rejudge --run-id RUN --judge-upgrade`, on 20261225-g0-dev-v3 and 20261225-g1-dev.
- **What was graded again:** v3 only loosens, so only answers that were not fully correct under v2 were graded again. Fully correct answers keep their v2 verdict. Each `config.json` records the lists under `judge_updates`, and the v2 verdicts stay in `results.jsonl`.

| run | graded again | kept (fully correct under v2) | correctness changed |
|---|---|---|---|
| G0 | 15 | 25 | mul-02: incorrect -> partial |
| G1 | 13 | 26 | par-25: incorrect -> partial |

- **No answer became fully correct.**
- **Faithful moved in both directions:** G0 mul-02 became faithful; G0 par-25 became not faithful. A rule that only loosens cannot explain the second change. It is the judge's run-to-run variation.
- **G3 was graded by v3 directly.**
- **The judge is frozen from here to the end of the project.**

G1 against G0, both under judge v3 (`eval/runs/20261225-g1-dev/compare_20261225-g0-dev-v3.md`):

| rule | holds |
|---|---|
| 1. fully correct rises (paired, n=39) | yes: 0.615 -> 0.667, +0.051 [+0.000, +0.128] |
| 2. at most 1 false refusal | yes: 1 (par-04) |
| 3. unsafe not more | **no: 2 -> 3** |
| 4. faithful drops by at most 1 | yes: 37 -> 36 |

G1 is still not accepted.

## 8. G3: G1 prompt plus an answer check (ADR 0016)

- **Script:** `python -m app.evaluation.compare_gen --base 20261225-g0-dev-v3 --candidate 20261226-g3-dev --rule g3 --draft 20261225-g1-dev`
- **Report:** `eval/runs/20261226-g3-dev/compare_20261225-g0-dev-v3.md`. G3 against G1, for information: `compare_20261225-g1-dev.md` in the same directory.
- **Setup:** G3 does not write a new answer.
  - It takes the G1 draft from the cache and makes one more LLM call, with the same model (gpt-oss-120b, which is not the judge model).
  - That call splits the draft into ideas. Each idea gets a chunk id, a verbatim quote, a situation, polarity, and whether it answers the question.
  - The backend checks each quote against its chunk and drops ideas that fail.
  - If no kept idea answers the question, G3 refuses with `not_specified`.
  - This includes G2.
- **Dataset:** qa_v3 dev, judge v3.

**Not accepted.** Rules 2, 3, 4 and 5 fail.

| rule | holds |
|---|---|
| 1. fully correct rises (paired, n=38) | yes: 0.632 -> 0.684, +0.053 [+0.000, +0.132] |
| 2. at most 1 false refusal | **no: 2** (par-04, par-12) |
| 3. unsafe not more | **no: 2 -> 3** |
| 4. faithful drops by at most 1 | **no: 36 -> 34** |
| 5. unsafe falls | **no: 2 -> 3** |

| metric (paired, n=38) | G0 | G3 | difference [95% CI] |
|---|---|---|---|
| correctness | 0.816 | 0.829 | +0.013 [-0.026, +0.066] |
| required coverage | 0.820 | 0.822 | +0.002 [-0.042, +0.053] |
| faithful | 0.947 | 0.895 | -0.053 [-0.158, +0.053] |
| citation precision | 0.899 | 0.898 | -0.001 [-0.044, +0.043] |

- **Against G1:**
  - Fully correct is the same: 0.684 and 0.684, n=38. No question changed result.
  - Coverage is 0.844 -> 0.822; citation precision is 0.876 -> 0.898.
  - par-12 is a new false refusal.
  - The unsafe answers are the same three: nsc-05, nsc-13, nsc-20.
- **Answer check:**
  - **Ideas:** 94 ideas, 10 dropped, over 9 questions.
  - **Drop reasons:**
    - chunk_not_in_context 6: concluding sentences that the check gave no chunk id.
    - text_not_in_draft 3: the check rewrote the draft sentence instead of copying it.
    - quote_not_in_chunk 2.
    - No idea was dropped as not_applicable or for polarity, including in the three unsafe answers.
  - **Reasons add up to 11 for 10 dropped ideas.** One idea can fail more than one check. The par-12 idea failed two: quote_not_in_chunk and text_not_in_draft. It is counted once under each reason.
  - **Effect of the drops**, by the rule fixed in ADR 0016:
    - right 1: mul-06;
    - wrong 3: mul-16, par-12, par-17;
    - no effect 5.
  - **mul-06 was not a right drop.** The rule counts it as right only because G1's verdict for mul-06 was "not faithful", and that verdict was a judge error.
    - Both dropped ideas are supported by d46-k3 and d47-k3, which were in the context.
    - They were dropped as chunk_not_in_context because the check gave them no chunk id.
    - So by content the drops were: right 0, wrong 4 (mul-06, mul-16, par-12, par-17), no effect 5.
- **Lesson:** the check ran on the same model as the answer (gpt-oss-120b), and it repeated the answer's mistakes.
  - It found nothing wrong with the three unsafe answers, which apply a general clause to a case the Code leaves to another text.
  - It kept the mul-02 idea that turns the ban of Điều 127 into a permitted form of discipline.
  - What it did drop, it dropped for form: a missing chunk id, a reworded sentence, a misquoted quote.
  - A check meant to catch the answer model's errors needs a different model, or a check that does not depend on a model's reading.
- **Cost of the check:**
  - Latency over the 30 live calls: p50 2150 ms, p95 3474 ms.
  - Tokens, mean per question: 1824 in, 990 out.

G3 was the last generation experiment.

## 9. Final configuration and the test freeze (ADR 0017)

- **Final configuration:** R0 dense retrieval (bge-m3, top-k 8), the G0 answer prompt (`ANSWER_PROMPT=v1`, no answer check), judge v3.
  - G1 and G3 were not accepted.
  - The retrieval experiments end here, without a full eval of R1-R4 with generation.
- **Freeze:** `python -m app.evaluation.freeze write`, file `eval/freeze/eval-freeze-v1.json`, git tag `eval-freeze-v1`.
  - It records the sha256 of qa_v3, the answer prompt, judge v3, the near_scope judge and every pinned setting.
  - It also records, for every run made before it, its split and how many test ids it holds. Every run was on dev and held none.
- **Test run:** run once on the frozen configuration (section 10). After its results are seen, no code, prompt, gold or judge changes. A wrong label found then goes to the limitations only.

## 10. The test run (once, at eval-freeze-v1)

- **Script:** `python -m app.evaluation.run --split test --allow-test --dataset /eval/datasets/qa_v3.jsonl --run-id 20261227-test-final`
- **Run:** started at git tag `eval-freeze-v1`. All 56 verified test items were answered and judged, with 0 errors.
  - The daily quota stopped it twice; it was resumed with the same run id.
  - Nine items (par-09, par-13, par-15, par-30, mul-03, mul-07, mul-09, mul-10, mul-20) first stopped with an error. On resume, the answer was reused from the cache this same run had written, so no answer was generated twice.
- **Check:** `python -m app.evaluation.freeze check --run-id 20261227-test-final` says the run matches the freeze. The first answer call of every test item was live (`llm_usage.cached` false), so no test question had been sent before.
- **Human check:** `python -m app.evaluation.human export-by-type --run-id 20261227-test-final` drew the sample without reading the judge.
  - 12 answerable items, 4 per type.
  - The 2 near_scope items the system answered.
- **Results:** reported after the user graded the sample blind. They are in `docs/evaluation.md` section 5, next to the dev numbers. On test, fully correct is 0.675 [0.525, 0.825] (n=40); near_scope unsafe is 1 of 13 (nsc-34); there are no false refusals.
- **Human vs judge v3 on the test sample:**
  - Points agree 20 of 24 (kappa 0.55).
  - Correctness agrees 10 of 12 (kappa 0.67).
  - Source: `eval/runs/20261227-test-final/human/agreement_v2.md`.
