import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

// Jinius sales opportunities (owner sees -> consents -> Jinius assesses in its portal -> owner takes
// the order) and a personal Jinius Marketplace purchase. Numbers come from the API, not constants.
const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const KEY = "dev-jinius-partner-key";
const SHOTS = process.env.SCREENSHOT_DIR;

async function connect(request: APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
}

async function lowest(request: APIRequestContext): Promise<number> {
  return (await (await request.get(`${API}/forecast`)).json()).summary.lowest_balance_cents;
}

async function shot(page: Page, name: string, project: string) {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}-${project}.png`, fullPage: true });
}

async function signIn(page: Page) {
  await page.goto("/partner/jinius");
  await expect(page.getByText("Partner portal (demo)")).toBeVisible();
  await page.getByLabel("Partner key").fill(KEY);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("tab", { name: /Opportunities/ })).toBeVisible();
}

test("owner sees an opportunity, consents, Jinius assesses in its portal, owner takes the order", async ({ page, context, request }, info) => {
  await connect(request);
  const before = await lowest(request);
  const opp = await (await request.get(`${API}/opportunities/opp-hotel-credit`)).json();

  // Home: opportunities are a tab next to Decisions and Next moves
  await page.goto("/");
  await page.getByRole("tab", { name: /Opportunities/ }).click({ timeout: 20_000 });
  const home = page.getByTestId("home-opportunities");
  await expect(home.getByTestId(/^opportunity-/)).toBeVisible();

  // The Jinius page: shown first, in plain words, with one main button
  await page.goto("/jinius#opportunities");
  const card = page.getByTestId("opportunity-opp-hotel-credit");
  await expect(card.getByRole("heading", { name: opp.title })).toBeVisible({ timeout: 20_000 });
  await expect(card).toContainText(opp.buyer.name);
  await shot(page, "opps-jinius", info.project.name);
  await card.getByRole("button", { name: "Send to Jinius" }).click();
  const consent = card.getByTestId("opportunity-consent");
  for (const s of opp.shared) await expect(consent.getByText(s.label)).toBeVisible();
  await shot(page, "opps-consent", info.project.name);
  await card.getByRole("dialog").getByRole("button", { name: "Yes, do it" }).click();
  await expect(card).toHaveAttribute("data-status", /submitted|in_review/);
  expect(await lowest(request)).toBe(before);

  // Jinius's portal: the queue, the verified summary, approve with terms
  const portal = await context.newPage();
  await signIn(portal);
  const ref = (await (await request.get(`${API}/opportunities/opp-hotel-credit`)).json()).partner_ref;
  await portal.getByRole("button", { name: ref }).click();
  const detail = portal.getByTestId("pj-detail");
  await expect(detail.getByRole("heading", { name: opp.title })).toBeVisible();
  await expect(detail.getByText("Verified on Jinius")).toBeVisible();
  await shot(portal, "opps-portal", info.project.name);
  await detail.getByLabel("Reason (sent to the business)").fill("Repeat buyer, good record");
  await detail.getByRole("button", { name: "Approve" }).click();
  await expect(detail.getByRole("status")).toContainText("Approved by Jinius");
  expect(await lowest(request)).toBe(before);

  // Back to the owner: the answer is there, one tap takes it, and the forecast moves
  await page.bringToFront();
  await page.reload();
  await expect(card).toHaveAttribute("data-status", "approved", { timeout: 15_000 });
  await expect(card.getByText("Repeat buyer, good record")).toBeVisible();
  await card.getByRole("button", { name: "Take the order" }).click();
  await card.getByRole("dialog").getByRole("button", { name: "Yes, do it" }).click();
  await expect(card).toHaveAttribute("data-status", "won");
  const won = await (await request.get(`${API}/opportunities/opp-hotel-credit`)).json();
  const after = await lowest(request);
  expect(after).toBe(won.won.cash.lowest_with_cents);
  expect(after).not.toBe(before);
  await shot(page, "opps-won", info.project.name);
});

test("personal: buy from a merchant on the Jinius Marketplace in cash; Jinius sees the order", async ({ page, context, request }, info) => {
  await connect(request);
  const search = await (await request.get(`${API}/marketplace/search?q=laptop&workspace=personal`)).json();
  const first = search.items[0];
  const balanceBefore = search.balance_cents;

  await page.goto("/personal/offers?q=laptop");
  const market = page.getByTestId("marketplace-offers");
  await expect(market.getByRole("heading", { name: "On the Jinius Marketplace" })).toBeVisible({ timeout: 20_000 });
  const listing = market.getByTestId(`listing-${first.id}`);
  await expect(listing.getByText(first.label)).toBeVisible();
  await shot(page, "market-offers", info.project.name);
  await listing.getByRole("button", { name: /^Buy for/ }).click();
  await listing.getByRole("button", { name: "Yes, buy it" }).click();
  await expect(listing.getByTestId("marketplace-ordered")).toContainText(first.merchant);
  const after = await (await request.get(`${API}/marketplace/search?q=laptop&workspace=personal`)).json();
  expect(after.balance_cents).toBe(balanceBefore - first.total_cents);

  const portal = await context.newPage();
  await signIn(portal);
  await portal.getByRole("tab", { name: /Marketplace orders/ }).click();
  const orders = portal.getByTestId("pj-orders");
  await expect(orders.getByText(first.title)).toBeVisible();
  await orders.getByRole("button", { name: "Confirm" }).click();
  await expect(orders.getByText("Confirmed by the merchant")).toBeVisible();
  await shot(portal, "portal-orders", info.project.name);
});

test("personal: spread a Jinius Marketplace purchase with a Bank of Cyprus smart loan", async ({ page, request }, info) => {
  await connect(request);
  const search = await (await request.get(`${API}/marketplace/search?q=laptop&workspace=personal`)).json();
  const item = search.items[search.items.length - 1];
  await page.goto("/personal/offers?q=laptop");
  const listing = page.getByTestId(`listing-${item.id}`);
  await expect(listing).toBeVisible({ timeout: 20_000 });
  // One tap asks Bank of Cyprus for options straight away.
  await listing.getByRole("button", { name: "Spread the cost with Bank of Cyprus" }).click();
  const quote = listing.getByTestId("loan-quote");
  await expect(quote).toBeVisible({ timeout: 15_000 });
  await shot(page, "market-loan-quote", info.project.name);
  await quote.getByRole("button", { name: "Send for pre-approval" }).click();
  await expect(listing.getByTestId("loan-decision")).toContainText("Pre-approved", { timeout: 20_000 });
  await listing.getByRole("button", { name: "Pay with this loan" }).click();
  await expect(listing.getByTestId("marketplace-ordered")).toContainText(item.merchant);
  const orders = (await (await request.get(`${API}/marketplace/orders`)).json()).items;
  expect(orders[0].pay_with).toBe("loan");
  expect(orders[0].amount_cents).toBe(item.total_cents);
});

for (const lang of ["en", "el"] as const) {
  test(`opportunities, marketplace and portal are accessible (${lang})`, async ({ page, request }) => {
    await connect(request);
    await page.addInitScript((l) => localStorage.setItem("pyxis.lang", l), lang);
    await page.goto("/jinius");
    await expect(page.getByTestId("opportunity-opp-xmas-catering")).toBeVisible({ timeout: 20_000 });
    await page.getByTestId("opportunity-opp-xmas-catering").locator("summary").first().click();
    await axe(page);
    await noOverflow(page);

    await page.goto("/personal/offers?q=laptop");
    await expect(page.getByTestId("marketplace-offers")).toBeVisible({ timeout: 20_000 });
    await axe(page);
    await noOverflow(page);

    await page.goto("/partner/jinius");
    await expect(page.getByText(lang === "en" ? "Partner portal (demo)" : "Πύλη συνεργατών (επίδειξη)")).toBeVisible();
    await axe(page);
    await noOverflow(page);
  });
}
