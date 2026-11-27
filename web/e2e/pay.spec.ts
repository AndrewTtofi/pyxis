import { expect, test } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

// C1/C2: a collection reminder carries a pay link to the mock JCC gateway's test page; paying there
// marks the invoice paid. The counter QR opens the same page with an amount field.
async function connect(request: import("@playwright/test").APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
  await request.post(`${API}/agents/run`);
}

test.afterAll(async ({ request }) => {
  await request.post(`${API}/demo/reset`);
});

test("a reminder's pay link takes a test card payment and the invoice shows paid", async ({ page, request }) => {
  await connect(request);

  // The Collections agent's reminder to the hotel carries the pay link
  await page.goto("/agents#reminders");
  const card = page.getByRole("listitem", { name: /Ledra Avenue Hotel/ });
  const link = card.getByTestId("pay-link");
  await expect(link).toBeVisible({ timeout: 15_000 });
  const href = await link.getAttribute("href");
  expect(href).toMatch(/\/pay\/[0-9a-f-]{36}\?lang=en$/);

  // The mock payment page: merchant, invoice, amount, and the test banner
  await page.goto(new URL(href!).pathname + new URL(href!).search);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Pay Maria's Bakery");
  await expect(page.getByText("Test payment — mock gateway, no real money")).toBeVisible();
  await expect(page.getByTestId("pay-amount")).toContainText("1,920.00");
  await axe(page);
  await noOverflow(page);

  await page.getByRole("button", { name: "Pay with card (test)" }).click();
  await expect(page.getByText("Paid. Thank you!")).toBeVisible();
  await expect(page.getByRole("button", { name: "Pay with card (test)" })).toHaveCount(0);
  await axe(page);

  // The business sees it: paid in the card payments list, no longer overdue, and an alert
  await page.goto("/invoices#get-paid");
  const payments = page.getByTestId("jcc-orders");
  await expect(payments.getByRole("listitem").filter({ hasText: "Ledra Avenue Hotel" })).toContainText("Paid", { timeout: 15_000 });
  await expect(page.getByText(/received by card/)).toBeVisible();
  const alerts = await (await request.get(`${API}/alerts`)).json();
  expect(alerts.alerts.some((a: { kind: string }) => a.kind === "payment")).toBe(true);
});

test("the pay page in Greek, and the counter QR with an amount field", async ({ page, request }) => {
  await connect(request);
  const proposals = await (await request.get(`${API}/proposals`)).json();
  const cafe = proposals.find((p: { kind: string; payload: { customer: string } }) => p.kind === "collections.reminder" && p.payload.customer.includes("Café"));
  const cafeLink = new URL(cafe.payload.pay_link);
  expect(cafeLink.searchParams.get("lang")).toBe("el");

  await page.goto(cafeLink.pathname + cafeLink.search);
  await expect(page.getByText("Δοκιμαστική πληρωμή — εικονική πύλη, χωρίς πραγματικά χρήματα")).toBeVisible();
  await expect(page.getByRole("button", { name: "Πληρωμή με κάρτα (δοκιμή)" })).toBeVisible();
  await axe(page);
  await noOverflow(page);
  await page.getByRole("button", { name: "Αλλαγή γλώσσας στα Αγγλικά" }).click();

  // Show my payment QR on Invoices & bills
  await page.goto("/invoices#get-paid");
  await page.getByRole("button", { name: "Show my payment QR" }).click();
  await expect(page.getByRole("img", { name: "QR code that opens your payment page" })).toBeVisible();
  await axe(page);
  const counterHref = await page.getByRole("link", { name: "Open the payment page" }).getAttribute("href");

  await page.goto(new URL(counterHref!).pathname);
  await page.getByRole("button", { name: "Google Pay (test)" }).click();
  await expect(page.getByText(/Enter an amount/)).toBeVisible();
  await page.getByLabel("Amount to pay (€)").fill("36,50");
  await page.getByRole("button", { name: "Google Pay (test)" }).click();
  await expect(page.getByText("Paid. Thank you!")).toBeVisible();
  await expect(page.getByText(/€36\.50 to Maria's Bakery by Google Pay/)).toBeVisible();
});
