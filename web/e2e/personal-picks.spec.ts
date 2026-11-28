import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

// Personal: Jinius Marketplace picks from what the person already does (a gym → gym towels and
// protein), and the spending tips next to the numbers. Numbers and texts come from the API.
const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const SHOTS = process.env.SCREENSHOT_DIR;

async function connect(request: APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
}

async function check(page: Page) {
  await page.waitForLoadState("networkidle");
  await axe(page);
  await noOverflow(page);
}

async function shot(page: Page, name: string, project: string) {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}-${project}.png`, fullPage: true });
}

type Pick = { id: string; title: string; why: string; total_cents: number; merchant: string; interest: string };

test("picked for you: a gym means gym towels and protein, bought with the usual Jinius flow", async ({ page, request }, info) => {
  await connect(request);
  const picks = (await (await request.get(`${API}/personal/picks`)).json()) as { items: Pick[]; balance_cents: number };
  const [towel, protein] = picks.items;
  expect(towel.id).toBe("jm-fit-towel");
  expect(protein.id).toBe("jm-fit-protein");

  // A short teaser on the personal home.
  await page.goto("/personal");
  await page.getByRole("tab", { name: "On Jinius", exact: true }).click({ timeout: 20_000 });
  const teaser = page.getByTestId("picks-teaser");
  await expect(teaser).toBeVisible({ timeout: 20_000 });
  await expect(teaser).toContainText(towel.title);
  await expect(teaser).toContainText(protein.title);
  await teaser.getByRole("link", { name: "See all your picks" }).click();

  await expect(page).toHaveURL(/\/personal\/offers#picks$/);
  const section = page.getByTestId("picks");
  await expect(section.getByRole("heading", { name: "Picked for you on the Jinius Marketplace" })).toBeVisible({ timeout: 20_000 });
  const card = section.getByTestId(`listing-${towel.id}`);
  await expect(card.getByTestId("pick-why")).toHaveText(towel.why);
  await expect(section.getByTestId(`listing-${protein.id}`)).toBeVisible();
  await check(page);
  await shot(page, "picks", info.project.name);

  // Filter to one interest: the gentle note about the unused gym shows.
  await section.getByRole("button", { name: "Fitness", exact: true }).click();
  await expect(section.getByText(/haven't been for \d+ days/)).toBeVisible();

  await card.getByRole("button", { name: /^Buy for/ }).click();
  await card.getByRole("button", { name: "Yes, buy it" }).click();
  await expect(card.getByTestId("marketplace-ordered")).toContainText(towel.merchant);
  const after = (await (await request.get(`${API}/personal/picks`)).json()) as { items: Pick[]; balance_cents: number };
  expect(after.balance_cents).toBe(picks.balance_cents - towel.total_cents);
  expect(after.items[0].id).toBe(protein.id); // on its way: not picked again
});

test("spending tips: one card per category, a goal top-up and a Bank of Cyprus request", async ({ page, request }, info) => {
  await connect(request);
  type Tip = { id: string; title: string; hint: string; figure_cents: number; category: string; action: { label: string } };
  const tips = (await (await request.get(`${API}/personal/tips`)).json()) as Tip[];
  const goal = tips.find((x) => x.id === "tip-eating-goal")!;
  const fuel = tips.find((x) => x.id === "tip-fuel-card")!;
  const first = tips[0];

  await page.goto("/personal/spending");
  const box = page.getByTestId("spending-tips");
  await expect(box.getByRole("heading", { name: "Pyxis suggests for your spending" })).toBeVisible({ timeout: 20_000 });
  await expect(box.getByTestId(`tip-${first.id}`)).toContainText(first.title);
  await expect(page.getByTestId(`hint-${first.category}`)).toContainText(first.hint);
  await check(page);
  await shot(page, "spending-tips", info.project.name);

  // Every card, then put the rise in eating out into the goal.
  while (await box.getByRole("button", { name: /^Show \d+ more/ }).isVisible()) await box.getByRole("button", { name: /^Show \d+ more/ }).click();
  const before = (await (await request.get(`${API}/personal/overview`)).json()).accounts.find((a: { id: string }) => a.id === "cur").balance_cents;
  const card = box.getByTestId(`tip-${goal.id}`);
  await card.getByRole("button", { name: `${goal.action.label}: ${goal.title}` }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Yes, do it" }).click();
  await expect(card.getByRole("status")).toContainText("moved to savings");
  const now = (await (await request.get(`${API}/personal/overview`)).json()).accounts.find((a: { id: string }) => a.id === "cur").balance_cents;
  expect(now).toBe(before - goal.figure_cents);

  // "Not now" hides a tip.
  await box.getByTestId(`tip-${fuel.id}`).getByRole("button", { name: `Not now: ${fuel.title}` }).click();
  await expect(box.getByTestId(`tip-${fuel.id}`)).toHaveCount(0);
  const audit = (await (await request.get(`${API}/audit?limit=10`)).json()) as { action: string }[];
  expect(audit.map((a) => a.action)).toEqual(expect.arrayContaining(["personal.tip.approved", "personal.tip.dismissed"]));
  await check(page);
});

test("picks and tips in Greek", async ({ page, request }) => {
  await connect(request);
  await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  await page.goto("/personal/offers#picks");
  await expect(page.getByRole("heading", { name: "Επιλογές για εσάς στο Jinius Marketplace" })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("picks").getByTestId("pick-why").first()).toContainText("Πληρώνετε");
  await check(page);
  await page.goto("/personal/spending");
  await expect(page.getByRole("heading", { name: "Η Pyxis προτείνει για τα έξοδά σας" })).toBeVisible({ timeout: 20_000 });
  await check(page);
});
