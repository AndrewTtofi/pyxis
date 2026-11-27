import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

// /cashflow: the headline and chart on top, then tabs (Plan, Grow, Expected payments, Activity) so the page stays short.
const API = process.env.E2E_API_URL ?? "http://localhost:8000";

async function connect(request: APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
  await request.post(`${API}/agents/run`);
}

const TABS = {
  // Phones show the short "Payments"; wider screens "Expected payments".
  en: { plan: "Plan", grow: "Grow", payments: "(Expected p|P)ayments", activity: "Activity" },
  el: { plan: "Πλάνο", grow: "Ανάπτυξη", payments: "(Αναμενόμενες π|Π)ληρωμές", activity: "Ιστορικό" },
};

const PAYMENTS = "(Expected p|P)ayments";
const tab = (page: Page, name: string) => page.getByRole("tablist").getByRole("tab", { name: new RegExp(`^${name}`) });

test.beforeEach(async ({ request }) => {
  await connect(request);
});

test.afterAll(async ({ request }) => {
  await request.post(`${API}/demo/reset`);
});

test("the tabs work with the keyboard and keep the active tab in the URL", async ({ page }) => {
  await page.goto("/cashflow");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("short on", { timeout: 15_000 });
  await expect(page.getByRole("tablist", { name: "Cash-flow sections" })).toBeVisible();

  // Plan is the default: the agents' plan and "Approve all" need no extra click.
  await expect(tab(page, "Plan")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("button", { name: /Approve all/ })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("tab")).toHaveCount(4);
  // Only the selected tab is in the tab order.
  await expect(page.locator("[role=tab][tabindex='0']")).toHaveCount(1);

  await tab(page, "Plan").focus();
  await page.keyboard.press("ArrowRight");
  await expect(tab(page, "Grow")).toBeFocused();
  await expect(tab(page, "Grow")).toHaveAttribute("aria-selected", "true");
  await expect(page).toHaveURL(/\/cashflow#grow$/);
  await page.keyboard.press("ArrowRight");
  await expect(tab(page, PAYMENTS)).toBeFocused();
  await expect(page).toHaveURL(/\/cashflow#payments$/);
  const payments = page.getByRole("tabpanel", { name: /payments/i });
  await expect(payments.getByRole("heading", { name: "Every expected payment" })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("tabpanel", { name: /^Plan/ })).toBeHidden();

  await page.keyboard.press("End");
  await expect(tab(page, "Activity")).toBeFocused();
  await expect(page).toHaveURL(/#activity$/);
  await page.keyboard.press("ArrowRight"); // wraps around
  await expect(tab(page, "Plan")).toBeFocused();
  await expect(page).toHaveURL(/\/cashflow$/);
  await page.keyboard.press("ArrowLeft"); // and back
  await expect(tab(page, "Activity")).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("Home");
  await expect(tab(page, "Plan")).toHaveAttribute("aria-selected", "true");

  // The what-ifs are a secondary "Test a scenario" disclosure on the payments tab; a half-typed one survives
  // a trip to another tab.
  await tab(page, PAYMENTS).click();
  await payments.getByText("Test a scenario").click();
  await payments.getByLabel("What is it?").fill("New deck oven");
  await tab(page, "Plan").click();
  await tab(page, PAYMENTS).click();
  await expect(payments.getByLabel("What is it?")).toHaveValue("New deck oven");
});

test("deep links open a tab: #activity, ?tab=whatifs, #grow, and an alert's link back to the plan", async ({ page }) => {
  await page.goto("/cashflow#activity");
  await expect(tab(page, "Activity")).toHaveAttribute("aria-selected", "true", { timeout: 15_000 });
  const activity = page.getByRole("tabpanel", { name: "Activity" });
  await expect(activity.getByRole("heading", { name: "Activity", exact: true })).toBeVisible({ timeout: 15_000 });
  await expect(activity.getByRole("heading", { name: "Recent transactions" })).toBeVisible();
  // The tabs are scrolled into view, so the opened tab is on screen.
  await expect(page.getByRole("tablist")).toBeInViewport();
  // Feeds load more instead of growing the page.
  await expect(activity.getByText(/Showing \d+ of \d+/).first()).toBeVisible({ timeout: 15_000 });

  // An alert pointing at /cashflow#plan switches back to the plan on this same page.
  await page.getByRole("button", { name: /^Alerts/ }).click();
  await page.locator('[data-testid="alert-item"][href="/cashflow#plan"]').first().click();
  await expect(tab(page, "Plan")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("button", { name: /Approve all/ })).toBeVisible();

  // Old what-if links open the payments tab with "Test a scenario" open.
  await page.goto("/cashflow?tab=whatifs");
  await expect(tab(page, PAYMENTS)).toHaveAttribute("aria-selected", "true", { timeout: 15_000 });
  await expect(page.getByRole("heading", { name: "Add a scenario" })).toBeVisible({ timeout: 15_000 });

  await page.goto("/cashflow#grow");
  const grow = page.getByRole("tabpanel", { name: "Grow" });
  await expect(grow.getByTestId("growth-headline")).toContainText("The oven pays for itself", { timeout: 15_000 });
  await expect(grow.getByRole("link", { name: /See the full plan/ })).toHaveAttribute("href", "/financing#grow");
});

// Every tab is accessible, doesn't overflow and stays short: a panel fits in about 1.5 screens on a desktop,
// and the whole page in about 2.5 screens on a phone (EN on desktop, EL on a phone).
test("every tab is accessible and fits the height budget", async ({ page }, info) => {
  const mobile = info.project.name === "mobile";
  const lang = mobile ? "el" : "en";
  await page.addInitScript((l) => localStorage.setItem("pyxis.lang", l), lang);
  // The budget's reference screens: a 1440×900 laptop and a 390×844 phone.
  await page.setViewportSize(mobile ? { width: 390, height: 844 } : { width: 1440, height: 900 });
  await page.goto("/cashflow");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("button", { name: /Approve all|Έγκριση όλων/ })).toBeVisible({ timeout: 15_000 });

  const vh = page.viewportSize()!.height;
  for (const name of Object.values(TABS[lang])) {
    await tab(page, name).click();
    const panel = page.getByRole("tabpanel", { name: new RegExp(`^${name}`) });
    await expect(panel).toBeVisible();
    await page.waitForLoadState("networkidle");
    await expect(panel.locator("[aria-busy=true]")).toHaveCount(0);
    await noOverflow(page);
    await axe(page);
    const panelHeight = (await panel.boundingBox())!.height;
    const pageHeight = await page.evaluate(() => document.documentElement.scrollHeight);
    // The growth plan is a form with three levers; on a phone it gets a looser budget than the other tabs.
    const grow = name === TABS[lang].grow;
    if (mobile) expect(pageHeight, `${name}: page height`).toBeLessThan(vh * (grow ? 4 : 2.6));
    else expect(panelHeight, `${name}: panel height`).toBeLessThan(vh * 1.5);
  }
});
