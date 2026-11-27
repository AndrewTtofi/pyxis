import { expect, test } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

// Smart Nicosia: the city signal made visible, for the shop and for Nicosia Municipality.
// One thing per tab: your street, events, today, what you owe, for the city, roadworks.
const tab = (page: import("@playwright/test").Page, name: string) => page.getByRole("tablist").getByRole("tab", { name, exact: true }).click();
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
  await expect(page.getByRole("link", { name: "Go to Home" })).toBeVisible();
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

  // Suggestions tied to Bank of Cyprus and Jinius, with links.
  await expect(page.getByRole("link", { name: "See your cash flow" })).toHaveAttribute("href", "/cashflow");
  await expect(page.getByRole("link", { name: "See suppliers & offers" })).toHaveAttribute("href", "/offers");
  await expect(page.getByRole("link", { name: "See financing" })).toHaveAttribute("href", "/financing");
  await expect(page.getByText("Bank of Cyprus", { exact: true }).first()).toBeVisible();
  await noOverflow(page);
  await axe(page);

  // The chart, and its table alternative.
  await tab(page, "Events");
  await expect(page.getByRole("img", { name: /Weekly footfall index/ })).toBeVisible();
  await page.getByRole("button", { name: "Show as table" }).click();
  await expect(page.getByRole("region", { name: "Weekly footfall and expected sales" })).toBeVisible();

  // Events with the same euro effect as the forecast uses; +18% for the Christmas market.
  // The list shows 3 events first; the roadworks come later.
  await page.getByRole("button", { name: /Show \d+ more/ }).first().click();
  const euros = `+€${Math.round(xmas.effect_cents / 100).toLocaleString("en")}`;
  const xmasRow = page.getByRole("listitem").filter({ hasText: "Christmas market in Eleftheria Square" }).filter({ hasText: "Footfall 130" });
  await expect(xmasRow).toContainText("+18% sales");
  await expect(xmasRow).toContainText(euros);
  await expect(page.getByRole("listitem").filter({ hasText: "Roadworks on Onasagorou St" }).filter({ hasText: "Footfall 88" })).toContainText("−7% sales");

  await noOverflow(page);
  await axe(page);

  // For Nicosia Municipality: aggregated, k-anonymous street view.
  await tab(page, "For the city");
  await expect(page.getByText("For Nicosia Municipality")).toBeVisible();
  const heat = page.getByRole("region", { name: /Heat table/ });
  await expect(heat.getByRole("rowheader", { name: /Onasagorou Street/ })).toContainText("Your street");
  await expect(heat).not.toContainText("Arsinois");
  await expect(page.getByText("1 street with fewer than 5 businesses is left out of every figure.")).toBeVisible();
  // "What the Municipality could do" sits behind "more".
  await page.locator("summary", { hasText: "What the data shows" }).click();
  await expect(page.getByText(/Move the works to March/).locator("visible=true")).toBeVisible();

  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);

  // The suggestion link goes to the cash-flow page.
  await tab(page, "Your street");
  await page.getByRole("link", { name: "See your cash flow" }).click();
  await expect(page).toHaveURL(/\/cashflow$/);
});

test("works in Greek", async ({ page, request }) => {
  await connect(request);
  await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  await page.goto("/city");
  await expect(page.getByRole("heading", { level: 1, name: "Έξυπνη Λευκωσία" })).toBeVisible();
  await expect(page.getByText("Δεδομένα: Δήμος Λευκωσίας (δείγμα)")).toBeVisible();
  await expect(page.getByText(/Χριστουγεννιάτικη αγορά/).first()).toBeVisible();
  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);
  await tab(page, "Για την πόλη");
  await expect(page.getByText("Για τον Δήμο Λευκωσίας")).toBeVisible();
  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);
});

// Set SCREENSHOT_DIR to save pictures of /city (desktop EN, mobile EL) for review.
const SHOTS = process.env.SCREENSHOT_DIR;

test("what you owe the city: schedule a municipal fee through Bank of Cyprus, audited, forecast unchanged", async ({ page, request }) => {
  await connect(request);
  const before = await (await request.get(`${API}/forecast`)).json();
  await page.goto("/city#owe");
  const owe = page.locator("section#owe");
  await expect(owe.getByRole("heading", { name: "What you owe the city" })).toBeVisible();
  await expect(owe.getByTestId("owe-total")).toContainText("€840 to Nicosia Municipality");
  await expect(owe).toContainText("Not in your 90-day forecast");
  await expect(owe).toContainText("Municipal immovable property tax 2027");

  const refuse = owe.getByTestId("fee-biz-refuse-2027");
  await refuse.getByRole("button", { name: "Schedule via Bank of Cyprus" }).click();
  await expect(refuse).toContainText("from your Bank of Cyprus account on 30 September 2027");
  await refuse.getByRole("button", { name: "Yes, do it" }).click();
  await expect(refuse).toContainText("Scheduled through Bank of Cyprus", { timeout: 10_000 });
  await expect(owe.getByTestId("owe-total")).toContainText("€460");

  // The household side
  await owe.getByRole("button", { name: "Home" }).click();
  await expect(owe.getByTestId("owe-total")).toContainText("€185");

  const after = await (await request.get(`${API}/forecast`)).json();
  expect(after.summary).toEqual(before.summary);
  const audit: { action: string; actor: string }[] = await (await request.get(`${API}/audit`)).json();
  expect(audit.some((e) => e.action === "city.fee.pay" && e.actor === "user")).toBe(true);
});

