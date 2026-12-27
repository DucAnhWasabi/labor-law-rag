/** The production build against the real API code. Only the providers are scripted. */
import { expect, type Page, test } from "@playwright/test";

const ANSWERED = "Công ty có được trừ lương khi nhân viên làm hỏng thiết bị không?";
const MATERNITY = "Sinh con thứ hai thì được nghỉ thai sản mấy tháng?";

async function ask(page: Page, question: string, asOf?: string) {
  await page.goto("/");
  if (asOf) await page.getByLabel("Luật áp dụng tại ngày").fill(asOf);
  await page.getByLabel("Câu hỏi của bạn").fill(question);
  await page.getByRole("button", { name: "Hỏi", exact: true }).click();
}

const answerTitle = (page: Page) => page.getByRole("heading", { name: "Trả lời do AI soạn" });

test("ask, read the answer, open the whole Điều", async ({ page }) => {
  await ask(page, ANSWERED);
  await expect(answerTitle(page)).toBeFocused();
  await expect(answerTitle(page)).toBeInViewport();
  await expect(
    page.getByText(
      "Câu trả lời có thể thiếu điều kiện hoặc ngoại lệ. Hãy đối chiếu với nguyên văn khoản luật.",
    ),
  ).toBeVisible();
  // The cited clauses are open from the start, under the heading of their Điều.
  await expect(page.getByRole("heading", { name: "Điều 102. Khấu trừ tiền lương" })).toBeVisible();
  await expect(page.getByText("1. Người sử dụng lao động chỉ được khấu trừ")).toBeVisible();

  // By keyboard: open, read, close, and focus is back where it was.
  const open = page.getByRole("button", { name: "Khoản 1 Điều 129: xem cả Điều" });
  await open.focus();
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Điều 129. Bồi thường thiệt hại" });
  await expect(dialog.getByText("2. Người lao động làm mất dụng cụ")).toBeVisible();
  await expect(dialog.getByRole("link", { name: /Công báo Chính phủ/ })).toHaveAttribute(
    "href",
    /^https:\/\/congbao\.chinhphu\.vn\//,
  );
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(open).toBeFocused();
});

test("refusal is its own screen, not an error", async ({ page }) => {
  await ask(page, "Mức đóng bảo hiểm xã hội bắt buộc là bao nhiêu phần trăm tiền lương?");
  await expect(
    page.getByRole("heading", {
      name: "Không tìm thấy quy định về nội dung này trong Bộ luật Lao động",
    }),
  ).toBeFocused();
  await expect(page.getByRole("heading", { name: "Các khoản gần nhất tìm được" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Khoản 1 Điều 168: xem cả Điều" })).toBeVisible();
  await expect(answerTitle(page)).toHaveCount(0);
  await expect(page.locator(".problem")).toHaveCount(0);
});

test("a date after 2027-03-01 shows the warning right above the answer", async ({ page }) => {
  await ask(page, "Công ty tạm ngừng việc vì mất điện thì trả lương thế nào?", "2027-03-02");
  const warning = page.locator(".warning");
  await expect(warning).toContainText("Ngày áp dụng 02/03/2027");
  await expect(warning).toContainText("Luật 52/2026/QH16");
  await expect(warning.locator("xpath=following-sibling::*[1]")).toHaveText("Trả lời do AI soạn");
});

test("an amended clause shows its own date and law, in both places", async ({ page }) => {
  await ask(page, MATERNITY);
  const changed = "Đã sửa đổi. Áp dụng từ 01/07/2026, theo khoản 1 Điều 29 của Luật Dân số số 113/2025/QH15.";
  await expect(page.locator(".sheet .effect").nth(0)).toHaveText(changed);
  await expect(page.locator(".sheet .effect").nth(1)).toHaveText("Áp dụng từ 01/01/2021");
  await page.getByRole("button", { name: "Khoản 1 Điều 139: xem cả Điều" }).click();
  const effects = page.getByRole("dialog").locator(".effect");
  await expect(effects).toHaveText([changed, ...Array(4).fill("Áp dụng từ 01/01/2021")]);
});

test("refusals that depend on the date have their own titles", async ({ page }) => {
  await ask(page, MATERNITY, "2026-03-01");
  await expect(
    page.getByRole("heading", { name: "Chưa có lời văn áp dụng cho ngày bạn chọn" }),
  ).toBeVisible();
  await ask(page, MATERNITY, "2020-12-31");
  await expect(
    page.getByRole("heading", { name: "Không có văn bản áp dụng cho ngày đã chọn" }),
  ).toBeVisible();
});

test("desktop: the answer stays put while the law scrolls, unless it is too tall", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 640 });
  await ask(page, ANSWERED);
  await expect(page.locator(".outcome-main")).toHaveClass(/fits/);
  await page.locator(".outcome-law").evaluate((law) => {
    const r = law.getBoundingClientRect();
    window.scrollTo({ top: window.scrollY + r.top + 150, behavior: "instant" });
  });
  await expect
    .poll(() => page.locator(".outcome-main").evaluate((e) => Math.round(e.getBoundingClientRect().top)))
    .toBe(16);
  await page.setViewportSize({ width: 1280, height: 320 });
  await expect(page.locator(".outcome-main")).not.toHaveClass(/fits/);
});

test("mobile: the general notes move to the end once there is an answer", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const top = (selector: string) =>
    page.locator(selector).evaluate((e) => e.getBoundingClientRect().top);
  expect(await top(".notes")).toBeLessThan(await top(".lookup"));
  await ask(page, ANSWERED);
  await expect(answerTitle(page)).toBeInViewport();
  expect(await top(".notes")).toBeGreaterThan(await top(".lookup"));
});

for (const [motion, behavior] of [
  ["reduce", "auto"],
  ["no-preference", "smooth"],
] as const) {
  test(`scrolling to the result with reduced motion: ${motion}`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: motion });
    await page.addInitScript(() => {
      const seen: unknown[] = ((window as unknown as { seen: unknown[] }).seen = []);
      const real = Element.prototype.scrollIntoView;
      Element.prototype.scrollIntoView = function (o) {
        seen.push((o as ScrollIntoViewOptions).behavior);
        real.call(this, o);
      };
    });
    await ask(page, ANSWERED);
    await expect(answerTitle(page)).toBeInViewport();
    expect(await page.evaluate(() => (window as unknown as { seen: unknown[] }).seen)).toEqual([
      behavior,
    ]);
  });
}

test("sample data is not in the production build", async ({ page }) => {
  await page.goto("/?mau=tra-loi");
  await expect(page.getByRole("heading", { name: "Câu hỏi gợi ý" })).toBeVisible();
  await expect(page.getByText("Dữ liệu mẫu")).toHaveCount(0);
  const { readdirSync, readFileSync } = await import("node:fs");
  const js = readdirSync("dist/assets").filter((f) => f.endsWith(".js"));
  expect(js).toHaveLength(1);
  const code = readFileSync(`dist/assets/${js[0]}`, "utf8");
  for (const marker of ["Dữ liệu mẫu chỉ có", "tu-choi", "Khấu trừ tiền lương"]) {
    expect(code).not.toContain(marker);
  }
});
