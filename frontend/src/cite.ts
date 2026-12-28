/** Finds "Khoản 4 Điều 97" in an answer and says which cited clause it names. */
import type { Citation } from "./api";

export interface Segment {
  text: string;
  cited?: Pick<Citation, "chunk_id" | "citation">;
}

const NUM = String.raw`\d+[a-zđ]?(?![\p{L}\d])`;
const LIST = String.raw`khoản\s+${NUM}(?:(?:\s*,\s*(?:và\s+)?|\s+(?:và|hoặc)\s+)(?:khoản\s+)?${NUM})*`;
const BEFORE = String.raw`(?<list>${LIST})\s*,?\s*(?:của\s+)?Điều\s+(?<article>\d+)`; // khoản 1 và 2 Điều 9
const AFTER = String.raw`Điều\s+(?<article2>\d+)(?:\s*,\s*|\s+)(?!${LIST}\s*,?\s*(?:của\s+)?Điều\s)(?<list2>${LIST})`; // Điều 9, khoản 1 và 2
const ALONE = String.raw`Điều\s+(?<article3>\d+)`;
// "khoản 1 Điều 29 của Luật Dân số" is not our Điều 29.
const OTHER_LAW = String.raw`(?!\d|\s*,?\s+(?:của\s+)?(?:Luật|Nghị\s+định|Nghị\s+quyết|Thông\s+tư|Hiến\s+pháp|Bộ\s+luật\s+(?!Lao\s+động|này)))`;
const REFERENCE = new RegExp(
  String.raw`(?<![\p{L}\d])(?:${BEFORE}|${AFTER}|${ALONE})${OTHER_LAW}`,
  "giu",
);
const ITEM = new RegExp(String.raw`(?:khoản\s+)?(?<n>${NUM})`, "giu");

/**
 * Splits a text into plain and linked parts; joined together they are the text again.
 * A part is linked only if that very clause is in `citations`. A bare "Điều 46" is linked
 * only when the Điều has no clauses: otherwise it does not say which clause is meant.
 */
export function linkCitations(raw: string, citations: Citation[]): Segment[] {
  const text = raw.normalize("NFC");
  const find = (article: string, clause: string | null) =>
    citations.find(
      (c) =>
        c.article === Number(article) &&
        (c.clause?.toLowerCase() ?? null) === (clause?.toLowerCase() ?? null),
    );
  const out: Segment[] = [];
  let end = 0;
  const link = (from: number, to: number, cited: Citation | undefined) => {
    if (!cited) return; // stays in the plain text that follows
    if (from > end) out.push({ text: text.slice(end, from) });
    out.push({ text: text.slice(from, to), cited });
    end = to;
  };

  for (const m of text.matchAll(REFERENCE)) {
    const g = m.groups!;
    const stop = m.index + m[0].length;
    if (g.article3) {
      link(m.index, stop, find(g.article3, null));
      continue;
    }
    const article = g.article ?? g.article2;
    const list = g.list ?? g.list2;
    const start = g.list ? m.index : stop - list.length;
    let items = [...list.matchAll(ITEM)];
    // "Điều 18, khoản 1 và khoản 2 Điều 145": only the last clause surely belongs to 145.
    if (g.list && /Điều\s+\d+\s*,?\s*$/iu.test(text.slice(0, m.index))) items = items.slice(-1);
    items.forEach((item, i) => {
      const from = start + item.index;
      const to = from + item[0].length;
      const last = i === items.length - 1;
      link(
        g.list2 && i === 0 ? m.index : from, // "Điều 129, khoản 1" is one link
        g.list && last ? stop : to, // and so is "khoản 1 Điều 129"
        find(article, item.groups!.n),
      );
    });
  }
  if (end < text.length) out.push({ text: text.slice(end) });
  return out;
}
