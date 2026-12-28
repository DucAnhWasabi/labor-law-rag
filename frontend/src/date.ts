/** The date field: always dd/mm/yyyy on screen, YYYY-MM-DD for the API. */

export const vnDate = (iso: string): string => iso.slice(0, 10).split("-").reverse().join("/");

export type ParsedDate = { iso: string; problem?: undefined } | { iso?: undefined; problem: string };

const FORMAT = "Hãy nhập ngày theo dạng ngày/tháng/năm, ví dụ 28/12/2026.";

/** Accepts 28/12/2026, 1/3/2027, 28.12.2026, 28-12-2026, 28122026 and a pasted 2026-12-28. */
export function parseVnDate(text: string): ParsedDate {
  const t = text.trim();
  if (!t) return { problem: "Vui lòng nhập ngày áp dụng." };
  const isoLike = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(t);
  const m = isoLike
    ? [t, isoLike[3], isoLike[2], isoLike[1]]
    : (/^(\d{1,2})\s*[/.\- ]\s*(\d{1,2})\s*[/.\- ]\s*(\d{4})$/.exec(t) ??
      /^(\d{2})(\d{2})(\d{4})$/.exec(t));
  if (!m) return { problem: FORMAT };
  const [d, mo, y] = [Number(m[1]), Number(m[2]), Number(m[3])];
  if (mo < 1 || mo > 12) return { problem: `Không có tháng ${mo}. ${FORMAT}` };
  if (y < 1900 || y > 2100) return { problem: "Năm phải nằm trong khoảng 1900 đến 2100." };
  if (d < 1 || d > new Date(Date.UTC(y, mo, 0)).getUTCDate()) {
    return { problem: `Tháng ${mo}/${y} không có ngày ${d}.` };
  }
  const two = (n: number) => String(n).padStart(2, "0");
  return { iso: `${y}-${two(mo)}-${two(d)}` };
}

/** Adds the slashes while typing at the end of the field, never while deleting. */
export function withSlashes(next: string, previous: string): string {
  if (next.length <= previous.length) return next;
  const t = next.replace(/\/{2,}/g, "/");
  return /^\d{2}$|^\d{1,2}\/\d{2}$/.test(t) ? `${t}/` : t;
}
