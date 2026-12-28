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
  const open = page.getByRole("button", { name: "Xem cả Điều 129" });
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
  await expect(page.getByRole("button", { name: "Xem cả Điều 168" })).toBeVisible();
  await expect(answerTitle(page)).toHaveCount(0);
  await expect(page.locator(".problem")).toHaveCount(0);
});

test("a date after 2027-03-01 shows the warning right above the answer", async ({ page }) => {
  await ask(page, "Công ty tạm ngừng việc vì mất điện thì trả lương thế nào?", "02/03/2027");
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
  await page.getByRole("button", { name: "Xem cả Điều 139" }).click();
  const effects = page.getByRole("dialog").locator(".effect");
  await expect(effects).toHaveText([changed, ...Array(4).fill("Áp dụng từ 01/01/2021")]);
});

test("refusals that depend on the date have their own titles", async ({ page }) => {
  await ask(page, MATERNITY, "01/03/2026");
  await expect(
    page.getByRole("heading", { name: "Chưa có lời văn áp dụng cho ngày bạn chọn" }),
  ).toBeVisible();
  await ask(page, MATERNITY, "31/12/2020");
  await expect(
    page.getByRole("heading", { name: "Không có văn bản áp dụng cho ngày đã chọn" }),
  ).toBeVisible();
});

test("desktop: the answer stays put while the law scrolls", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 640 });
  await ask(page, ANSWERED);
  const main = page.locator(".outcome-main");
  const box = () => main.evaluate((e) => e.getBoundingClientRect().toJSON() as DOMRect);
  // Taller than the screen here: it stops with its end on screen, 16 px from the edge.
  await page.setViewportSize({ width: 1280, height: 500 });
  await expect(answerTitle(page)).toBeInViewport();
  const scrollTo = (extra: number) =>
    page.locator(".outcome").evaluate((e, more) => {
      const r = e.getBoundingClientRect();
      window.scrollTo({ top: window.scrollY + r.bottom - innerHeight - more, behavior: "instant" });
    }, extra);
  await scrollTo(120);
  const { height } = await box();
  expect(height).toBeGreaterThan(500);
  await expect.poll(async () => Math.round((await box()).bottom)).toBe(484);
  await scrollTo(80);
  await expect.poll(async () => Math.round((await box()).bottom)).toBe(484);
  // On a screen where it fits, its start stays 16 px from the top.
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.locator(".outcome").evaluate((e) => {
    window.scrollTo({ top: window.scrollY + e.getBoundingClientRect().top + 60, behavior: "instant" });
  });
  await expect.poll(async () => Math.round((await box()).top)).toBe(16);
});

test("desktop: after the answer the question is one row, and can be asked again", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/");
  const field = page.getByLabel("Câu hỏi của bạn");
  const height = async () => (await field.boundingBox())!.height;
  expect(await height()).toBeGreaterThan(80);
  await field.fill(ANSWERED);
  await field.press("Enter");
  await expect(answerTitle(page)).toBeFocused();
  expect(await height()).toBe(52);
  const tops = await page
    .locator("#question, #as-of, .ask .primary")
    .evaluateAll((all) => all.map((e) => Math.round(e.getBoundingClientRect().top)));
  expect(new Set(tops).size).toBe(1);
  await expect(page.getByRole("button", { name: "Hỏi câu khác" })).toHaveCount(0);
  await field.fill(MATERNITY);
  await field.press("Enter");
  await expect(page.getByRole("heading", { name: MATERNITY })).toBeVisible();
});

test("phone: question and button only, then the form again with the old question", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await ask(page, ANSWERED, "2/3/2027");
  await expect(answerTitle(page)).toBeFocused();
  await expect(answerTitle(page)).toBeInViewport();
  const question = page.getByRole("heading", { name: ANSWERED });
  await expect(question).toHaveCount(1);
  await expect(question).toBeInViewport();
  await expect(page.getByText("Luật tại ngày 02/03/2027")).toBeVisible();
  const field = page.getByLabel("Câu hỏi của bạn");
  await expect(field).toHaveCount(0);

  await page.getByRole("button", { name: "Hỏi câu khác" }).focus();
  await page.keyboard.press("Enter");
  await expect(field).toBeFocused();
  await expect(field).toHaveValue(ANSWERED);
  await expect(page.getByLabel("Luật áp dụng tại ngày")).toHaveValue("02/03/2027");
  await expect(question).toHaveCount(1); // the old answer still says what it answers
  await field.fill(MATERNITY);
  await field.press("Enter");
  await expect(page.getByRole("heading", { name: MATERNITY })).toBeVisible();
  await expect(field).toHaveCount(0);
});

