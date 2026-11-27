import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

// Cash or loan? (api/app/funding): the oven on Inventory -> Pyxis's advice -> a guided plan -> the Bank of
// Cyprus pre-approval; the hiring planner; and both views accessible in English and Greek. Every expected
// figure comes from the API (the demo numbers are retuned in parallel).
const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const SHOTS = process.env.SCREENSHOT_DIR;

type Comparison = { recommendation: "cash" | "loan"; headline: string; headline_el: string; pre_approve_href: string };
type Hire = { headline: string; headline_el: string };

async function connect(request: APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
}

// The demo order: the plan's free fixes, then the bridge, then grow.
async function closeTheGap(request: APIRequestContext) {
  for (const p of await (await request.post(`${API}/agents/run`)).json()) await request.post(`${API}/proposals/${p.id}/approve`);
  const offer = (await (await request.get(`${API}/proposals`)).json()).find(
    (p: { kind: string; status: string }) => p.kind === "financing.offer" && p.status === "proposed",
  );
  if (offer) await request.post(`${API}/proposals/${offer.id}/approve`);
}

async function shot(page: Page, name: string, project: string) {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}-${project}.png`, fullPage: true });
}

test("The oven: Pyxis's cash-or-loan advice, a guided plan and the pre-approval", async ({ page, request }, info) => {
  await connect(request);
  await closeTheGap(request);
  const c: Comparison = await (await request.get(`${API}/funding/compare`)).json();

  // Inventory: the oven replacement carries Pyxis's one-line suggestion.
  await page.goto("/inventory");
  const nudge = page.getByTestId("funding-nudge").first();
  await expect(nudge).toBeVisible({ timeout: 20_000 });
  await expect(nudge).toContainText(c.recommendation === "loan" ? "borrow" : "pay cash");
  await nudge.click();

  await expect(page).toHaveURL(/\/funding$/);
  const advice = page.getByTestId("funding-advice");
  await expect(advice.getByRole("heading", { level: 3 })).toHaveText(c.headline, { timeout: 20_000 });
  // One decision on screen; the side-by-side comparison sits behind "More details".
  await expect(page.getByTestId("funding-option-cash")).toBeHidden();
  await advice.getByText("More details", { exact: true }).click();
  await expect(page.getByTestId("funding-option-cash")).toBeVisible();
  await expect(page.getByTestId("funding-option-loan")).toBeVisible();
  await page.waitForLoadState("networkidle");
  await shot(page, "funding-compare", info.project.name);
  await axe(page);
  await noOverflow(page);

  // The details (chart with a table alternative) stay behind a disclosure.
  await page.getByText("The numbers behind it").click();
  await page.getByRole("button", { name: "Show as a table" }).click();
  await expect(page.getByRole("table")).toBeVisible();
  await axe(page);

  if (c.recommendation !== "loan") {
    await expect(page.getByRole("link", { name: "Pay from cash" })).toBeVisible();
    return;
  }
  await advice.getByRole("button", { name: "Yes, make me a plan" }).click();
  const plan = page.getByTestId("guided-plan");
  await expect(plan).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("step-preapprove")).toHaveAttribute("data-status", "ready");
  await expect(page.getByTestId("step-accept")).toHaveAttribute("data-status", "locked");
  await shot(page, "funding-plan", info.project.name);
  await axe(page);

  // Home: the plan's next step comes first.
  await page.goto("/");
  await expect(page.getByTestId("guided-next-step")).toContainText("Get pre-approved by Bank of Cyprus", { timeout: 20_000 });

  // Step 1 opens the smart-loan flow with the oven filled in.
  await page.goto("/plans");
  await page.getByTestId("step-preapprove").getByRole("link", { name: "Get pre-approved" }).click();
  await expect(page).toHaveURL(/\/loans\?purpose=Deck\+oven&amount=\d+/);
  await expect(page.getByRole("heading", { name: "Can you pay cash?" })).toBeVisible({ timeout: 20_000 });
});

test("Can I hire a baker? The hiring planner", async ({ page, request }, info) => {
  await connect(request);
  await closeTheGap(request);
  const h: Hire = await (await request.get(`${API}/funding/hire`)).json();
  await page.goto("/funding?view=hire");
  await expect(page.getByTestId("hire-headline")).toHaveText(h.headline, { timeout: 20_000 });
  await expect(page.getByRole("tab", { name: "Can I hire?" })).toHaveAttribute("aria-selected", "true");
  await page.waitForLoadState("networkidle");
  await shot(page, "funding-hire", info.project.name);
  await axe(page);
  await noOverflow(page);
  const without: Hire = await (await request.get(`${API}/funding/hire?with_oven=false`)).json();
  await page.getByRole("button", { name: "Without the new oven" }).click();
  await expect(page.getByTestId("hire-headline")).toHaveText(without.headline);
});

test("Cash or loan in Greek: advice, hiring planner and the plans page are accessible", async ({ page, request }, info) => {
  await connect(request);
  await closeTheGap(request);
  await page.addInitScript(() => window.localStorage.setItem("pyxis.lang", "el"));
  const c: Comparison = await (await request.get(`${API}/funding/compare`)).json();
  const h: Hire = await (await request.get(`${API}/funding/hire`)).json();
  await page.goto("/funding");
  await expect(page.getByTestId("funding-advice").getByRole("heading", { level: 3 })).toHaveText(c.headline_el, { timeout: 20_000 });
  await page.waitForLoadState("networkidle");
  await shot(page, "funding-compare-el", info.project.name);
  await axe(page);
  await noOverflow(page);
  await page.getByRole("tab", { name: "Μπορώ να προσλάβω;" }).click();
  await expect(page.getByTestId("hire-headline")).toHaveText(h.headline_el, { timeout: 20_000 });
  await axe(page);
  if (c.recommendation === "loan") await request.post(`${API}/funding/accept`, { data: { purchase: "oven" } });
  await page.goto("/plans");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Τα πλάνα σας", { timeout: 20_000 });
  await page.waitForLoadState("networkidle");
  await shot(page, "plans-el", info.project.name);
  await axe(page);
  await noOverflow(page);
});

test("Can I afford it? of €1,000 and up shows the cash-or-loan suggestion", async ({ page, request }) => {
  await connect(request);
  await closeTheGap(request);
  const n = await (await request.get(`${API}/funding/nudge?context=afford&label=Mixer&amount_cents=300000`)).json();
  expect(n.show).toBe(true);
  await page.goto("/afford");
  await page.getByLabel("What is it?").fill("Mixer");
  await page.getByLabel("Total amount (€)").fill("3000");
  await page.getByLabel("Total amount (€)").press("Enter");
  await expect(page.getByTestId("funding-nudge")).toContainText("Pyxis suggests", { timeout: 20_000 });
  await expect(page.getByTestId("funding-nudge")).toHaveAttribute("href", /\/funding\?purchase=custom&label=Mixer&amount=300000/);
});
