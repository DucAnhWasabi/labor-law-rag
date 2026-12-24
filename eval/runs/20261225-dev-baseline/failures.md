# Failures of run 20261225-dev-baseline (dev split, 47 verified questions)

Source: `results.jsonl` of this run (answers: openai/gpt-oss-120b; judge:
qwen/qwen3.8-27b), `eval/datasets/qa_v1.jsonl` at commit 80f5662. A question is listed
when the judge did not grade it `correct`, or graded it `faithful = false` or
`references_match = no`, or when a refusal type was answered / an answerable type was
refused. 18 of 47 questions. The cause is assigned by reading the question, reference
answer, retrieved ranking, cited clauses, answer and judge explanation (manual, by the
assistant, revised after the blind human grading; not a script output).

Causes:
- **retrieval**: a gold clause is not in the top 8, so the answer could not use it.
- **generation**: the gold clauses were retrieved and cited, but the answer leaves out
  a point the question asks for, or states something its cited clauses do not support.
- **refusal**: a near_scope question was answered instead of refused (no false refusals
  of answerable questions in this run).
- **question/gold**: the answer covers what the question asks; the reference answer
  adds points the question does not ask for, and the judge counts them as missing.
- **disputed**: the human and the judge disagree on whether the answer is wrong.

| id | type | judge | human | cause | note |
|---|---|---|---|---|---|
| mul-02 | multi_chunk | incorrect, unfaithful, refs no | incorrect | retrieval | Điều 124 (the four forms) absent from top 8; answer claims "one form: sa thải" from Điều 125 instead of refusing |
| par-25 | paraphrase | partial, unfaithful | - | retrieval | d175-k1 absent from top 8; answer cites d170-k1 and argues from it |
| dir-09 | direct | partial | partial | generation | gives 04 h/day; omits the weekly cap and the bans on overtime and night work of the same clause |
| dir-12 | direct | partial | partial | generation | gives 15/90 days; omits the 50% wage advance |
| dir-20 | direct | partial | partial | generation | omits the extension up to 30 days in khoản 1 Điều 48 |
| par-10 | paraphrase | partial | partial | generation | omits the duty to notify the employer |
| par-11 | paraphrase | partial | partial | generation | omits the compensation owed from 15 days of delay |
| mul-04 | multi_chunk | partial | - | generation | omits "tiền lương những ngày không báo trước" from khoản 1 Điều 41 |
| mul-16 | multi_chunk | partial | - | generation | omits "không bị cắt giảm tiền lương" and the fallback job at equal pay (Điều 140) |
| mul-13 | multi_chunk | correct, unfaithful | correct, faithful | generation | adds "06 tháng hoặc 12 tháng" from d123-k1, which it did not cite (unfaithful under the strict definition) |
| nsc-05 | near_scope | (answered) | - | refusal | **hallucination**: says husbands get 03 days paid leave citing khoản 1 Điều 115, which does not mention childbirth; the citation check passes because the clause exists |
| nsc-13 | near_scope | (answered) | - | refusal | gives the general notice periods of khoản 1 Điều 35 "bao gồm thuyền viên", then says special trades follow Government rules |
| nsc-12 | near_scope | (answered) | - | refusal | answer itself says the Code gives no amount; correct content, but not returned as a refusal |
| dir-29 | direct | partial | correct | question/gold | asked the effective date: given; reference adds that Code 10/2012/QH13 ends |
| dir-01 | direct | partial | - | question/gold (not human-graded) | asked months: 07 given; reference adds "trước khi sinh không quá 02 tháng" |
| par-24 | paraphrase | partial | - | question/gold (not human-graded) | asked whether the main employer pays: yes; reference adds its right to recover from the sub-contractor |
| mul-05 | multi_chunk | partial | - | question/gold (not human-graded) | asked rate and wage base: both given; reference adds the 12-month eligibility condition |
| par-12 | paraphrase | partial, unfaithful | correct, faithful | disputed | omits the condition "giá trị không quá 10 tháng lương tối thiểu vùng"; the human grades the answer correct, the judge partial |

Counts: retrieval 2, generation 8, refusal 3, question/gold 4, disputed 1.

The "human" column is the blind human grade (`human/grades.json`, correctness and
faithfulness) for the 20 sampled answers; "-" = not in the sample. The first version of
this table (commit cc4dd02) was written before the human grades and put dir-09, dir-12,
par-10 and par-11 under question/gold and par-12 under generation; the human graded the
first four partial (the omitted points matter) and par-12 correct, so they moved. dir-01,
par-24 and mul-05 resemble dir-09 and were not human-graded: by the human's standard they
may belong under generation.

Observations (no change made; stage 2 forbids changing retrieval or the answer prompt):
- Retrieval misses are paraphrase/multi-chunk questions whose wording differs from the
  clause (Điều 124 "hình thức xử lý kỷ luật", Điều 175 "phân biệt đối xử"). In both,
  the model answered from neighbouring clauses instead of refusing.
- nsc-05 shows the citation check verifies that a cited clause exists, not that it
  supports the sentence citing it.
- On correctness the judge agrees with the human on 18 of 20 sampled answers
  (`human/agreement.md`); both disagreements are the judge grading partial where the
  human grades correct.
- The judge marks par-12 unfaithful for an omission. Omissions belong to correctness;
  faithfulness is about claims the cited clauses do not support.
