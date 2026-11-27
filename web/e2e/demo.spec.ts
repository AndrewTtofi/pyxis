import { expect, test } from "@playwright/test";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

// The 3-minute demo from CONCEPT.md, end to end. This must always pass.
test.beforeEach(async ({ request }) => {
  await request.post(`${API}/demo/reset`);
});

test("Maria connects, sees the February gap, approves the plan, gets financing and applies to grow", async ({ page }) => {
  await page.goto("/");

  // 1. Connect Bank of Cyprus
  await page.getByRole("button", { name: "Connect Bank of Cyprus" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("short on", { timeout: 15_000 });

  // 2. The forecast shows a red dip in February
  const headline = page.getByRole("heading", { level: 1 });
  await expect(headline).toContainText("February");
  // Why: growth, not decline (busy December, capacity-bound weekends, flour order + VAT first)
  await expect(page.getByTestId("why-dip")).toContainText("growth, not decline");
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

  // 6. Now grow: the chart switches to 12 months, the growth package the bank funds is one tap away
  await expect(page.getByRole("button", { name: "Next 12 months" })).toHaveAttribute("aria-pressed", "true", { timeout: 15_000 });
  await expect(page.getByTestId("growth-path-chart")).toBeVisible();
  const legend = page.getByTestId("growth-path-legend");
  await expect(legend).toContainText("With the growth package (if you apply)");
  const grow = page.getByTestId("now-grow");
  await expect(grow.getByRole("heading", { name: "Bank of Cyprus growth package" })).toBeVisible();
  await expect(grow).toContainText("more cash in year 1");
  await grow.getByRole("button", { name: "Apply for the growth package" }).click();
  await grow.getByRole("button", { name: "Send the application" }).click();
  await expect(grow.getByTestId("now-grow-sent")).toContainText("Application sent", { timeout: 15_000 });

  // 7. The growth line is now solid and the win-win shows who gains
  await expect(legend).toContainText("With the growth package");
  await expect(legend).not.toContainText("if you apply");
  const winWin = page.getByTestId("win-win-strip");
  for (const who of ["For you", "For Bank of Cyprus", "For Jinius"]) {
    await expect(winWin.getByRole("heading", { name: who })).toBeVisible();
  }
  await expect(headline).toContainText("stays above zero");
});

test("the dashboard works in Greek", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  await page.goto("/");
  await page.getByRole("button", { name: "Σύνδεση με Τράπεζα Κύπρου" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Θα σας λείψουν", { timeout: 15_000 });
  await expect(page.getByRole("heading", { name: "Το πλάνο της Pyxis" })).toBeVisible();
});
