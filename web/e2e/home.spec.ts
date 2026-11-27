import { expect, test, type APIRequestContext } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const SHOTS = process.env.SCREENSHOT_DIR;

// Home is the CFO's briefing: a greeting, one status sentence, the decision queue, the numbers and the team.
// The demo numbers get retuned, so these tests check structure and values read from the API, not literal euros.
async function connect(request: APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
}

const euros = (cents: number) =>
  new Intl.NumberFormat("en-CY", { style: "currency", currency: "EUR", maximumFractionDigits: 0, minimumFractionDigits: 0 }).format(cents / 100);

test.afterAll(async ({ request }) => {
  await request.post(`${API}/demo/reset`);
});

test("Home greets Maria with her day and every line links on", async ({ page, request }, info) => {
  await connect(request);
  await page.goto("/");
  const h1 = page.getByRole("heading", { level: 1 });
  await expect(h1).toHaveText(/^Good (morning|afternoon|evening), Maria\. Here's your day\.$/, { timeout: 15_000 });

  // The status sentence comes from the forecast: the gap in euros, and how many decisions wait.
  const fc = await (await request.get(`${API}/forecast`)).json();
  const proposals: { status: string }[] = await (await request.get(`${API}/proposals`)).json();
  const open = proposals.filter((p) => p.status === "proposed").length;
  const status = page.getByTestId("home-status");
  if (fc.summary.gap_cents > 0) await expect(status).toContainText(euros(fc.summary.gap_cents));
  if (open > 1) await expect(status).toContainText(`${open} decisions`);

  // The decision queue shows at most two (one decision per card), with the rest counted.
  const decisions = page.getByTestId("home-decisions").getByRole("listitem");
  await expect(decisions).toHaveCount(Math.min(2, open));
  await expect(page.getByRole("heading", { level: 2, name: new RegExp(`Decisions for you\\s*${open}`) })).toBeVisible();

  // The numbers link to their pages.
  const links: [string, string][] = [
    ["metric-lowest", "/cashflow"],
    ["metric-next30", "/cashflow"],
    ["metric-dso", "/reports"],
    ["metric-margin", "/reports"],
    ["metric-owed", "/invoices"],
    ["metric-savings", "/offers"],
    ["metric-growth", "/financing#grow"],
    ["metric-cash", "/cashflow"],
  ];
  for (const [id, href] of links) await expect(page.getByTestId(id)).toHaveAttribute("href", href);
  await expect(page.getByTestId("metric-cash")).toContainText(euros(fc.summary.opening_balance_cents));
  const reports = await (await request.get(`${API}/reports`)).json();
  await expect(page.getByTestId("metric-dso")).toContainText(`${Math.round(reports.key.avg_days_to_pay)} days`);
  await expect(page.getByTestId("metric-dso")).toContainText("Your customers pay you in");

  // The team: each member one line, linking to where the work lives.
  for (const [id, href] of [["collections", "/agents"], ["payments", "/agents"], ["procurement", "/offers"], ["city", "/city"]]) {
    await expect(page.getByTestId(`team-${id}`).first()).toHaveAttribute("href", href);
  }
  // The partner note is a desktop footnote; phones keep Home short.
  if (info.project.name === "desktop") {
    await expect(page.getByRole("complementary", { name: "Who your team works with" })).toContainText("Bank of Cyprus");
  }

  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);
  if (SHOTS && info.project.name === "desktop") await page.screenshot({ path: `${SHOTS}/home-desktop-en.png`, fullPage: true });

  // The lowest-point line opens the forecast.
  await page.getByTestId("metric-lowest").click();
  await expect(page).toHaveURL(/\/cashflow$/);
  await expect(h1).toContainText("short on", { timeout: 15_000 });
});

test("Home fits about one and a half screens on a laptop", async ({ page, request }, info) => {
  test.skip(info.project.name !== "desktop", "desktop height budget");
  await connect(request);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await expect(page.getByTestId("home-status")).toBeVisible({ timeout: 15_000 });
  await page.waitForLoadState("networkidle");
  const height = await page.evaluate(() => document.documentElement.scrollHeight);
  // Text is larger for owners who rarely use computers (16–17px), so allow a little under one and a half screens.
  expect(height).toBeLessThanOrEqual(900 * 1.45);
});

test("approving from Home takes the decision off the queue", async ({ page, request }) => {
  await connect(request);
  await page.goto("/");
  const first = page.getByTestId("home-decisions").getByRole("listitem").first();
  await expect(first).toBeVisible({ timeout: 15_000 });
  const before = (await (await request.get(`${API}/proposals`)).json()).filter((p: { status: string }) => p.status === "proposed").length;
  await first.getByRole("button", { name: /^Yes, do it: / }).click();
  // The same "Do this now?" dialog as every Pyxis suggestion.
  const dialog = page.getByRole("dialog", { name: "Do this now?" });
  await dialog.getByRole("button", { name: "Yes, do it" }).click();
  await expect(page.getByRole("heading", { level: 2, name: new RegExp(`Decisions for you\\s*${before - 1 || ""}$`) })).toBeVisible({ timeout: 15_000 });
});

test("Home in Greek", async ({ page, request }, info) => {
  await connect(request);
  await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  await page.goto("/");
  const h1 = page.getByRole("heading", { level: 1 });
  await expect(h1).toHaveText(/^(Καλημέρα|Καλό απόγευμα|Καλησπέρα), Μαρία\./, { timeout: 15_000 });
  await expect(page.getByRole("heading", { level: 2, name: /Αποφάσεις για εσάς/ })).toBeVisible();
  await expect(page.getByRole("link", { name: "Αρχική", exact: true }).first()).toBeVisible();
  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);
  if (SHOTS && info.project.name === "mobile") await page.screenshot({ path: `${SHOTS}/home-mobile-el.png`, fullPage: true });
  await page.getByRole("link", { name: "Δείτε τις ταμειακές ροές" }).click();
  await expect(h1).toContainText("Θα σας λείψουν", { timeout: 15_000 });
});

test("the personal Home is the money coach's briefing", async ({ page, request }, info) => {
  await connect(request);
  await page.goto("/personal");
  const h1 = page.getByRole("heading", { level: 1 });
  await expect(h1).toContainText("Maria", { timeout: 15_000 });
  await expect(h1).toContainText("money coach");
  const savings = await (await request.get(`${API}/personal/savings`)).json();
  const open = savings.suggestions.filter((s: { status: string }) => s.status === "proposed").length;
  await expect(page.getByTestId("p-home-decisions").getByRole("listitem")).toHaveCount(Math.min(2, open));
  for (const [id, href] of [["spending", "/personal/spending"], ["save", "/personal/save"], ["invest", "/personal/invest"], ["offers", "/personal/offers"]]) {
    await expect(page.getByTestId(`team-${id}`).first()).toHaveAttribute("href", href);
  }
  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/personal-home-${info.project.name}.png`, fullPage: true });
});
