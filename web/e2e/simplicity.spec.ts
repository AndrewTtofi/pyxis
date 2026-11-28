import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

// Pyxis is for owners who may rarely use a computer (docs/plain-words.md). These checks keep every customer
// page easy to see and short: readable text, big buttons, about two and a half phone screens at most (in Greek,
// the longer language), and no finance jargon unless the owner opens "Details".
const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const MAIN = [
  "/",
  "/cashflow",
  "/invoices",
  "/offers",
  "/financing",
  "/inventory",
  "/agents",
  "/jinius",
  "/city",
  "/reports",
  "/brief",
  "/afford",
  "/staff",
  "/import",
  "/settings",
  "/loans",
  "/funding",
  "/plans",
  "/personal",
  "/personal/spending",
  "/personal/save",
  "/personal/goals",
  "/personal/offers",
  "/personal/invest",
  "/personal/loans",
  "/transactions",
  "/personal/transactions",
];
const PHONE = { width: 390, height: 844 };
const MAX_SCREENS = 2.5;
const JARGON = /\b(DSO|APR|coverage|runway|margin)\b|ΣΕΠΕ/i;

async function connect(request: APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
  await request.post(`${API}/agents/run`);
}

async function open(page: Page, route: string) {
  await page.goto(route);
  await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible({ timeout: 20_000 });
  await page.waitForLoadState("networkidle");
}

test.describe("simplicity", () => {
  test.describe.configure({ timeout: 300_000 });

  test("text is at least 16px on every main page", async ({ page, request }, info) => {
    test.skip(info.project.name !== "desktop", "font sizes don't depend on the viewport");
    await connect(request);
    const problems: string[] = [];
    for (const route of MAIN) {
      await open(page, route);
      const r = await page.evaluate(() => {
        const body = parseFloat(getComputedStyle(document.body).fontSize);
        let big = 0;
        let all = 0;
        const tiny: string[] = [];
        const walker = document.createTreeWalker(document.querySelector("main") ?? document.body, NodeFilter.SHOW_TEXT);
        for (let n = walker.nextNode(); n; n = walker.nextNode()) {
          const text = (n.textContent ?? "").trim();
          const el = n.parentElement;
          if (!text || !el || el.closest("svg, .recharts-wrapper, [aria-hidden='true']")) continue;
          const box = el.getBoundingClientRect();
          if (!box.width || !box.height || !el.checkVisibility()) continue;
          const size = parseFloat(getComputedStyle(el).fontSize);
          all += text.length;
          if (size >= 15.9) big += text.length;
          if (size < 13.9) tiny.push(`${size}px "${text.slice(0, 30)}"`);
        }
        return { body, share: all ? big / all : 1, tiny: tiny.slice(0, 3) };
      });
      if (r.body < 16) problems.push(`${route}: body text ${r.body}px`);
      // Nearly all text is 16px or more; the rest (chart legends, small print) is never under 14px.
      if (r.share < 0.85) problems.push(`${route}: only ${Math.round(r.share * 100)}% of the text is ≥ 16px`);
      if (r.tiny.length) problems.push(`${route}: text under 14px ${r.tiny.join(", ")}`);
    }
    expect(problems).toEqual([]);
  });

  test("buttons and controls are at least 44px tall", async ({ page, request }, info) => {
    test.skip(info.project.name !== "mobile", "touch targets matter most on phones");
    await connect(request);
    const problems: string[] = [];
    for (const route of MAIN) {
      await open(page, route);
      const small = await page.evaluate(() => {
        const out: string[] = [];
        const controls = document.querySelectorAll(
          "main button, main [role='tab'], main [role='radio'], main summary, main select, main input:not([type='checkbox']):not([type='radio']):not([type='range']):not([type='file']), header button, nav button",
        );
        for (const el of Array.from(controls)) {
          if (el.closest("svg, .recharts-wrapper")) continue;
          const box = el.getBoundingClientRect();
          if (!box.width || !box.height || !(el as HTMLElement).checkVisibility()) continue;
          if (box.height < 43.5) out.push(`${el.tagName.toLowerCase()} "${(el.textContent || el.getAttribute("aria-label") || "").trim().slice(0, 30)}" ${Math.round(box.height)}px`);
        }
        return out.slice(0, 5);
      });
      if (small.length) problems.push(`${route}: ${small.join("; ")}`);
    }
    expect(problems).toEqual([]);
  });

  test(`every main page fits in ${MAX_SCREENS} phone screens in Greek`, async ({ page, request }, info) => {
    test.skip(info.project.name !== "mobile", "measured on a 390×844 phone");
    await connect(request);
    await page.setViewportSize(PHONE);
    await page.addInitScript(() => window.localStorage.setItem("pyxis.lang", "el"));
    const tall: string[] = [];
    for (const route of MAIN) {
      await open(page, route);
      const screens = await page.evaluate(() => document.documentElement.scrollHeight / window.innerHeight);
      if (screens > MAX_SCREENS) tall.push(`${route}: ${screens.toFixed(1)} screens`);
    }
    expect(tall).toEqual([]);
  });

  test("no finance jargon on the main pages (only behind Details)", async ({ page, request }, info) => {
    test.skip(info.project.name !== "desktop", "copy doesn't depend on the viewport");
    await connect(request);
    const found: string[] = [];
    for (const lang of ["en", "el"]) {
      await page.addInitScript((l) => window.localStorage.setItem("pyxis.lang", l), lang);
      for (const route of MAIN) {
        await open(page, route);
        // innerText leaves out closed <details>, so words behind "Details" don't count.
        const text = await page.locator("main").innerText();
        const m = text.match(JARGON);
        if (m) found.push(`${lang} ${route}: “${m[0]}”`);
      }
    }
    expect(found).toEqual([]);
  });
});
