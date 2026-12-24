# 0005. Parsing the consolidated Labor Code (18/VBHN-VPQH)

- Status: accepted
- Date: 2026-12-24

## Context
The source is a consolidated text (.docx). Survey findings:
- Clause/point numbers are plain text; no paragraph uses Word numbering (`w:numPr`).
- Amendments are recorded in 6 footnotes (`footnotes.xml`; no endnotes). Each
  footnote mark appears twice: a hand-typed superscript digit plus the real
  `<w:footnoteReference/>`.
- The only table is the signature block after Điều 220.
- Điều 219 quotes whole articles of other laws (“Điều 54. …”, clauses 1a–1c).

## Decision
- Parse `document.xml` with lxml into Chương > Mục > Điều > Khoản > Điểm. Drop both
  footnote marks from the text and keep the footnote id on the element.
- Text between “ and ” never opens a new article/clause/point.
- Clause `text_effective_from` = date in its amendment footnote ("Khoản này" or
  "Điểm này"), else `default_effective_from`. Point-level amendments are recorded in
  `amended_points`; the provision is in `amended_by`. Footnotes on the preamble and
  on chapter headings carry no date.
- Điều 219 is stored with `searchable=false`.
- The parser fails on: chapter count != 17, articles not exactly 1..220, clause gaps
  (an inserted clause `Na` must follow `N`), an unclosed quote at the end of an article,
  a table before the end of Điều 220, a footnote attached to the wrong kind of element,
  or an amendment footnote it cannot read.
- Integrity check: the parsed tree, serialized back, must equal the source paragraphs,
  ignoring whitespace. The only difference allowed is removing the recorded
  footnote marks.
- The consolidated text only contains the current wording. A clause whose
  `text_effective_from` is later than the query date is not answered from; the
  `/ask` API refuses with `version_unavailable` (see Bước C).

## Consequences
Structure and dates are verified against the source on every load. A new edition
of the consolidated text that changes these conventions will fail loudly.