for (const [name, viewport] of Object.entries({
  desktop: { width: 1280, height: 700 },
  phone: { width: 390, height: 700 },
})) {
  test(`${name}: a clause in the answer leads to its text and lights it up`, async ({ page }) => {
    await page.setViewportSize(viewport);
    await ask(page, ANSWERED);
    await expect(page.locator(".reply a")).toHaveText([
      "Khoản 1 Điều 102",
      "Khoản 1 Điều 129",
      "Khoản 3 Điều 102",
    ]);
    const clause = page.getByRole("group", { name: "Khoản 1 Điều 129" });
    const lit = () => clause.evaluate((e) => getComputedStyle(e).backgroundColor);
    expect(await lit()).toBe("rgba(0, 0, 0, 0)");
    await page.getByRole("link", { name: "Khoản 1 Điều 129" }).focus();
    await page.keyboard.press("Enter");
    await expect(clause).toBeFocused();
    await expect(clause).toBeInViewport();
    expect(await lit()).not.toBe("rgba(0, 0, 0, 0)");
    await expect.poll(lit, { timeout: 5000 }).toBe("rgba(0, 0, 0, 0)");
    expect(page.url()).not.toContain("#");
  });
}

test("the answer is text: HTML in it is shown, not run; uncited clauses are not links", async ({
  page,
}) => {
  await page.route("**/api/ask", async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.answer =
      '<img src=x onerror="window.hacked=1"> <a href="https://x.example">Khoản 1 Điều 102</a> ' +
      "[Khoản 9 Điều 102](https://x.example) và Khoản 5 Điều 98.";
    await route.fulfill({ response, json: body });
  });
  await ask(page, ANSWERED);
  await expect(page.locator(".reply")).toContainText('<img src=x onerror="window.hacked=1"> <a href=');
  await expect(page.locator(".reply img")).toHaveCount(0);
  await expect(page.locator(".reply a")).toHaveText(["Khoản 1 Điều 102"]);
  await expect(page.locator(".reply a")).toHaveAttribute("href", "#khoan-d102-k1");
  expect(await page.evaluate(() => "hacked" in window)).toBe(false);
});

test.describe("date field in a browser that writes the month first", () => {
  test.use({ locale: "en-US" });

  test("typing, calendar and errors, always dd/mm/yyyy", async ({ page }) => {
    await page.goto("/");
    const date = page.getByLabel("Luật áp dụng tại ngày");
    const problem = page.locator("#as-of-problem");
    await expect(date).toHaveValue(/^\d\d\/\d\d\/\d{4}$/);
    await date.fill("");
    await date.pressSequentially("02032027");
    await expect(date).toHaveValue("02/03/2027");
    await date.fill("2/3/2027");
    await date.blur();
    await expect(date).toHaveValue("02/03/2027");

    // A wrong date: said at once, and nothing is sent.
    let sent = "";
    page.on("request", (r) => {
      if (r.url().endsWith("/api/ask")) sent = r.postData() ?? "";
    });
    await page.getByLabel("Câu hỏi của bạn").fill(ANSWERED);
    await date.fill("31/02/2027");
    await page.getByRole("button", { name: "Hỏi", exact: true }).click();
    await expect(problem).toHaveText("Tháng 2/2027 không có ngày 31.");
    await expect(date).toBeFocused();
    await expect(date).toHaveAttribute("aria-invalid", "true");
    expect(sent).toBe("");

    // The browser's calendar opens from the button, by keyboard too, and fills the field.
    await page.evaluate(() => {
      const w = window as unknown as { opened: number };
      w.opened = 0;
      HTMLInputElement.prototype.showPicker = () => void w.opened++;
    });
    await page.keyboard.press("Tab");
    await expect(page.getByRole("button", { name: "Chọn ngày trên lịch" })).toBeFocused();
    await page.keyboard.press("Enter");
    expect(await page.evaluate(() => (window as unknown as { opened: number }).opened)).toBe(1);
    await page.locator("input.picker").fill("2027-03-05");
    await expect(date).toHaveValue("05/03/2027");
    await expect(problem).toBeHidden();
    await page.getByRole("button", { name: "Hỏi", exact: true }).click();
    await expect(answerTitle(page)).toBeVisible();
    expect(JSON.parse(sent).as_of).toBe("2027-03-05");
  });

  test("the button opens the real calendar", async ({ page }) => {
    await page.goto("/");
    const failed = await page.evaluate(() => {
      const w = window as unknown as { pickerError?: string };
      const real = HTMLInputElement.prototype.showPicker;
      HTMLInputElement.prototype.showPicker = function () {
        try {
          real.call(this);
          w.pickerError = "none";
        } catch (e) {
          w.pickerError = String(e);
        }
      };
      return w.pickerError;
    });
    expect(failed).toBeUndefined();
    await page.getByRole("button", { name: "Chọn ngày trên lịch" }).click();
    expect(await page.evaluate(() => (window as unknown as { pickerError?: string }).pickerError)).toBe("none");
  });
});

