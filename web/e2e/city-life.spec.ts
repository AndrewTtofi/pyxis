import { expect, test } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

// Smart Nicosia everywhere: inside the business (Home line, chart bands, stock and staff tips) and for a
// resident (the "Your city" tab on the personal home and /personal/city).
async function connect(request: import("@playwright/test").APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
}

test("the city shows up where the owner already looks", async ({ page, request }) => {
  await connect(request);
  await page.goto("/");
  await page.getByRole("tab", { name: "Nicosia", exact: true }).click({ timeout: 20_000 });
  const line = page.getByTestId("home-city-line");
  await expect(line).toContainText("Christmas market in Eleftheria Square");
  await expect(line).toContainText("order 20% more flour and butter");
  await expect(line.getByRole("link", { name: "See the city" })).toHaveAttribute("href", "/city");

  // The note under the chart is for wider screens; phones keep the bands and the Nicosia tab.
  if (test.info().project.name !== "mobile") {
    await page.goto("/cashflow");
    const note = page.getByTestId("forecast-city-note");
    await expect(note).toContainText("Nicosia events move your sales");
    await expect(note).toContainText("+18%");
    await expect(note.getByRole("link", { name: "3 more on Smart Nicosia" })).toHaveAttribute("href", "/city");
  }

  await page.goto("/inventory");
  await page.getByTestId("inventory-city-more").locator("summary").click({ timeout: 20_000 });
  const stock = page.getByTestId("inventory-city-tips");
  await expect(stock).toContainText("order about 20% more flour and butter");
  await stock.getByRole("button", { name: /Show \d+ more/ }).click();
  await expect(stock).toContainText("ask suppliers to come before 7");

  await page.goto("/staff");
  await expect(page.getByTestId("staff-city-tips")).toContainText("add one shift on Saturdays");
});

test("a resident gets a city tab at home and a city page that saves money", async ({ page, request }) => {
  await connect(request);
  await page.goto("/personal");
  await page.getByRole("tablist").getByRole("tab", { name: "Your city", exact: true }).click();
  const tab = page.getByTestId("p-home-city");
  await expect(tab).toContainText(/Your city could save you about €\d+ a month/);
  await expect(tab.getByTestId("city-card-fees")).toContainText("€185");
  await tab.getByRole("link", { name: "See all of your city" }).click();
  await expect(page).toHaveURL(/\/personal\/city$/);
  await expect(page.getByRole("heading", { level: 1, name: "Your city" })).toBeVisible();

  // Order from a local Nicosia shop on Jinius, after "Do this now?"
  await page.getByRole("tablist").getByRole("tab", { name: "Local shops", exact: true }).click();
  await page.getByRole("button", { name: "Order from Laiki Geitonia Grocer" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Yes, do it" }).click();
  await expect(page.getByTestId("local-local-laiki-grocer")).toContainText(/Ordered · ref JM-/);
  const audit: { action: string }[] = await (await request.get(`${API}/audit`)).json();
  expect(audit.some((a) => a.action === "city.local.order")).toBe(true);

  // This weekend, from the Municipality's real events feed
  await page.getByRole("tablist").getByRole("tab", { name: "This weekend", exact: true }).click();
  await expect(page.getByText("Christmas Village opens in Eleftheria Square")).toBeVisible();
  await expect(page.getByText("Free").first()).toBeVisible();
  await axe(page);
  await noOverflow(page);
});

for (const lang of ["en", "el"]) {
  test(`resident city page is accessible in every tab (${lang})`, async ({ page, request }) => {
    await connect(request);
    await page.addInitScript((l) => localStorage.setItem("pyxis.lang", l), lang);
    await page.goto("/personal/city");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    const tabs = page.getByRole("tablist").getByRole("tab");
    await expect(tabs).toHaveCount(5);
    for (let i = 0; i < 5; i++) {
      await tabs.nth(i).click();
      await page.waitForLoadState("networkidle");
      await axe(page);
      await noOverflow(page);
    }
  });
}