test("roadworks simulator: move the works, compare, propose a Bank of Cyprus bridge", async ({ page, request }, info) => {
  await connect(request);
  await page.goto("/city#roadworks");
  const sim = page.getByTestId("roadworks-sim");
  await expect(sim.getByRole("heading", { name: "Roadworks policy simulator" })).toBeVisible({ timeout: 15_000 });
  await expect(sim.getByTestId("sim-shift")).toHaveText("As planned");
  const planned = await (await request.get(`${API}/city/roadworks?shift_weeks=0`)).json();
  const moved = await (await request.get(`${API}/city/roadworks?shift_weeks=6`)).json();
  await expect(sim.getByTestId("sim-below")).toHaveText(String(planned.planned.below_buffer));

  const slider = sim.getByRole("slider", { name: "Postpone the works by" });
  await slider.fill("6");
  await expect(sim.getByTestId("sim-shift")).toHaveText("+6 weeks");
  await expect(sim.getByTestId("sim-below")).toHaveText(String(moved.moved.below_buffer), { timeout: 10_000 });
  await expect(sim.getByTestId("sim-insight")).toContainText("Overall: better");
  await sim.locator("summary", { hasText: "Street by street" }).click();
  await expect(sim.getByRole("region", { name: /Affected streets/ })).not.toContainText("Arsinois");
  await expect(sim).toContainText("Solonos");

  await sim.getByRole("button", { name: "Propose it to Bank of Cyprus" }).click();
  await sim.getByRole("button", { name: "Send the proposal" }).click();
  await expect(sim.getByTestId("street-bridge-sent")).toContainText(`${moved.moved.below_buffer} businesses`, { timeout: 10_000 });

  // The shop's own offer
  const shop = page.getByTestId("shop-bridge");
  await expect(shop).toContainText("Bank of Cyprus roadworks bridge");
  await shop.getByRole("button", { name: "Ask Bank of Cyprus for this offer" }).click();
  await shop.getByRole("button", { name: "Send the request" }).click();
  await expect(shop.getByTestId("shop-bridge-sent")).toContainText("RWB-", { timeout: 10_000 });

  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);
  if (SHOTS && info.project.name === "desktop") await page.screenshot({ path: `${SHOTS}/city-desktop-en.png`, fullPage: true });
});

test("the new city sections in Greek on a phone", async ({ page, request }, info) => {
  await connect(request);
  await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  await page.goto("/city");
  const check = async () => {
    await page.waitForLoadState("networkidle");
    await noOverflow(page);
    await axe(page);
  };
  await tab(page, "Τι οφείλετε");
  await expect(page.getByRole("heading", { name: "Τι οφείλετε στην πόλη" })).toBeVisible();
  await expect(page.getByTestId("owe-total")).toContainText("840 €");
  await check();
  await tab(page, "Οδικά έργα");
  await expect(page.getByRole("heading", { name: "Προσομοιωτής πολιτικής οδικών έργων" })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByTestId("shop-bridge")).toContainText("Γέφυρα οδικών έργων Τράπεζας Κύπρου");
  await check();
  await tab(page, "Σήμερα");
  await expect(page.getByTestId("weather-summary")).toContainText("30 Νοεμβρίου");
  await expect(page.getByTestId("city-live")).toContainText("Waze");
  await check();
  await tab(page, "Για την πόλη");
  await expect(page.getByTestId("parking-pricing")).toContainText("Τιμές στάθμευσης");
  await check();
  if (SHOTS && info.project.name === "mobile") await page.screenshot({ path: `${SHOTS}/city-mobile-el.png`, fullPage: true });
});

test("weather risk, live city data, parking pricing and the Economic pulse PDF", async ({ page, request }) => {
  await connect(request);
  const before = await (await request.get(`${API}/forecast`)).json();
  await page.goto("/city#today");
  await expect(page.getByTestId("weather-summary")).toContainText("Rain", { timeout: 15_000 });
  await expect(page.getByTestId("weather-summary")).toContainText("base forecast doesn't include the weather");
  await expect(page.getByTestId("city-live")).toContainText("road closures in Nicosia today");
  await tab(page, "For the city");
  await expect(page.getByTestId("parking-pricing")).toContainText("Automated parking pricing based on traffic data");
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Weekly Economic pulse of Nicosia (PDF)" }).click();
  expect((await download).suggestedFilename()).toMatch(/^nicosia-pulse-.*\.pdf$/);
  const after = await (await request.get(`${API}/forecast`)).json();
  expect(after.summary).toEqual(before.summary);
});

test("the household's bus and bike nudge on the Save page", async ({ page, request }) => {
  await connect(request);
  await page.goto("/personal/save");
  const card = page.getByTestId("mobility-nudge");
  await expect(card).toContainText(/Taking the bus 2 days a week saves you about €\d+ a month|wouldn't save you money/, { timeout: 15_000 });
  await expect(card).toContainText("Bus stop");
  await expect(card).toContainText("nextbike station");
  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);
});