test("feedback: what was written survives a change of width, and is sent", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await ask(page, ANSWERED);
  await page.getByLabel("Không hữu ích").check();
  await page.getByRole("button", { name: "Gửi góp ý" }).click();
  await expect(page.getByText("Vui lòng chọn một lý do.")).toBeVisible();
  await page.getByLabel("Khó hiểu").check();
  await page.getByLabel("Ghi chú (không bắt buộc)").fill("Câu thứ hai quá dài");
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByLabel("Khó hiểu")).toBeChecked();
  await expect(page.getByLabel("Ghi chú (không bắt buộc)")).toHaveValue("Câu thứ hai quá dài");
  const sent = page.waitForRequest("**/api/feedback");
  await page.getByRole("button", { name: "Gửi góp ý" }).click();
  expect((await sent).postDataJSON()).toMatchObject({ helpful: false, reason: "unclear", consent: false });
  expect((await sent).postDataJSON()).not.toHaveProperty("question");
  await expect(page.getByText("Đã gửi góp ý. Cảm ơn bạn.")).toBeVisible();
});

test("first page: the clause shown is the one in the parsed Code", async ({ page }) => {
  await page.goto("/");
  const article = await (await page.request.get("/api/articles/97")).json();
  const clause = article.clauses.find((c: { clause: string }) => c.clause === "4");
  await expect(page.locator(".example .law-title")).toHaveText(article.heading);
  expect(await page.locator(".example .law").textContent()).toBe(clause.content);
  await expect(page.locator(".example mark")).toHaveCount(2);
});

test("first page on a phone: suggested questions before the example, for every reader", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.locator(".example")).toHaveCount(1);
  const order = await page
    .locator("#question, .ask .primary, .suggestions button, .example, #lookup")
    .evaluateAll((all) => all.map((e) => [e.id || e.className || "suggestion", e.getBoundingClientRect().top] as const));
  // Document order, which screen readers follow, is also top to bottom.
  expect(order.map(([name]) => name)).toEqual([
    "question", "primary", ...Array(4).fill("suggestion"), "example", "lookup",
  ]);
  expect(order.map(([, top]) => top)).toEqual(order.map(([, top]) => top).sort((a, b) => a - b));
  // And so does the Tab key.
  await page.getByLabel("Câu hỏi của bạn").focus();
  const tops: number[] = [];
  for (let i = 0; i < 9; i++) {
    tops.push(
      await page.evaluate(() => document.activeElement!.getBoundingClientRect().top + scrollY),
    );
    await page.keyboard.press("Tab");
  }
  expect(tops.map(Math.round)).toEqual(tops.map(Math.round).sort((a, b) => a - b));
  // Side by side on a desktop: the example belongs to the band.
  await page.setViewportSize({ width: 1280, height: 800 });
  await expect(page.locator(".hero .example")).toHaveCount(1);
});

const NOTE = "Không nhập thông tin cá nhân. Câu hỏi được gửi tới dịch vụ AI bên thứ ba.";

test("the privacy note stands under the question, also when the form is opened again", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const note = page.locator("#question-note");
  const field = page.getByLabel("Câu hỏi của bạn");
  await expect(note).toHaveText(NOTE);
  await expect(field).toHaveAccessibleDescription(NOTE);
  await field.fill(ANSWERED);
  await field.press("Enter");
  await expect(answerTitle(page)).toBeVisible();
  await expect(note).toHaveCount(0);
  await page.getByRole("button", { name: "Hỏi câu khác" }).click();
  await expect(note).toHaveText(NOTE);
});

