/**
 * Every screen with sample data, on a desktop and a phone: no accessibility violation
 * (axe, WCAG 2.1 A/AA) and no sideways scrolling. SHOTS=<dir> also saves pictures.
 */
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const SIZES = { desktop: { width: 1280, height: 800 }, mobile: { width: 390, height: 844 } };

const SCREENS: Record<string, string> = {
  "trang-dau": "Câu hỏi gợi ý",
  "tra-loi": "Nguyên văn các khoản được trích",
  "canh-bao": "Nguyên văn các khoản được trích",
  "tu-choi": "Không tìm thấy quy định về nội dung này trong Bộ luật Lao động",
  "khong-co-van-ban": "Không có văn bản áp dụng cho ngày đã chọn",
  "thieu-loi-van-cu": "Chưa có lời văn áp dụng cho ngày bạn chọn",
  "da-sua-doi": "Điều 139. Nghỉ thai sản",
  "dang-tai": "Đang tìm điều khoản và soạn câu trả lời",
  "mat-mang": "Mất kết nối",
  "het-han-muc": "Đã hết lượt trả lời",
  "ca-dieu": "Điều 129. Bồi thường thiệt hại",
  "ca-dieu-139": "Điều 139. Nghỉ thai sản",
  "gop-y": "Lý do",
};

for (const [device, viewport] of Object.entries(SIZES)) {
  test.describe(device, () => {
    test.use({ viewport });
    for (const [screen, text] of Object.entries(SCREENS)) {
      test(screen, async ({ page }) => {
        const dialog = screen.startsWith("ca-dieu");
        const from: Record<string, string> = {
          "ca-dieu": "tra-loi",
          "ca-dieu-139": "da-sua-doi",
          "gop-y": "tra-loi",
        };
        await page.goto(`/?mau=${from[screen] ?? screen}`);
        if (dialog) {
          const clause = screen === "ca-dieu" ? "Khoản 1 Điều 129" : "Khoản 1 Điều 139";
          await page.getByRole("button", { name: `${clause}: xem cả Điều` }).click();
          await expect(page.getByRole("dialog").getByText("Khoản bạn chọn")).toBeVisible();
        }
        if (screen === "gop-y") await page.getByLabel("Không hữu ích").check();
        await expect(page.getByText(text, { exact: true }).last()).toBeVisible();
        await page.evaluate(() => document.fonts.ready);
        if (process.env.SHOTS) {
          await page.screenshot({
            path: `${process.env.SHOTS}/${device}-${screen}.png`,
            fullPage: !dialog,
          });
        }
        const wide = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        );
        expect(wide).toBe(0);
        const { violations } = await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
          .analyze();
        expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target)}`)).toEqual([]);
      });
    }
  });
}
