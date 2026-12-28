# 0021: UI redesign

- Status: accepted
- Date: 2026-12-28

## Context

The user supplied a design of four screens: first page, answer, refusal, phone. Its files were
removed once the UI was built; the result is in `docs/screenshots/`.
Backend, prompt and retrieval do not change.

## Decision

- **Tokens.** Every colour, type size, space and radius is a CSS variable in
  `frontend/src/tokens.css`. `e2e/units.spec.ts` fails on a literal colour elsewhere.
  The design has no error colour; a brick red was added.
- **Links to clauses** (`src/cite.ts`). The answer is split into plain and linked parts; it
  stays text, never HTML. A part is linked only if that exact clause is in `citations`. A bare
  "Điều 46" is linked only when the Điều has no clauses. An Điều of another law, and a number
  that could belong to two Điều, stay plain.
- **Date field.** A text field, always dd/mm/yyyy, because browsers show their date field in
  the order of their own language. The calendar is the browser's (`showPicker()`); without it,
  typing still works.
- **Khoản 4 Điều 97 on the first page** is written by `scripts/make_ui_samples.py` from the
  parsed Code and shown whole, where the design cuts it: a cut could hide a condition. A test
  compares it with `GET /articles/97`.
- **Spaces** (`src/displayText.ts`). The model writes U+202F and U+00A0. On screen they become
  ordinary spaces, and no-break spaces inside "Khoản X Điều Y". Stored answers, feedback and
  the evaluation keep the original characters.
- **One column.** The example clause follows the suggested questions, in the document too, so
  that reading order and Tab order match what is seen.
- **Answer column.** Sticky as before. It now includes the feedback form, so a column taller
  than the screen scrolls to its end first and then stays.

## Consequences

- The look of the calendar and its language depend on the browser.
- The general notes (not legal advice, no personal data, third-party AI service) are in the
  footer, as designed. The two about privacy also stand under the question field.
- Links inside a sentence are 44 px high through padding; a lone number in a list such as
  "khoản 1, 3 và 5 Điều 139" is narrower than 44 px.
