import { expect, type Page, test } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

// Inventory: equipment, stock and upcoming needs, each with one main action (cash, a Bank of Cyprus loan, or
// Jinius). Values come from the API, so retuned demo numbers don't break the test.
type Option = { kind: string; enabled: boolean; path: string | null; requested?: boolean };
type Need = { id: string; title: string; title_el: string; primary: string | null; options: Option[] };

async function connect(request: import("@playwright/test").APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
}

async function needs(request: import("@playwright/test").APIRequestContext): Promise<Need[]> {
  return (await (await request.get(`${API}/inventory/needs`)).json()).needs;
}

/** The need's card, revealing more of the list if it sits past the first page. */
async function card(page: Page, title: string) {
  const item = page.getByRole("tabpanel").getByRole("listitem").filter({ has: page.getByRole("heading", { name: title, exact: true }) });
  for (let i = 0; i < 5 && !(await item.isVisible()); i++) {
    await page.getByRole("tabpanel").getByRole("button", { name: /^Show \d+ more/ }).click();
  }
  await expect(item).toBeVisible();
  return item;
}

async function tapOption(page: Page, item: ReturnType<Page["locator"]>, need: Need, kind: string, name: RegExp | string) {
  if (need.primary !== kind) await item.getByText("More details", { exact: true }).click();
  await item.getByRole("button", { name }).first().click();
  // Anything that contacts someone or moves money asks "Do this now?" first.
  const dialog = item.getByRole("dialog");
  if (await dialog.waitFor({ timeout: 1500 }).then(() => true, () => false)) await dialog.getByRole("button", { name: "Yes, do it" }).click();
}

test("tabs show equipment, stock and upcoming needs", async ({ page, request }) => {
  await connect(request);
  await page.goto("/inventory");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Inventory", { timeout: 15_000 });
  await expect(page.locator("#inv-tab-needs")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("heading", { name: "What needs money soon" })).toBeVisible();

  await page.locator("#inv-tab-equipment").click();
  await expect(page.getByRole("heading", { name: "Deck oven, 3 decks" })).toBeVisible();
  await expect(page).toHaveURL(/#equipment$/);
  await page.locator("#inv-tab-stock").click();
  await expect(page.getByRole("heading", { name: "Flour T55, 25 kg sacks" })).toBeVisible();
  // Arrow keys move between tabs.
  await page.locator("#inv-tab-stock").press("ArrowRight");
  await expect(page.locator("#inv-tab-needs")).toBeFocused();
});

test("a need asks for quotes through Jinius Tenders", async ({ page, request }) => {
  await connect(request);
  const need = (await needs(request)).find((n) => n.options.some((o) => o.kind === "jinius_tender" && o.enabled));
  expect(need).toBeTruthy();
  await page.goto("/inventory");
  const item = await card(page, need!.title);
  await tapOption(page, item, need!, "jinius_tender", "Request quotes via Jinius Tenders");
  await expect(item.getByText("Quotes requested")).toBeVisible({ timeout: 15_000 });
  const after = (await needs(request)).find((n) => n.id === need!.id)!;
  expect(after.options.find((o) => o.kind === "jinius_tender")?.requested).toBe(true);
});

test("a need gets a Bank of Cyprus loan quote", async ({ page, request }) => {
  await connect(request);
  const need = (await needs(request)).find((n) => n.options.some((o) => o.kind === "loan" && o.enabled));
  test.skip(!need, "smart loans are not switched on in this build");
  await page.goto("/inventory");
  const item = await card(page, need!.title);
  await tapOption(page, item, need!, "loan", "Get pre-approved with BoC");
  const panel = item.getByRole("region", { name: "Bank of Cyprus pre-approval" });
  await expect(panel.getByText(/Risk grade [A-E]/)).toBeVisible({ timeout: 15_000 });
});

for (const lang of ["en", "el"]) {
  test(`inventory is accessible and doesn't overflow (${lang})`, async ({ page, request }) => {
    await connect(request);
    await page.addInitScript((l) => localStorage.setItem("pyxis.lang", l), lang);
    await page.goto("/inventory");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(lang === "el" ? "Απόθεμα & εξοπλισμός" : "Inventory", {
      timeout: 15_000,
    });
    for (const tab of ["equipment", "stock", "needs"]) {
      await page.locator(`#inv-tab-${tab}`).click();
      await page.waitForLoadState("networkidle");
      await page.getByRole("tabpanel").locator("details").first().locator("summary").click();
      await noOverflow(page);
      await axe(page);
    }
  });
}