test("the answer on screen has ordinary spaces; feedback sends what the model wrote", async ({ page }) => {
  const raw = "Theo Khoản\u202f1\u202fĐiều\u202f102, không quá 30\u202f% tiền lương.";
  await page.route("**/api/ask", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), answer: raw } });
  });
  await ask(page, ANSWERED);
  await expect(page.locator(".reply a")).toBeVisible();
  expect(await page.locator(".reply").textContent()).toBe(
    "Theo Khoản\u00a01\u00a0Điều\u00a0102, không quá 30 % tiền lương.",
  );
  await page.getByText("Hữu ích", { exact: true }).click();
  await page.getByLabel(/Tôi đồng ý lưu/).check();
  const sent = page.waitForRequest("**/api/feedback");
  await page.getByRole("button", { name: "Gửi góp ý" }).click();
  expect((await sent).postDataJSON().answer).toBe(raw);
});

test("fonts: ours, from this server, for every Vietnamese letter", async ({ page }) => {
  const hosts = new Set<string>();
  page.on("request", (r) => hosts.add(new URL(r.url()).host));
  await page.goto("/");
  await page.evaluate(() => {
    const vowels = "aăâeêioôơuưy";
    const marks = ["", "\u0300", "\u0301", "\u0303", "\u0309", "\u0323"];
    const letters = [...vowels].flatMap((v) => marks.map((m) => (v + m).normalize("NFC"))).join("") + "đ";
    for (const [id, family, weights] of [
      ["sans", "var(--sans)", [400, 500, 600, 700]],
      ["serif", "var(--serif)", [400, 600]],
    ] as const) {
      const div = document.body.appendChild(document.createElement("div"));
      div.id = id;
      for (const w of weights) {
        const p = div.appendChild(document.createElement("p"));
        p.textContent = letters + letters.toUpperCase() + " 0123456789 §–…“”";
        p.style.font = `${w} 18px ${family}`;
      }
    }
  });
  await page.waitForTimeout(300); // lets the browser ask for the files
  await page.evaluate(() => document.fonts.ready);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("DOM.enable");
  await cdp.send("CSS.enable");
  const { root } = await cdp.send("DOM.getDocument");
  for (const [id, family] of [
    ["sans", "Be Vietnam Pro"],
    ["serif", "Source Serif 4"],
  ]) {
    const { nodeIds } = await cdp.send("DOM.querySelectorAll", { nodeId: root.nodeId, selector: `#${id} p` });
    expect(nodeIds.length).toBeGreaterThan(1);
    for (const nodeId of nodeIds) {
      const { fonts } = await cdp.send("CSS.getPlatformFontsForNode", { nodeId });
      for (const f of fonts) {
        expect(f.familyName).toContain(family);
        expect(f.isCustomFont).toBe(true);
      }
    }
  }
  expect([...hosts]).toEqual([new URL(page.url()).host]);
});

test("the tab has our icon", async ({ page }) => {
  await page.goto("/");
  const href = await page.locator('link[rel="icon"]').getAttribute("href");
  const icon = await page.request.get(href!);
  expect(icon.headers()["content-type"]).toContain("image/svg+xml");
  expect(await icon.text()).toContain("#4a2c1d");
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

test("budget used up: says so, offers the video, and the law can still be read", async ({ page }) => {
  await page.route("**/api/ask", (route) =>
    route.fulfill({
      status: 429,
      json: {
        error: {
          code: "DAILY_BUDGET_EXHAUSTED",
          message: "Hệ thống đã dùng hết lượt trả lời trong 24 giờ qua.",
          retry_after: 7200,
        },
      },
    }),
  );
  await page.route("**/api/meta", async (route) => {
    const meta = await (await route.fetch()).json();
    await route.fulfill({ json: { ...meta, demo_video_url: "https://video.test/demo" } });
  });
  await ask(page, ANSWERED);
  const panel = page.getByRole("alert");
  await expect(panel.getByText("Thử lại sau khoảng 2 giờ.")).toBeVisible();
  await expect(panel.getByRole("link", { name: /Xem video demo/ })).toHaveAttribute(
    "href",
    "https://video.test/demo",
  );
  await panel.getByRole("button", { name: "Đọc nguyên văn một Điều" }).click();
  await page.keyboard.type("129");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog").getByText("Điều 129. Bồi thường thiệt hại")).toBeVisible();
});
