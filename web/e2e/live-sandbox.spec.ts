import { expect, test, type Page } from "@playwright/test";

// The live part of the pitch, on the real Bank of Cyprus sandbox (docs/demo-script.md, "Live sandbox
// stage checklist"). Skipped unless E2E_LIVE=1, so CI and normal runs stay offline.
//
//   docker compose up -d                      # .env: MOCK_MODE=false, BOC_STORY=overlay
//   cd web && E2E_LIVE=1 pnpm exec playwright test live-sandbox --project=desktop
//
// It needs the web on :3000 (the BoC app's registered redirect is http://localhost:3000/callback/boc),
// network access to the sandbox, and leaves the stack reset (landing page) when it ends.
// Each step's time is printed; the stage budget for the live part is 60 s.
const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const LIVE = process.env.E2E_LIVE === "1";

test.skip(!LIVE, "live sandbox rehearsal: set E2E_LIVE=1");
test.describe.configure({ mode: "serial" });
// Fail a stuck step fast instead of hanging until the test timeout.
test.use({ actionTimeout: 20_000, navigationTimeout: 30_000 });

const timings: [string, number][] = [];
async function step<T>(name: string, fn: () => Promise<T>): Promise<T> {
  const t0 = Date.now();
  const out = await test.step(name, fn);
  const ms = Date.now() - t0;
  timings.push([name, ms]);
  console.log(`${ms > 3000 ? "SLOW" : "  ok"} ${(ms / 1000).toFixed(1).padStart(5)} s  ${name}`);
  return out;
}

/** The BoC sandbox pages: login (999999 / 112233), tick the current account, Submit, any OTP, Confirm. */
async function bocConsent(page: Page) {
  await page.waitForURL(/sandbox\.bankofcyprus\.com/, { timeout: 30_000 });
  await page.locator("#username").fill("999999");
  await page.locator("#password").fill("112233");
  await page.locator("#password").press("Enter");
  const current = page.locator('input[name="accounts[0].selected"]');
  await current.waitFor({ timeout: 30_000 });
  // Tick every account: goal standing orders need the savings account in the consent.
  const all = page.locator('input[name^="accounts["][name$="].selected"]');
  for (let i = 0; i < (await all.count()); i++) await all.nth(i).check();
  await page.locator("#submitBtn").click();
  await page.locator("#otp input").first().waitFor({ timeout: 30_000 });
  const otp = page.locator("#otp input");
  const n = await otp.count();
  for (let i = 0; i < n; i++) await otp.nth(i).fill(n === 1 ? "123456" : String((i + 1) % 10));
  await page.locator("#confirmBtn").click();
}

test.afterAll(async ({ request }) => {
  // Leave the stage stack on the sandbox, reset, so "/" shows the landing page.
  await request.post(`${API}/demo/reset`);
  const total = timings.reduce((s, [, ms]) => s + ms, 0);
  console.log(`total ${(total / 1000).toFixed(1)} s over ${timings.length} steps`);
});

