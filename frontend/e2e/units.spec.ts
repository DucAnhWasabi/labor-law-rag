/** Functions and files that need no page. */
import { readdirSync, readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import type { Citation } from "../src/api";
import { linkCitations } from "../src/cite";
import { displayText } from "../src/displayText";
import { parseVnDate, withSlashes } from "../src/date";

const cited = (...ids: string[]) =>
  ids.map((id) => {
    const [article, clause] = id.split("-");
    return {
      chunk_id: `d${article}${clause ? `-k${clause}` : ""}`,
      citation: clause ? `Khoản ${clause} Điều ${article}` : `Điều ${article}`,
      article: Number(article),
      clause: clause ?? null,
    } as Citation;
  });

/** The links of a text as "words -> clause"; also checks that no character is lost. */
function links(text: string, ...ids: string[]): string[] {
  const parts = linkCitations(text, cited(...ids));
  expect(parts.map((p) => p.text).join("")).toBe(text.normalize("NFC"));
  return parts.filter((p) => p.cited).map((p) => `${p.text} -> ${p.cited!.chunk_id}`);
}

test("links: the ways an answer names a clause", () => {
  expect(links("Theo Khoản 4 Điều 97, nếu trả lương chậm", "97-4")).toEqual(["Khoản 4 Điều 97 -> d97-k4"]);
  expect(links("Điều 129, Khoản 1 quy định", "129-1")).toEqual(["Điều 129, Khoản 1 -> d129-k1"]);
  expect(links("Điều 127 khoản 2 cho biết", "127-2")).toEqual(["Điều 127 khoản 2 -> d127-k2"]);
  expect(links("(Khoản 2 của Điều 14).", "14-2")).toEqual(["Khoản 2 của Điều 14 -> d14-k2"]);
  expect(links("Khoản 2 Điều 17 của Bộ luật Lao động", "17-2")).toEqual(["Khoản 2 Điều 17 -> d17-k2"]);
  expect(links("Khoản 4 Điều 97".normalize("NFD"), "97-4")).toHaveLength(1);
});

test("links: lists, each number to its own clause", () => {
  expect(links("tại khoản 1, 3 và 5 Điều 139, lao động", "139-1", "139-5")).toEqual([
    "khoản 1 -> d139-k1",
    "5 Điều 139 -> d139-k5",
  ]);
  expect(links("(Điều 125, khoản 1 và 2)", "125-1", "125-2")).toEqual([
    "Điều 125, khoản 1 -> d125-k1",
    "2 -> d125-k2",
  ]);
  expect(
    links("tại khoản 2 Điều 18, điểm a khoản 1 Điều 145 và khoản 1 Điều 162", "18-2", "145-1", "162-1"),
  ).toEqual(["khoản 2 Điều 18 -> d18-k2", "khoản 1 Điều 145 -> d145-k1", "khoản 1 Điều 162 -> d162-k1"]);
});

test("links: nothing that is not cited, not clear or not in this Code", () => {
  expect(links("Khoản 2 Điều 97 và Khoản 14 Điều 97", "97-4", "97-1")).toEqual([]);
  expect(links("Khoản 4 Điều 971", "97-4")).toEqual([]);
  expect(links("theo quy định tại Điều 46.", "46-1")).toEqual([]);
  expect(links("theo quy định tại Điều 46.", "46")).toEqual(["Điều 46 -> d46"]);
  expect(links("khoản 1 Điều này", "97-1")).toEqual([]);
  expect(links("khoản 1 Điều 29 của Luật Dân số", "29-1")).toEqual([]);
  expect(links("khoản 1 Điều 29 Bộ luật Dân sự", "29-1")).toEqual([]);
  // The first number may belong to either Điều.
  expect(links("Điều 18, khoản 1 và khoản 2 Điều 145", "18-1", "145-1", "145-2")).toEqual([
    "khoản 2 Điều 145 -> d145-k2",
  ]);
});

test("dates: what is accepted, what is refused and why", () => {
  for (const t of ["28/12/2026", "28.12.2026", "28-12-2026", "28122026", " 28 / 12 / 2026 ", "2026-12-28"]) {
    expect(parseVnDate(t).iso, t).toBe("2026-12-28");
  }
  expect(parseVnDate("1/3/2027").iso).toBe("2027-03-01"); // day first
  expect(parseVnDate("29/02/2028").iso).toBe("2028-02-29");
  expect(parseVnDate("29/02/2027").problem).toBe("Tháng 2/2027 không có ngày 29.");
  expect(parseVnDate("12/28/2026").problem).toContain("Không có tháng 28");
  expect(parseVnDate("00/01/2026").problem).toContain("không có ngày 0");
  expect(parseVnDate("01/01/0026").problem).toContain("1900");
  expect(parseVnDate("").problem).toBe("Vui lòng nhập ngày áp dụng.");
  for (const t of ["28/12", "28/12/26", "mai", "28/12/20261"]) {
    expect(parseVnDate(t).problem, t).toContain("ngày/tháng/năm");
  }
});

test("dates: slashes come by themselves, and go away when deleting", () => {
  let t = "";
  for (const c of "28122026") t = withSlashes(t + c, t);
  expect(t).toBe("28/12/2026");
  t = "";
  for (const c of "28/12/2026") t = withSlashes(t + c, t);
  expect(t).toBe("28/12/2026");
  expect(withSlashes("28", "28/")).toBe("28");
});

// The start of an answer of the live run of 2026-12-28, character for character.
const FROM_MODEL =
  "C\u00f3. Theo Kho\u1ea3n\u202f1\u202f\u0110i\u1ec1u\u202f102, ng\u01b0\u1eddi s\u1eed d\u1ee5ng lao \u0111\u1ed9ng";

test("spaces: what the model sent becomes ordinary, and no-break inside a reference", () => {
  expect(displayText(FROM_MODEL)).toBe("Có. Theo Khoản\u00a01\u00a0Điều\u00a0102, người sử dụng lao động");
  expect(links(displayText(FROM_MODEL), "102-1")).toEqual(["Khoản\u00a01\u00a0Điều\u00a0102 -> d102-k1"]);
  expect(displayText("quá 30\u202f% tiền\u00a0lương\u2009thực\u3000trả\u200b.\n03\u2007tháng")).toBe(
    "quá 30 % tiền lương thực trả.\n03 tháng",
  );
  expect(displayText("Điều 129, Khoản 1 và khoản 1, 3 và 5 Điều 139")).toBe(
    "Điều\u00a0129,\u00a0Khoản\u00a01 và khoản\u00a01, 3 và 5\u00a0Điều\u00a0139",
  );
  expect(displayText("các điều kiện và 02 bản")).toBe("các điều kiện và 02 bản");
});

test("spaces: every answer of the frozen dev run", () => {
  const dir = "../eval/runs/20261225-g0-dev-v3";
  const answers: string[] = [];
  const collect = (v: unknown, key = "") => {
    if (typeof v === "string" && key === "answer") answers.push(v);
    else if (v && typeof v === "object") Object.entries(v).forEach(([k, x]) => collect(x, k));
  };
  for (const f of readdirSync(dir).filter((f) => f.endsWith(".jsonl"))) {
    for (const line of readFileSync(`${dir}/${f}`, "utf8").split("\n").filter(Boolean)) {
      collect(JSON.parse(line));
    }
  }
  const special = /[^\S \n]/g;
  expect(answers.join("").match(special)?.length).toBeGreaterThan(50); // the run has them
  for (const a of answers) {
    const shown = displayText(a);
    for (const m of shown.matchAll(special)) {
      expect(m[0]).toBe("\u00a0");
      expect(shown.slice(Math.max(0, m.index - 8), m.index + 8)).toMatch(/khoản|điều/i);
    }
    // Nothing but spaces differs.
    const bare = (s: string) => s.normalize("NFC").replace(/[\s\u200b-\u200d\u2060\ufeff]/g, "");
    expect(bare(shown)).toBe(bare(a));
  }
});

// --- colours ---

const tokens = readFileSync("src/tokens.css", "utf8");
const color = (name: string) => new RegExp(`--${name}: (#[0-9a-f]{6});`).exec(tokens)![1];
const rgb = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));

