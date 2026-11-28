import { expect, test, type APIRequestContext } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

// "Money Pyxis found you" on both Home pages: empty before any yes, then the approved figures from GET /value.
const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const SHOTS = process.env.SCREENSHOT_DIR;

async function connect(request: APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
  await request.post(`${API}/agents/run`);
}

const euros = (cents: number, locale = "en-CY") =>
  new Intl.NumberFormat(locale, { style: "currency", currency: "EUR", maximumFractionDigits: 0, minimumFractionDigits: 0 }).format(cents / 100);

test.afterAll(async ({ request }) => {
  await request.post(`${API}/demo/reset`);
});

test("business Home: empty, then what the owner said yes to", async ({ page, request }, info) => {
  await connect(request);
  await page.goto("/");
  const card = page.getByTestId("value-card-business");
  await expect(card).toContainText("Say yes to a suggestion and Pyxis keeps count here.", { timeout: 20_000 });
  const before = await (await request.get(`${API}/value?workspace=business`)).json();
  await expect(card.getByTestId("value-waiting")).toContainText(`${before.waiting_count} ideas worth ${euros(before.waiting_cents)} a year`);
  await expect(card.getByTestId("value-waiting")).toHaveAttribute("href", "/offers");

  // Switch the biggest supplier saving, then come back: the card counts it.
  const flour = (await (await request.get(`${API}/offers/savings`)).json()).items[0];
  await request.post(`${API}/offers/savings/${flour.id}/switch`);
  await page.reload();
  await expect(card.getByTestId("value-found")).toContainText(`Pyxis has found you ${euros(flour.saving_year_cents)} a year`, { timeout: 20_000 });
  await expect(card.getByTestId("value-waiting")).toContainText(`${before.waiting_count - 1} more ideas`);
  await card.getByText("See what's counted").click();
  await expect(card.getByTestId("value-details")).toContainText(flour.candidate.supplier);
  await expect(card.getByTestId("value-details")).toContainText("expected");
  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);
  if (SHOTS) await card.screenshot({ path: `${SHOTS}/value-business-${info.project.name}.png` });
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/value-home-${info.project.name}.png` });
});

test("personal Home in Greek: approved suggestions are counted", async ({ page, request }, info) => {
  await connect(request);
  await request.post(`${API}/personal/suggestions/sub-gym-unused/approve`);
  await request.post(`${API}/personal/suggestions/sub-netflix-dup/approve`);
  const v = await (await request.get(`${API}/value?workspace=personal`)).json();
  expect(v.found_year_cents).toBeGreaterThan(0);
  await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  await page.goto("/personal");
  const card = page.getByTestId("value-card-personal");
  await expect(card.getByTestId("value-found")).toContainText(`Η Pyxis σας βρήκε ${euros(v.found_year_cents, "el-CY")} τον χρόνο`, { timeout: 20_000 });
  await expect(card.getByTestId("value-waiting")).toContainText(`Ακόμη ${v.waiting_count} ιδέες`);
  await card.getByText("Δείτε τι μετράει").click();
  await expect(card.getByTestId("value-details")).toContainText("Εξοικονόμηση");
  await page.waitForLoadState("networkidle");
  await noOverflow(page);
  await axe(page);
  if (SHOTS) await card.screenshot({ path: `${SHOTS}/value-personal-el-${info.project.name}.png` });
});
