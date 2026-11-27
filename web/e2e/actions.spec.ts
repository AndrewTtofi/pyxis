import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

// Next best moves (GET /actions/next): Bank of Cyprus and Jinius services ranked by what they are worth to
// the customer, on Home (business and personal), next to invoices, offers and saving, and in the assistant.
const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const SHOTS = process.env.SCREENSHOT_DIR;

type Action = { id: string; kind: string; title: string; path: string | null; amount_cents: number | null };

async function connect(request: APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
  await request.post(`${API}/agents/run`);
}

async function actions(request: APIRequestContext, workspace = "business", lang = "en"): Promise<Action[]> {
  const r = await request.get(`${API}/actions/next?workspace=${workspace}&lang=${lang}&limit=20`);
  return (await r.json()).actions;
}

const planAction = (a: Action) => a.id.startsWith("proposal:") || a.id.startsWith("plan:");

async function shot(page: Page, name: string, project: string) {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}-${project}.png`, fullPage: true });
}

test("Home shows the next best moves, best first, and one confirmed tap takes one", async ({ page, request }, info) => {
  await connect(request);
  const expected = (await actions(request)).filter((a) => !planAction(a));
  await page.goto("/");
  // Home keeps decisions and moves in one place: the plan's decisions first, the moves one tab away.
  await expect(page.getByRole("tab", { name: /^Decisions/ })).toHaveAttribute("aria-selected", "true", { timeout: 15_000 });
  await page.getByRole("tab", { name: `Next moves ${expected.length}` }).click();
  await expect(page.getByRole("heading", { level: 2, name: new RegExp(`Your next best moves\\s*${expected.length}`) })).toBeVisible();
  const section = page.getByTestId("home-next-moves");
  const rows = section.getByTestId("next-move");
  await expect(rows).toHaveCount(2);
  for (let i = 0; i < 2; i++) await expect(rows.nth(i).getByRole("heading", { level: 3 })).toHaveText(expected[i].title);

  // Show more reveals the rest of the ranked list.
  await section.getByRole("button", { name: `Show ${expected.length - 2} more` }).click();
  await expect(rows).toHaveCount(expected.length);
  await section.getByRole("button", { name: "Show fewer" }).click();
  await page.waitForLoadState("networkidle");
  await axe(page);
  await noOverflow(page);
  await shot(page, "moves-home", info.project.name);

  // The tender: one tap opens the confirm step; confirming opens the Jinius tender (audited).
  const tender = expected.find((a) => a.kind === "tender")!;
  if (!(await section.locator(`[data-action-id="${tender.id}"]`).isVisible())) {
    await section.getByRole("button", { name: /Show \d+ more/ }).click();
  }
  const row = section.locator(`[data-action-id="${tender.id}"]`);
  await row.getByRole("button", { name: "Ask for prices" }).click();
  const dialog = row.getByRole("dialog", { name: "Do this now?" });
  await expect(dialog).toContainText(tender.title);
  await shot(page, "moves-confirm", info.project.name);
  await dialog.getByRole("button", { name: "Yes, do it" }).click();
  await expect(section.getByRole("status").last()).toHaveText("Request sent through Jinius");
  await expect(section.locator(`[data-action-id="${tender.id}"]`)).toHaveCount(0);
  const audit = await (await request.get(`${API}/audit`)).json();
  expect(audit.some((e: { action: string }) => e.action === "offers.switch")).toBe(true);
});

test("'Not now' puts a move aside for today", async ({ page, request }) => {
  await connect(request);
  const expected = (await actions(request)).filter((a) => !planAction(a));
  await page.goto("/");
  await page.getByRole("tab", { name: `Next moves ${expected.length}` }).click({ timeout: 15_000 });
  const section = page.getByTestId("home-next-moves");
  await section.getByRole("button", { name: `Not now: ${expected[0].title}` }).click();
  await expect(section.locator(`[data-action-id="${expected[0].id}"]`)).toHaveCount(0);
  await expect(page.getByRole("tab", { name: `Next moves ${expected.length - 1}` })).toBeVisible();
  // Still aside after a reload (this device, today).
  await page.reload();
  await page.getByRole("tab", { name: `Next moves ${expected.length - 1}` }).click({ timeout: 15_000 });
  await expect(section.getByTestId("next-move").first().getByRole("heading", { level: 3 })).toHaveText(expected[1].title);
});

test("the moves are in Greek, accessible and fit a phone", async ({ page, request }, info) => {
  await connect(request);
  const expected = (await actions(request, "business", "el")).filter((a) => !planAction(a));
  await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  await page.goto("/");
  await page.getByRole("tab", { name: /^Κινήσεις/ }).click({ timeout: 15_000 });
  await expect(page.getByRole("heading", { level: 2, name: /Οι επόμενες καλύτερες κινήσεις σας/ })).toBeVisible();
  const section = page.getByTestId("home-next-moves");
  await expect(section.getByTestId("next-move").first().getByRole("heading", { level: 3 })).toHaveText(expected[0].title);
  await page.waitForLoadState("networkidle");
  await axe(page);
  await noOverflow(page);
  await shot(page, "moves-home-el", info.project.name);

  // The personal list's order comes from the API (big goals may now rank first); check its top move is shown in Greek.
  const personalMoves = (await actions(request, "personal", "el")).filter((a) => !a.id.startsWith("suggestion:"));
  await page.goto("/personal#moves");
  const personal = page.getByTestId("p-home-next-moves");
  await expect(personal.getByText(personalMoves[0].title, { exact: false }).first()).toBeVisible({ timeout: 15_000 });
  await page.waitForLoadState("networkidle");
  await axe(page);
  await noOverflow(page);
  await shot(page, "moves-personal-el", info.project.name);
});

test("contextual moves sit next to invoices, offers and saving", async ({ page, request }, info) => {
  await connect(request);
  // Invoices keeps its suggestions in the "Pyxis suggests" tab.
  await page.goto("/invoices#suggests");
  const inv = page.getByTestId("invoices-next-moves");
  await expect(inv.getByRole("heading", { name: "Best moves here" })).toBeVisible({ timeout: 15_000 });
  await expect(inv.getByText(/supplier bills \(€[\d,]+\) in one go with Bank of Cyprus/)).toBeVisible();
  await shot(page, "moves-invoices", info.project.name);

  await page.goto("/offers#jinius");
  await expect(page.getByTestId("offers-next-moves").getByText(/through Jinius: save €2,664 a year/)).toBeVisible({ timeout: 15_000 });

  await page.goto("/personal/save");
  const save = page.getByTestId("save-next-moves");
  await expect(save.getByText(/a month towards .*automatically/)).toBeVisible({ timeout: 15_000 });
  await page.waitForLoadState("networkidle");
  await axe(page);
  await noOverflow(page);
});

test("the assistant answers 'what should I do next?' with the top moves as buttons", async ({ page, request }, info) => {
  await connect(request);
  const top = (await actions(request)).slice(0, 3);
  await page.goto("/cashflow");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible({ timeout: 15_000 });
  if (info.project.name === "mobile") await page.getByRole("button", { name: "Ask Pyxis" }).click();
  else await page.getByRole("banner").getByRole("button", { name: "Ask Pyxis" }).click();
  const panel = page.getByRole("dialog", { name: "Pyxis assistant" });
  await panel.getByRole("textbox").fill("What should I do next?");
  await panel.getByRole("button", { name: "Send" }).click();
  await expect(panel.getByText(/Your next best moves/)).toBeVisible({ timeout: 15_000 });
  for (const a of top) await expect(panel.getByRole("button", { name: a.title })).toBeVisible();
  await shot(page, "moves-assistant", info.project.name);
});