function contrast(a: string, b: string): number {
  const light = (hex: string) => {
    const [r, g, b] = rgb(hex).map((v) => {
      const c = v / 255;
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const [x, y] = [light(a), light(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
}

test("colours: the main ones are those of the design", () => {
  expect(
    ["espresso", "caramel", "roast", "latte", "cream", "ink"].map(color),
  ).toEqual(["#4a2c1d", "#e3a857", "#7a431d", "#f0e5d7", "#fcf8f2", "#261a13"]);
});

test("colours: literals only in tokens.css, and none of them blue", () => {
  const files = readdirSync("src", { recursive: true, encoding: "utf8" }).filter((f) =>
    /\.(css|tsx?)$/.test(f),
  );
  expect(files.length).toBeGreaterThan(10);
  for (const f of files) {
    if (f === "tokens.css") continue;
    expect(readFileSync(`src/${f}`, "utf8"), f).not.toMatch(/#[0-9a-f]{3,8}\b(?=[;\s,)"'])|\brgba?\(|\bhsla?\(/i);
  }
  const used = [tokens, readFileSync("public/favicon.svg", "utf8"), readFileSync("index.html", "utf8")]
    .join()
    .match(/#[0-9a-f]{6}\b/gi)!;
  expect(used.length).toBeGreaterThan(20);
  for (const hex of used) {
    const [r, , b] = rgb(hex);
    expect(b, `${hex} is warm or neutral`).toBeLessThanOrEqual(r);
  }
});

test("colours: borders, icons and focus rings reach 3:1 (axe checks text only)", () => {
  for (const [a, b] of [
    ["control", "surface"],
    ["control", "cream"],
    ["roast", "surface"],
    ["roast", "cream"],
    ["roast", "latte"],
    ["caramel", "espresso"],
    ["note-ink", "note-bg"],
    ["error-ink", "error-bg"],
    ["error-ink", "surface"],
  ]) {
    expect(contrast(color(a), color(b)), `${a} on ${b}`).toBeGreaterThanOrEqual(3);
  }
  expect(contrast(color("ink"), color("caramel-deep"))).toBeGreaterThanOrEqual(4.5); // hover
  expect(contrast(color("ink"), color("line-strong"))).toBeGreaterThanOrEqual(4.5);
  expect(contrast(color("espresso"), color("line-strong"))).toBeGreaterThanOrEqual(4.5);
});
