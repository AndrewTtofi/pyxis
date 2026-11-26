import { expect, test } from "@playwright/test";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

// The 3-minute demo from CONCEPT.md, end to end. This must always pass.
test.beforeEach(async ({ request }) => {
  await request.post(`${API}/demo/reset`);
});

test("Maria connects, sees the February gap, approves the plan and gets financing", async ({ page }) => {
  await page.goto("/");

  // 1. Connect Bank of Cyprus
  await page.getByRole("button", { name: "Connect Bank of Cyprus" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("short on", { timeout: 15_000 });

  // 2. The forecast shows a red dip in February
  const headline = page.getByRole("heading", { level: 1 });
  await expect(headline).toContainText("February");
  await expect(page.getByText("Overdue from customers")).toBeVisible();

  // 3. Agents propose; Maria approves everything
  await expect(page.getByRole("heading", { name: /Chase .* for/ }).first()).toBeVisible();
  await page.getByRole("button", { name: /Approve all/ }).click();

  // 4. The dip shrinks but remains; the financing offer appears; one tap to apply
  const apply = page.getByRole("button", { name: "Apply in one tap" });
  await expect(apply).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("Without the plan").first()).toBeVisible();
  await apply.click();

  // 5. Gap closed
  await expect(page.getByText(/Approved\. .* will be paid into your account/)).toBeVisible({ timeout: 15_000 });
  await expect(headline).toContainText("stays above zero");
});

test("the dashboard works in Greek", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("tameio.lang", "el"));
  await page.goto("/");
  await page.getByRole("button", { name: "Σύνδεση με Τράπεζα Κύπρου" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Θα σας λείψουν", { timeout: 15_000 });
  await expect(page.getByRole("heading", { name: "Το πλάνο του Tameio" })).toBeVisible();
});
