import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

// Jinius network features on the mock gateway: invite suppliers (J2), tenders end to end (J3),
// the Marketplace shop draft (J4), the "Through Jinius" panel (J5) and the assistant.
const API = process.env.E2E_API_URL ?? "http://localhost:8000";
// Set SCREENSHOT_DIR to save pictures (for review; not needed in CI).
const SHOTS = process.env.SCREENSHOT_DIR;

async function connect(request: APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
  await request.post(`${API}/agents/run`);
}

async function shot(page: Page, name: string, project: string) {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}-${project}.png`, fullPage: true });
}

test("invite a supplier, run a tender to the award, and open the shop draft", async ({ page, request }, info) => {
  await connect(request);
  const lowest = (await (await request.get(`${API}/forecast`)).json()).summary.lowest_balance_cents;

  // J2: suppliers not on Jinius, each with a ready-made invitation (their own tab on Offers)
  await page.goto("/offers#jinius-suppliers");
  const invites = page.locator("#jinius-suppliers");
  await expect(invites.getByRole("heading", { level: 2, name: "Suppliers not on Jinius" })).toBeVisible({ timeout: 15_000 });
  await expect(invites.getByText("Jinius (mock until the API is shared)")).toBeVisible();
  const dairy = invites.getByRole("listitem").filter({ has: page.getByRole("heading", { name: "Invite Troodos Dairy Co-op to Jinius" }) });
  await dairy.getByText("Read the invitation").click();
  await expect(dairy.getByText("To: office@troodos-dairy.example")).toBeVisible();
  await expect(dairy.getByText(/now sends and receives invoices on Jinius/)).toBeVisible();
  await dairy.getByRole("button", { name: "Send invitation" }).click();
  await expect(dairy.getByRole("status")).toContainText("Invited");
  await shot(page, "j2-invite", info.project.name);

  // J3: a quote request opens a Jinius tender; replies arrive; Pyxis recommends; award
  await page.getByRole("tab", { name: "Ways to save" }).click();
  const card = () => page.getByRole("listitem").filter({ has: page.getByRole("heading", { name: "Switch flour T55 to Akamas Mills", exact: true }) });
  await card().getByRole("button", { name: "Ask for prices" }).click();
  await card().getByRole("dialog").getByRole("button", { name: "Yes, do it" }).click();
  const tender = card().getByTestId("jinius-tender");
  await expect(tender).toContainText("Jinius tender TND-0001", { timeout: 15_000 });
  await expect(tender).toContainText("Sent to 3 suppliers on Jinius Tenders");
  await expect(tender).toContainText("Waiting for replies");
  await tender.getByRole("button", { name: "Simulate replies (demo)" }).click();
  await expect(tender).toContainText("3 replies received");
  await expect(tender).toContainText("Pyxis recommends Akamas Mills");
  await expect(tender).toContainText("Mesaoria Grain Co quoted less");
  await expect(tender.getByText("Not the same", { exact: true })).toBeVisible();
  await shot(page, "j3-replies", info.project.name);
  await tender.getByRole("button", { name: "Award Akamas Mills" }).click();
  await tender.getByRole("button", { name: "Award", exact: true }).click();
  await expect(tender).toContainText("Awarded to Akamas Mills");
  await axe(page);
  await noOverflow(page);
  await shot(page, "j3-awarded", info.project.name);

  // J4: the growth plan's Marketplace lever creates the shop draft (Financing → Grow)
  await page.goto("/financing#grow");
  const cta = page.getByTestId("jinius-shop-cta");
  await cta.getByRole("button", { name: "Create my shop draft" }).click();
  await cta.getByRole("button", { name: "Create draft" }).click();
  await expect(cta.getByRole("status")).toContainText("Your shop draft is ready");
  await cta.getByRole("link", { name: "View shop preview" }).click();
  await expect(page).toHaveURL(/\/jinius#shop$/);
  const preview = page.getByTestId("jinius-shop-preview");
  await expect(preview).toContainText("Jinius Marketplace (mock)", { timeout: 15_000 });
  await expect(preview).toContainText("Christmas box");
  await expect(preview).toContainText("Office catering tray");
  await expect(preview).toContainText("Draft, waiting for review");

  // J5: the "Through Jinius" panel (invoices and public-sector customers have their own tab)
  await expect(page.getByRole("heading", { level: 1, name: "Through Jinius" })).toBeVisible();
  await page.getByRole("tab", { name: "Invoices" }).click();
  await expect(page.getByRole("heading", { level: 2, name: "Public-sector customers" })).toBeVisible();
  await expect(page.getByText("Strovolos Primary Canteen").first()).toBeVisible();
  await expect(page.getByText(/prioritised for payment within 20 days/)).toBeVisible();
  await page.waitForLoadState("networkidle");
  await axe(page);
  await noOverflow(page);
  await shot(page, "j5-panel", info.project.name);

  // None of it touches the forecast.
  expect((await (await request.get(`${API}/forecast`)).json()).summary.lowest_balance_cents).toBe(lowest);
});

test("the Jinius panel in Greek, reached from the navigation", async ({ page, request }, info) => {
  await connect(request);
  await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  await page.goto("/");
  if (info.project.name === "mobile") await page.getByRole("button", { name: "Μενού" }).click();
  const nav = page.getByRole("navigation", { name: "Κύρια" });
  const link = nav.getByRole("link", { name: "Μέσω Jinius", exact: true });
  // Jinius sits under "More" in the navigation.
  if (!(await link.isVisible())) await nav.getByRole("button", { name: "Περισσότερα" }).click();
  await link.click();
  await expect(page).toHaveURL(/\/jinius$/);
  await expect(page.getByRole("heading", { level: 1, name: "Μέσω Jinius" })).toBeVisible();
  await expect(page.getByText("Jinius (προσομοίωση μέχρι να διατεθεί το API)").first()).toBeVisible({ timeout: 15_000 });
  await page.getByRole("tab", { name: "Προμηθευτές" }).click();
  await expect(page.getByRole("heading", { level: 2, name: "Προμηθευτές εκτός Jinius" })).toBeVisible();
  await page.waitForLoadState("networkidle");
  await axe(page);
  await noOverflow(page);
  await shot(page, "j5-panel-el", info.project.name);
});

test("the assistant invites a supplier after a tap", async ({ page, request }, info) => {
  await connect(request);
  await page.goto("/cashflow");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("short on", { timeout: 15_000 });
  if (info.project.name === "mobile") await page.getByRole("button", { name: "Ask Pyxis" }).click();
  else await page.getByRole("banner").getByRole("button", { name: "Ask Pyxis" }).click();
  const panel = page.getByRole("dialog", { name: "Pyxis assistant" });
  await panel.getByRole("textbox").fill("Invite my suppliers to Jinius");
  await panel.getByRole("button", { name: "Send" }).click();
  await expect(panel.getByText(/not on Jinius yet: Troodos Dairy Co-op, Kition Oven Services/)).toBeVisible({ timeout: 15_000 });
  await panel.getByRole("button", { name: "Invite Kition Oven Services to Jinius" }).click();
  await panel.getByRole("button", { name: "Yes, do it" }).click();
  await expect(panel.getByRole("status").filter({ hasText: "Invitation sent" })).toBeVisible();
  await shot(page, "assistant-invite", info.project.name);
  const suppliers = await (await request.get(`${API}/jinius/suppliers`)).json();
  expect(suppliers.items.find((s: { supplier_id: string }) => s.supplier_id === "SUP-OVEN").status).toBe("invited");
});
