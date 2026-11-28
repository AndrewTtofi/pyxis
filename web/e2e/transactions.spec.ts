import { expect, test, type APIRequestContext } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

// All transactions (/transactions, /personal/transactions): reached from Activity, filter by type, search, sort,
// page through, change a category (one, or always for that counterparty), undo.
const API = process.env.E2E_API_URL ?? "http://localhost:8000";

async function connect(request: APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
}

test.beforeEach(async ({ request }) => {
  await connect(request);
});

test.afterAll(async ({ request }) => {
  await request.post(`${API}/demo/reset`);
});

const rows = (page: import("@playwright/test").Page) => page.getByRole("list", { name: "Transactions" }).getByRole("listitem");

test("from Activity to all transactions: filter, search, sort and page", async ({ page }, info) => {
  const size = info.project.name === "mobile" ? 8 : 10;
  await page.goto("/cashflow#activity");
  await page.getByRole("link", { name: /See all transactions/ }).click();
  await expect(page).toHaveURL(/\/transactions$/);
  await expect(page.getByRole("heading", { level: 1, name: "All transactions" })).toBeVisible();
  await expect(rows(page)).toHaveCount(size);

  // Type chips.
  const chips = page.getByRole("group", { name: "Show" });
  await chips.getByRole("button", { name: /^Salaries and staff/ }).click();
  await expect(page).toHaveURL(/type=payroll/);
  await expect(rows(page).first()).toContainText(/Payroll|Social insurance/);
  await expect(chips.getByRole("button", { name: /^Salaries and staff/ })).toHaveAttribute("aria-pressed", "true");
  await chips.getByRole("button", { name: /^Expenses/ }).click();
  await expect(rows(page).first()).toContainText(/[-−]€/);

  // Search, then sort by size.
  await chips.getByRole("button", { name: "Everything" }).click();
  await page.getByLabel("Search by name").fill("troodos");
  await expect(rows(page).first()).toContainText("Troodos Dairy Co-op");
  await page.getByLabel("Sort by").selectOption("amount-desc");
  await expect(page).toHaveURL(/sort=amount/);
  await expect(page.getByText(/^\d+ transactions$/)).toBeVisible();

  // Pages.
  await page.getByLabel("Search by name").fill("");
  await expect(page.getByRole("navigation", { name: "Pagination" })).toBeVisible();
  await page.getByRole("button", { name: "Page 2" }).click();
  await expect(page.getByText(new RegExp(`^${size + 1}–${size * 2} of \\d+`))).toBeVisible();

  await noOverflow(page);
  await axe(page);
});

test("change a category, always for that counterparty, then undo", async ({ page }) => {
  await page.goto("/transactions?q=lemesos");
  await expect(rows(page).first()).toContainText("Lemesos Packaging");
  const count = await rows(page).count();
  expect(count).toBeGreaterThan(1);

  await rows(page).first().getByRole("button", { name: /Change category for Lemesos Packaging Ltd/ }).click();
  await page.getByLabel("New category").selectOption({ label: "Card payments" });
  await page.getByRole("checkbox", { name: /Always for Lemesos Packaging Ltd/ }).check();
  await axe(page);
  await page.getByRole("button", { name: "Save" }).click();

  await expect(page.getByRole("status")).toContainText("is now Card payments");
  await expect(rows(page).filter({ hasText: "Always for Lemesos Packaging Ltd" })).toHaveCount(count);
  await expect(rows(page).first()).toContainText("Card payments");

  await page.getByRole("status").getByRole("button", { name: "Undo" }).click();
  await expect(page.getByRole("status")).toContainText("Undone");
  await expect(rows(page).filter({ hasText: "Changed by you" })).toHaveCount(0);
  await expect(rows(page).filter({ hasText: "Always for" })).toHaveCount(0);
  await expect(rows(page).first()).toContainText("Suppliers");
});

test("personal: All payments links to the full list, in Greek too", async ({ page }, info) => {
  await page.goto("/personal/spending#list");
  await page.getByRole("link", { name: "See all transactions" }).click();
  await expect(page).toHaveURL(/\/personal\/transactions$/);
  await expect(page.getByRole("heading", { level: 1, name: "All transactions" })).toBeVisible();
  const chips = page.getByRole("group", { name: "Show" });
  await chips.getByRole("button", { name: /^Day-to-day spending/ }).click();
  await expect(rows(page)).toHaveCount(info.project.name === "mobile" ? 8 : 10);

  await rows(page).first().getByRole("button", { name: /Change category/ }).click();
  await page.getByLabel("New category").selectOption({ label: "Eating out" });
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Changed by you").first()).toBeVisible();

  await page.evaluate(() => localStorage.setItem("pyxis.lang", "el"));
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Όλες οι κινήσεις" })).toBeVisible();
  await expect(page.getByText("Το αλλάξατε εσείς").first()).toBeVisible();
  await noOverflow(page);
  await axe(page);
});
