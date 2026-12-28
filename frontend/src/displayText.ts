/**
 * Spaces of an answer, for the screen only. The model writes U+202F (narrow no-break space)
 * and U+00A0 in places like "Khoản 1 Điều 102" and "30 %". They become ordinary spaces,
 * except inside a reference to a clause, which must not break at the end of a line.
 * The answer itself is not changed: feedback sends what the model wrote.
 */
export function displayText(raw: string): string {
  return raw
    .normalize("NFC")
    .replace(/[\u200b-\u200d\u2060\ufeff]/g, "") // no width at all
    .replace(/[^\S\n]/g, " ") // every other kind of space; line breaks stay
    .replace(/(?<!\p{L})(khoản|điều) +(?=\d)/giu, "$1\u00a0")
    .replace(/(\d[a-zđ]?) +(?=điều\u00a0\d)/giu, "$1\u00a0") // khoản 1 Điều 102
    .replace(/(điều\u00a0\d+,?) +(?=khoản\u00a0\d)/giu, "$1\u00a0"); // Điều 129, khoản 1
}
