import path from "node:path";

import { expect, test } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const SAMPLES = path.resolve(__dirname, "../../docs/samples");

// Upload a Bank of Cyprus 1bank export and see your own numbers; then delete it (back to demo data).
test.beforeEach(async ({ request }) => {
  await request.post(`${API}/demo/reset`);
});
test.afterAll(async ({ request }) => {
  await request.post(`${API}/demo/reset`);
});

test("a household statement becomes the personal overview, then goes away", async ({ page }) => {
  await page.goto("/import");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Bank of Cyprus statement");
  await page.getByRole("radio", { name: /My personal money/ }).check();
  await page.getByTestId("import-file").setInputFiles(path.join(SAMPLES, "boc-household-el.csv"));

  // The preview: Greek headers matched, decimal comma read, real rows shown
  await expect(page.getByRole("heading", { name: "Check what Pyxis read" })).toBeVisible();
  await expect(page.getByRole("combobox", { name: /^Money out/ })).toHaveValue("Χρέωση");
  await expect(page.getByRole("combobox", { name: /^Balance/ })).toHaveValue("Υπόλοιπο");
  await expect(page.getByRole("cell", { name: "Wolt" }).first()).toBeVisible();
  await expect(page.getByText("Balance today, from the file: €4,861.28")).toBeVisible();
  await noOverflow(page);
  await axe(page);

  await page.getByRole("button", { name: /^Import \d+ transactions$/ }).click();
  await expect(page).toHaveURL(/\/personal$/, { timeout: 15_000 });

  // Real numbers, not the demo person
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("heading", { level: 1 })).not.toContainText("Maria");
  // The balance lives on the "Your numbers" tab of the personal home.
  await page.getByRole("tab", { name: "Your numbers" }).click();
  await expect(page.getByText("€4,861.28").first()).toBeVisible();
  await expect(page.getByText(/From your statement, up to/)).toBeVisible();

  // Delete it: back to demo data
  await page.goto("/import");
  const personal = page.getByTestId("import-status-personal");
  await expect(personal).toContainText("Your statement");
  await personal.getByRole("button", { name: "Delete my imported data" }).click();
  await personal.getByRole("button", { name: "Back to demo data" }).click();
  await expect(personal).toContainText("Deleted. Back to demo data.");
  const status = await (await page.request.get(`${API}/import/status`)).json();
  expect(status.personal.source).toBe("demo");
});

test("a café statement drives the business forecast with no demo invoices", async ({ page, request }) => {
  await page.goto("/import");
  await page.getByTestId("import-file").setInputFiles(path.join(SAMPLES, "boc-cafe-en.csv"));
  await expect(page.getByRole("heading", { name: "Check what Pyxis read" })).toBeVisible();
  await expect(page.getByText("Jcc Payment Systems Settlement").first()).toBeVisible();
  await page.getByRole("button", { name: /^Import \d+ transactions$/ }).click();
  await expect(page).toHaveURL(/\/$/, { timeout: 15_000 });
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible({ timeout: 15_000 });

  const fc = await (await request.get(`${API}/forecast`)).json();
  expect(fc.summary.opening_balance_cents).toBe(2389485);
  expect(fc.summary.at_risk_cents).toBe(0);
});

test("the import page in Greek on a phone width has no overflow", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  await page.goto("/import");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Τράπεζα Κύπρου");
  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);
});
