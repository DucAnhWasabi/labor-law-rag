# Failures of run 20261225-dev-baseline (dev split, 47 verified questions)

Source: `results.jsonl` of this run (answers: openai/gpt-oss-120b; judge:
qwen/qwen3.8-27b), `eval/datasets/qa_v1.jsonl` at commit 80f5662. A question is listed
when the judge did not grade it `correct`, or graded it `faithful = false` or
`references_match = no`, or when a refusal type was answered / an answerable type was
refused. 18 of 47 questions. The cause is assigned by reading the question, reference
answer, retrieved ranking, cited clauses, answer and judge explanation (manual, by the
assistant; not a script output). "In human sample" marks the 20 answers drawn for blind
human grading (`human/sample.json`).

Causes:
- **retrieval**: a gold clause is not in the top 8, so the answer could not use it.
- **generation**: the gold clauses were retrieved and cited, but the answer leaves out
  a point the question asks for, or states something its cited clauses do not support.
- **refusal**: a near_scope question was answered instead of refused (no false refusals
  of answerable questions in this run).
- **question/gold**: the answer covers what the question asks; the reference answer
  adds points the question does not ask for, and the judge counts them as missing.

| id | type | judge | cause | in human sample | note |
|---|---|---|---|---|---|
| mul-02 | multi_chunk | incorrect, unfaithful, refs no | retrieval | yes | Điều 124 (the four forms) absent from top 8; answer claims "one form: sa thải" from Điều 125 instead of refusing |
| par-25 | paraphrase | partial, unfaithful | retrieval | no | d175-k1 absent from top 8; answer cites d170-k1 and argues from it |
| par-12 | paraphrase | partial, unfaithful | generation | yes | drops the condition "giá trị không quá 10 tháng lương tối thiểu vùng" that bounds the 03-month cap |
| mul-04 | multi_chunk | partial | generation | no | omits "tiền lương những ngày không báo trước" from khoản 1 Điều 41 |
| mul-16 | multi_chunk | partial | generation | no | omits "không bị cắt giảm tiền lương" and the fallback job at equal pay (Điều 140) |
| dir-20 | direct | partial | generation | yes | omits the extension up to 30 days in khoản 1 Điều 48 |
| mul-13 | multi_chunk | correct, unfaithful | generation | yes | adds "06 tháng hoặc 12 tháng" from d123-k1, which it did not cite |
| nsc-05 | near_scope | (answered) | refusal | no | **hallucination**: says husbands get 03 days paid leave citing khoản 1 Điều 115, which does not mention childbirth; the citation check passes because the clause exists |
| nsc-13 | near_scope | (answered) | refusal | no | gives the general notice periods of khoản 1 Điều 35 "bao gồm thuyền viên", then says special trades follow Government rules |
| nsc-12 | near_scope | (answered) | refusal | no | answer itself says the Code gives no amount; correct content, but not returned as a refusal |
| dir-01 | direct | partial | question/gold | no | asked months: 07 given; reference adds "trước khi sinh không quá 02 tháng" |
| dir-09 | direct | partial | question/gold | yes | asked hours per day: 04 given; reference adds weekly cap, no overtime, no night work |
| dir-12 | direct | partial | question/gold | yes | asked maximum duration: 15/90 days given; reference adds the 50% wage advance |
| dir-29 | direct | partial | question/gold | yes | asked the effective date: given; reference adds that Code 10/2012/QH13 ends |
| par-10 | paraphrase | partial | question/gold | yes | asked days and pay: both given; reference adds the duty to notify |
| par-11 | paraphrase | partial | question/gold | yes | asked maximum delay: 30 days given; reference adds compensation from 15 days |
| par-24 | paraphrase | partial | question/gold | no | asked whether the main employer pays: yes; reference adds its right to recover from the sub-contractor |
| mul-05 | multi_chunk | partial | question/gold | no | asked rate and wage base: both given; reference adds the 12-month eligibility condition |

Counts: retrieval 2, generation 5, refusal 3, question/gold 8.

Observations (no change made; stage 2 forbids changing retrieval or the answer prompt):
- Retrieval misses are paraphrase/multi-chunk questions whose wording differs from the
  clause (Điều 124 "hình thức xử lý kỷ luật", Điều 175 "phân biệt đối xử"). In both,
  the model answered from neighbouring clauses instead of refusing.
- nsc-05 shows the citation check verifies that a cited clause exists, not that it
  supports the sentence citing it.
- The 8 question/gold cases are a property of the reference answers (written as the
  full clause content) combined with a judge that treats every point of the reference
  as a main point. Either the reference answers should be trimmed to what each
  question asks, or the judge criteria should say "points the question asks for".
  This is for the user to decide; the human grades will show which way the judge errs.