test("live: connect Bank of Cyprus, fix February, finance the oven, ask in Greek, pay suppliers", async ({ page, request }) => {
  test.setTimeout(240_000);
  const status = await (await request.get(`${API}/bank/status`)).json();
  expect(status.mock_mode, "the API must run on the sandbox (MOCK_MODE=false)").toBe(false);
  await request.post(`${API}/demo/reset`);

  const h1 = page.getByRole("heading", { level: 1 });

  await step("landing", async () => {
    await page.goto("/");
    await expect(page.getByRole("button", { name: "Connect Bank of Cyprus" }).first()).toBeVisible({ timeout: 15_000 });
  });

  await step("Connect Bank of Cyprus -> BoC login page", async () => {
    await page.getByRole("button", { name: "Connect Bank of Cyprus" }).first().click();
    await page.waitForURL(/sandbox\.bankofcyprus\.com/, { timeout: 30_000 });
  });

  await step("BoC sandbox login + consent + OTP", () => bocConsent(page));

  await step("back to Home: Here's your day + the shortfall", async () => {
    await page.waitForURL("http://localhost:3000/**", { timeout: 30_000 });
    await expect(h1).toContainText("Here's your day", { timeout: 30_000 });
    await expect(page.getByTestId("home-status")).toContainText("run short", { timeout: 15_000 });
  });

  await step("Cash flow: short on 12 February", async () => {
    await page.getByRole("link", { name: "See your cash flow" }).click();
    await expect(page).toHaveURL(/\/cashflow$/);
    await expect(h1).toContainText("short on", { timeout: 15_000 });
    await expect(h1).toContainText("February");
  });

  await step("Approve all Pyxis suggestions -> bridge offer", async () => {
    await expect(page.getByRole("heading", { name: /Chase .* for/ }).first()).toBeVisible({ timeout: 15_000 });
    await page.getByRole("button", { name: /Approve all/ }).click();
    await expect(page.getByRole("button", { name: "Apply in one tap" })).toBeVisible({ timeout: 30_000 });
  });

  await step("Apply in one tap -> gap closed", async () => {
    await page.getByRole("button", { name: "Apply in one tap" }).click();
    await expect(page.getByText(/Approved\. .* will be paid into your account/)).toBeVisible({ timeout: 15_000 });
    await expect(h1).toContainText("stays above zero");
  });

  await step("Cash or loan? for the oven", async () => {
    await expect(page.getByRole("button", { name: "Next 12 months" })).toHaveAttribute("aria-pressed", "true", { timeout: 15_000 });
    // Now grow -> See the full plan -> the oven lever's "borrow or pay cash" line -> /funding
    await page.getByTestId("now-grow").getByRole("link", { name: /See the full plan/ }).click();
    await expect(page).toHaveURL(/\/financing/);
    const oven = page.getByTestId("lever-oven");
    await oven.locator("summary").first().click(); // the lever's Details
    await oven.getByTestId("funding-nudge").click();
    await expect(page).toHaveURL(/\/funding/);
    await expect(page.getByTestId("funding-advice").getByRole("heading", { level: 3 })).toBeVisible({ timeout: 15_000 });
  });

  await step("Get pre-approved -> the bank's decision", async () => {
    const advice = page.getByTestId("funding-advice");
    await advice.getByText("More details", { exact: true }).click();
    await advice.getByRole("link", { name: "Get pre-approved" }).click();
    await expect(page).toHaveURL(/\/loans\?/);
    await expect(page.getByRole("heading", { name: "Can you pay cash?" })).toBeVisible({ timeout: 15_000 });
    await page.getByRole("button", { name: /See how to pay it back|spread the cost/ }).click();
    await page.getByRole("button", { name: "Next", exact: true }).click();
    await page.getByRole("button", { name: "Send to Bank of Cyprus" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Yes, send it" }).click();
    await expect(page.getByRole("heading", { name: /Bank of Cyprus said yes/ })).toBeVisible({ timeout: 20_000 });
  });

  await step("the 12-month line", async () => {
    await page.goto("/cashflow");
    await expect(page.getByRole("button", { name: "Next 12 months" })).toHaveAttribute("aria-pressed", "true", { timeout: 15_000 });
    await expect(page.getByTestId("growth-path-chart")).toBeVisible();
  });

  await step("Ask Pyxis in Greek: the oven in January", async () => {
    await page.getByRole("button", { name: "Ask Pyxis" }).first().click();
    const input = page.locator("#assistant-input");
    await input.fill("Μπορώ να αγοράσω φούρνο 3.000 ευρώ τον Ιανουάριο;");
    const answer = page.waitForResponse((r) => r.url().endsWith("/assistant/chat") && r.request().method() === "POST");
    await input.press("Enter");
    const res = await answer;
    expect(res.status()).toBe(200);
    const reply: { reply: string } = await res.json();
    console.log(`        assistant: ${reply.reply.replace(/\s+/g, " ").slice(0, 160)}`);
    expect(reply.reply).toMatch(/[Α-Ωα-ω]{4}/); // a Greek question gets a Greek answer
    await expect(page.getByText(reply.reply.split("\n")[0].slice(0, 40)).first()).toBeVisible();
    await page.getByRole("button", { name: "Close assistant" }).click();
  });

  await step("supplier batch: real signed mass payment (PDNG)", async () => {
    const proposals: { kind: string; status: string; result?: Record<string, unknown> }[] = await (await request.get(`${API}/proposals`)).json();
    const batch = proposals.find((p) => p.kind.startsWith("payments.") && p.result && "raw_status" in p.result);
    expect(batch, JSON.stringify(proposals.map((p) => [p.kind, p.status]))).toBeTruthy();
    expect(batch!.status).toBe("executed");
    expect(batch!.result!.raw_status).toBe("PDNG");
    expect((batch!.result!.bank_payment_ids as string[]).length).toBeGreaterThan(0);
    const r = batch!.result!;
    console.log(`        batch ${r.batch_id}: ${r.payment_count} payments, ${r.valid_count} valid, ${r.raw_status}, ${(r.bank_payment_ids as string[]).length} BoC payment ids`);
  });

  await step("the activity log shows it", async () => {
    await page.goto("/cashflow#activity");
    const activity = page.getByRole("tabpanel", { name: "Activity" });
    await expect(activity.getByRole("heading", { name: "Activity", exact: true })).toBeVisible({ timeout: 15_000 });
    const audit: { action: string; summary: string }[] = await (await request.get(`${API}/audit`)).json();
    const paid = audit.find((e) => /batch/i.test(e.summary) && /execut|paid|sent/i.test(`${e.action} ${e.summary}`));
    expect(paid, JSON.stringify(audit.slice(0, 15).map((e) => [e.action, e.summary]))).toBeTruthy();
    console.log(`        activity: [${paid!.action}] ${paid!.summary}`);
    // The log shows the newest few; page back ("Show N more") to the batch, as on stage.
    const entry = activity.getByText(paid!.summary, { exact: true }).first();
    const more = activity.getByRole("button", { name: /^Show \d+ more$/ }).first();
    for (let i = 0; i < 15 && !(await entry.isVisible()) && (await more.isVisible()); i++) await more.click();
    await expect(entry).toBeVisible({ timeout: 15_000 });
  });
});
