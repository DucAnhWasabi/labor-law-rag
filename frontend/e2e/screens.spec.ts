/**
 * Every screen with sample data at five widths: no accessibility violation (axe, WCAG 2.1
 * A/AA, which includes text contrast), no sideways scrolling, every target at least
 * 44 x 44 px. SHOTS=<dir> also saves pictures at two of the widths.
 */
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

const SIZES = [
  { width: 360, height: 740 },
  { width: 390, height: 844, shots: "mobile" },
  { width: 768, height: 1024 },
  { width: 1280, height: 800, shots: "desktop" },
  { width: 1440, height: 900 },
];

interface Screen {
  text: string; // visible when the screen is ready
  sample?: string; // ?mau=..., if not the name of the screen
  phoneOnly?: boolean;
  act?: (page: Page) => Promise<void>;
}

const openArticle = (n: number) => async (page: Page) => {
  await page.getByRole("button", { name: `Xem cả Điều ${n}` }).click();
  await expect(page.getByRole("dialog").getByText("Khoản đang xem").first()).toBeVisible();
  // The heading and "Đóng" stay on screen: only the text below them scrolls.
  expect(await page.getByRole("dialog").evaluate((d) => d.scrollTop)).toBe(0);
};

const SCREENS: Record<string, Screen> = {
  "trang-dau": { text: "Câu hỏi gợi ý" },
  "tra-loi": { text: "Nguyên văn các khoản được trích" },
  "canh-bao": { text: "Lưu ý hiệu lực." },
  "tu-choi": { text: "Không tìm thấy quy định về nội dung này trong Bộ luật Lao động" },
  "khong-co-van-ban": { text: "Không có văn bản áp dụng cho ngày đã chọn" },
  "thieu-loi-van-cu": { text: "Chưa có lời văn áp dụng cho ngày bạn chọn" },
  "da-sua-doi": { text: "Điều 139. Nghỉ thai sản" },
  "dang-tai": { text: "Đang tìm điều khoản và soạn câu trả lời" },
  "mat-mang": { text: "Mất kết nối" },
  "het-han-muc": { text: "Đã hết lượt trả lời" },
  "ca-dieu": { text: "Điều 129. Bồi thường thiệt hại", sample: "tra-loi", act: openArticle(129) },
  "ca-dieu-139": { text: "Điều 139. Nghỉ thai sản", sample: "da-sua-doi", act: openArticle(139) },
  "gop-y": {
    text: "Lý do",
    sample: "tra-loi",
    act: (page) => page.getByLabel("Không hữu ích").check(),
  },
  "ngay-sai": {
    text: "Tháng 2/2027 không có ngày 31.",
    sample: "trang-dau",
    act: async (page) => {
      await page.getByLabel("Luật áp dụng tại ngày").fill("31/02/2027");
      await page.getByLabel("Câu hỏi của bạn").focus();
    },
  },
  "hoi-cau-khac": {
    text: "Câu hỏi của bạn",
    sample: "tra-loi",
    phoneOnly: true,
    act: (page) => page.getByRole("button", { name: "Hỏi câu khác" }).click(),
  },
  "lam-noi-khoan": {
    text: "Nguyên văn các khoản được trích",
    sample: "tra-loi",
    act: async (page) => {
      await page.evaluate(() => {
        // Hold the short highlight, for the picture and for the contrast check.
        const animate = Element.prototype.animate;
        Element.prototype.animate = function (frames, options) {
          const a = animate.call(this, frames, options);
          a.pause();
          return a;
        };
      });
      await page.getByRole("link", { name: "Khoản 1 Điều 129" }).click();
    },
  },
};

/** Everything that can be pressed and is smaller than 44 px one way or the other. */
const smallTargets = () => {
  const scope = document.querySelector("dialog[open]") ?? document;
  const out: string[] = [];
  for (const e of scope.querySelectorAll<HTMLElement>("a, button, input, textarea, label:has(input)")) {
    if (e.getAttribute("aria-hidden") || (e.matches("input") && e.closest("label"))) continue;
    for (const r of e.getClientRects()) {
      // A link that wraps can have a short last line; its height still counts.
      const wraps = e.getClientRects().length > 1;
      if (r.height < 43.9 || (r.width < 43.9 && !wraps)) {
        out.push(`${e.tagName} "${e.textContent}" ${r.width.toFixed(1)} x ${r.height.toFixed(1)}`);
      }
    }
  }
  return out;
};

for (const { shots, ...viewport } of SIZES) {
  test.describe(`${viewport.width} px`, () => {
    test.use({ viewport });
    for (const [name, screen] of Object.entries(SCREENS)) {
      if (screen.phoneOnly && viewport.width >= 768) continue;
      test(name, async ({ page }) => {
        // The page under test stands still: no smooth scrolling, no moving bar.
        await page.emulateMedia({ reducedMotion: "reduce" });
        await page.goto(`/?mau=${screen.sample ?? name}`);
        await screen.act?.(page);
        await expect(page.getByText(screen.text, { exact: true }).last()).toBeVisible();
        await page.evaluate(() => document.fonts.ready);
        if (process.env.SHOTS && shots) {
          await page.screenshot({
            path: `${process.env.SHOTS}/${shots}-${name}.png`,
            fullPage: !name.startsWith("ca-dieu") && name !== "lam-noi-khoan",
          });
        }
        const wide = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        );
        expect(wide).toBe(0);
        expect(await page.evaluate(smallTargets)).toEqual([]);
        const { violations } = await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
          .analyze();
        expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target)}`)).toEqual([]);
      });
    }
  });
}

test("the two problem screens and the two notes differ by icon and title", async ({ page }) => {
  const seen: Record<string, (string | null)[]> = {};
  for (const [sample, box] of [
    ["mat-mang", ".problem"],
    ["het-han-muc", ".problem"],
    ["canh-bao", ".warning"],
    ["canh-bao", ".compare"],
    ["thieu-loi-van-cu", ".refusal"],
    ["khong-co-van-ban", ".refusal"],
  ]) {
    await page.goto(`/?mau=${sample}`);
    const el = page.locator(box);
    seen[`${sample} ${box}`] = [
      await el.locator("[data-icon]").getAttribute("data-icon"),
      await el.locator("h2, strong, p").first().textContent(),
    ];
  }
  expect(seen).toEqual({
    "mat-mang .problem": ["offline", "Mất kết nối"],
    "het-han-muc .problem": ["clock", "Đã hết lượt trả lời"],
    "canh-bao .warning": ["calendarAlert", expect.stringMatching(/^Lưu ý hiệu lực\. /)],
    "canh-bao .compare": ["warning", expect.stringMatching(/^Câu trả lời có thể thiếu/)],
    "thieu-loi-van-cu .refusal": ["document", "Chưa có lời văn áp dụng cho ngày bạn chọn"],
    "khong-co-van-ban .refusal": ["calendarAlert", "Không có văn bản áp dụng cho ngày đã chọn"],
  });
});
