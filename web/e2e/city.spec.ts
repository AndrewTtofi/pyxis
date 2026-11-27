import { expect, test } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

// Smart Nicosia: the city signal made visible, for the shop and for Nicosia Municipality.
async function connect(request: import("@playwright/test").APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
}

test("asks to connect the bank first", async ({ page, request }) => {
  await request.post(`${API}/demo/reset`);
  await page.goto("/city");
  await expect(page.getByRole("link", { name: "Go to overview" })).toBeVisible();
});

test("shows the street, the footfall chart, events in euros and the municipality view", async ({ page, request }) => {
  await connect(request);
  const overview = await (await request.get(`${API}/city/overview?lang=en`)).json();
  const xmas = overview.events.find((e: { id: string }) => e.id === "xmas-market-2026");

  await page.goto("/city");
  await expect(page.getByRole("heading", { level: 1, name: "Smart Nicosia" })).toBeVisible();
  await expect(page.getByText("Data: Nicosia Municipality (sample)")).toBeVisible();
  await expect(page.getByText(/Onasagorou Street/).first()).toBeVisible();
  await expect(page.getByText(/City events add about €[\d,]+ to your expected sales/)).toBeVisible();

  // The chart, and its table alternative.
  await expect(page.getByRole("img", { name: /Weekly footfall index/ })).toBeVisible();
  await page.getByRole("button", { name: "Show as table" }).click();
  await expect(page.getByRole("region", { name: "Weekly footfall and expected sales" })).toBeVisible();

  // Events with the same euro effect as the forecast uses; +18% for the Christmas market.
  const euros = `+€${Math.round(xmas.effect_cents / 100).toLocaleString("en")}`;
  const xmasRow = page.getByRole("listitem").filter({ hasText: "Christmas market in Eleftheria Square" }).filter({ hasText: "Footfall 130" });
  await expect(xmasRow).toContainText("+18% sales");
  await expect(xmasRow).toContainText(euros);
  await expect(page.getByRole("listitem").filter({ hasText: "Roadworks on Onasagorou St" }).filter({ hasText: "Footfall 88" })).toContainText("−7% sales");

  // Suggestions tied to Bank of Cyprus and Jinius, with links.
  await expect(page.getByRole("link", { name: "See your cash flow" })).toHaveAttribute("href", "/cashflow");
  await expect(page.getByRole("link", { name: "See suppliers & offers" })).toHaveAttribute("href", "/offers");
  await expect(page.getByRole("link", { name: "See financing" })).toHaveAttribute("href", "/financing");
  await expect(page.getByText("Jinius", { exact: true }).first()).toBeVisible();

  // For Nicosia Municipality: aggregated, k-anonymous street view.
  await expect(page.getByText("For Nicosia Municipality")).toBeVisible();
  const heat = page.getByRole("region", { name: /Heat table/ });
  await expect(heat.getByRole("rowheader", { name: /Onasagorou Street/ })).toContainText("Your street");
  await expect(heat).not.toContainText("Arsinois");
  await expect(page.getByText("1 street with fewer than 5 businesses is left out of every figure.")).toBeVisible();
  await expect(page.getByText(/Move the works to March/)).toBeVisible();

  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);

  // The suggestion link goes to the cash-flow page.
  await page.getByRole("link", { name: "See your cash flow" }).click();
  await expect(page).toHaveURL(/\/cashflow$/);
});

test("works in Greek", async ({ page, request }) => {
  await connect(request);
  await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  await page.goto("/city");
  await expect(page.getByRole("heading", { level: 1, name: "Έξυπνη Λευκωσία" })).toBeVisible();
  await expect(page.getByText("Δεδομένα: Δήμος Λευκωσίας (δείγμα)")).toBeVisible();
  await expect(page.getByText("Για τον Δήμο Λευκωσίας")).toBeVisible();
  await expect(page.getByText(/Χριστουγεννιάτικη αγορά/).first()).toBeVisible();
  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);
});
