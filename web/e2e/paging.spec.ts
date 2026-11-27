import { expect, test } from "@playwright/test";

import { axe } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

// Long lists don't make long pages: cards and feeds load more, tables paginate.
test.beforeEach(async ({ request }) => {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
  await request.post(`${API}/agents/run`);
});

test("offers show a few swaps, then load more and move focus to the first new one", async ({ page }) => {
  await page.goto("/offers");
  const group = page.locator("section", { has: page.getByRole("heading", { name: /Ready to request/ }) });
  const cards = group.getByRole("listitem").filter({ has: page.getByRole("heading", { level: 3 }) });
  await expect(cards).toHaveCount(3, { timeout: 15_000 });
  await expect(group.getByText(/Showing 3 of \d+/)).toBeVisible();
  await group.getByRole("button", { name: /Show \d+ more/ }).click();
  await expect(cards).not.toHaveCount(3);
  await expect(cards.nth(3)).toBeFocused();
  await axe(page);
});

test("cash-flow events are paginated", async ({ page }, info) => {
  // The expected payments live on the cash-flow page's "Payments" tab.
  await page.goto("/cashflow#payments");
  await expect(page.getByRole("tab", { name: "Payments" })).toHaveAttribute("aria-selected", "true");
  const nav = page.getByRole("tabpanel", { name: "Payments" }).getByRole("navigation", { name: "Pagination" });
  await expect(nav).toBeVisible({ timeout: 15_000 });
  await expect(nav.getByRole("button", { name: "Page 1", exact: true })).toHaveAttribute("aria-current", "page");
  await expect(nav.getByRole("button", { name: "Previous page" })).toBeDisabled();
  await nav.getByRole("button", { name: "Page 2", exact: true }).click();
  await expect(nav.getByRole("button", { name: "Page 2", exact: true })).toHaveAttribute("aria-current", "page");
  // 10 rows a page on a desktop, 5 on a phone.
  await expect(nav).toContainText(info.project.name === "mobile" ? /6–10 of \d+/ : /11–20 of \d+/);
  await axe(page);
});

test("load more works in Greek", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  await page.goto("/offers");
  await expect(page.getByText(/Εμφανίζονται 3 από \d+/).first()).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("button", { name: /Εμφάνιση \d+ ακόμη/ }).first()).toBeVisible();
});
