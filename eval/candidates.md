# Question-source candidates (stage 2)

Articles to write evaluation questions from. These are not questions yet, and no
metric comes from this file.

## Unnumbered paragraph after the last clause

In these articles, the key rule sits in an unnumbered paragraph that follows the last
Khoản. The parser keeps that paragraph inside the last Khoản (C0 review, approved
2026-12-24), so the expected citation is that Khoản. Questions should target the
paragraph itself, to check that retrieval finds it and that the answer cites the right
Khoản.

| Điều | Expected citation | What the unnumbered paragraph is about |
|---|---|---|
| 22 | Khoản 2 Điều 22 | An annex that details the contract and leads to a different reading: the contract prevails. An annex that amends the contract must state the amended terms and their effective date. |
| 45 | Khoản 2 Điều 45 | An employer that is not an individual and is announced by the business registry as having no legal representative: when the labour contract ends. |
| 93 | Khoản 3 Điều 93 | Pay scales, payrolls and labour norms must be published at the workplace before use. The meaning covers the whole Điều; the citation is still Khoản 3. |
| 100 | Khoản 2 Điều 100 | "Trong trường hợp này": the main employer's right to claim compensation from the subcontractor/intermediary or ask for dispute resolution. |
| 125 | Khoản 4 Điều 125 | What counts as a legitimate reason ("lý do chính đáng") for absence: natural disaster, fire, own or relatives' illness with a medical certificate, other cases in the internal labour rules. |
| 197 | Khoản 4 Điều 197 | When the employee representative may go through the strike procedure after the time limits of Khoản 2 and Khoản 3 pass. Refers to Khoản 2 and 3; the citation is Khoản 4. |

Điều 72 and 181 have the same structure. They are not listed because the paragraph
only continues the clause.

## Observations from the retrieval baseline (stage 3)

Source: `python -m app.rag.smoke --retrieval-only`, bge-m3 at revision
`5617a9f61b028005a4858fdac845db406aefb181`, top-8, run of 2026-12-24 (approved as the
retrieval baseline). Single run on the 6 smoke questions; not a metric.

- **Smoke question 3** ("Tôi muốn nghỉ việc thì phải báo trước bao nhiêu ngày?"):
  wrong subject ranked first. d36-k2 (notice by the employer, Điều 36) is rank 1
  (0.6998), above d35-k1 (notice by the employee, Điều 35), rank 2 (0.6917).
- **Smoke question 3**: the three clauses of Điều 205 (k1 0.6557, k2 0.6485,
  k3 0.6413) take three of the eight slots. They are short list items, so their
  `embed_text` is dominated by the shared heading and câu dẫn; that may be why they
  rank together.
- **Smoke questions 4 vs 5**: question 5 ("Lương tối thiểu vùng 1 hiện nay là bao
  nhiêu?"), whose figure is not in the Code, has a higher top-1 score (0.5972, d91-k1)
  than question 4 ("Công ty giữ bằng đại học bản gốc..."), which the Code answers
  (0.5360, d17-k1). A similarity threshold alone cannot decide refusals.
