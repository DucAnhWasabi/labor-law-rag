/**
 * Three of the suggested questions with the real model (LIVE=1, API on :8000). Measures
 * from the click to the result heading being on screen, and saves pictures and timings in
 * docs/screenshots. An answer served from the API cache fails the test: it measures nothing.
 */
import { writeFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const OUT = "../docs/screenshots";
const QUESTIONS = [
  ["1", "Công ty có được trừ lương khi nhân viên làm hỏng thiết bị không?"],
  ["2", "Công ty trả lương chậm thì phải trả thêm gì cho người lao động?"],
  ["3", "Hợp đồng lao động bằng lời nói có giá trị không?"],
];
const PAUSE_MS = 25_000; // Groq free tier: 8K tokens a minute

test("suggested questions with the real model", async ({ page }) => {
  test.setTimeout(300_000);
  const rows = [];
  for (const [i, question] of QUESTIONS) {
    if (rows.length) await page.waitForTimeout(PAUSE_MS);
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/");
    const response = page.waitForResponse("**/api/ask");
    const started = performance.now();
    await page.getByRole("button", { name: question }).click();
    await page.locator("[data-outcome]").waitFor({ timeout: 60_000 });
    const seconds = (performance.now() - started) / 1000;
    const reply = await response;
    const body = await reply.json();
    expect(reply.status(), JSON.stringify(body.error)).toBe(200);
    expect(body.from_cache).toBe(false);
    await page.screenshot({ path: `${OUT}/live-desktop-${i}.png`, fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    await page.screenshot({ path: `${OUT}/live-mobile-${i}.png`, fullPage: true });
    rows.push({
      question,
      seconds_click_to_result: Number(seconds.toFixed(2)),
      server_ms: body.latency_ms,
      refused: body.refused,
      citations: body.citations.map((c: { citation: string }) => c.citation),
      answer: body.answer,
    });
    console.log(rows.at(-1));
  }
  const result = { run_at: new Date().toISOString(), script: "frontend/e2e/live.spec.ts", rows };
  writeFileSync(`${OUT}/live-timings.json`, `${JSON.stringify(result, null, 1)}\n`);
});
