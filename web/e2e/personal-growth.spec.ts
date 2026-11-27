import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

// The personal side that Bank of Cyprus and Jinius want: staff get Pyxis free (B2B2C), buy now and
// pay in Bank of Cyprus instalments on Jinius, and big goals that end in a mortgage or car-loan
// pre-approval. Numbers come from the API, never constants.
const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const SHOTS = process.env.SCREENSHOT_DIR;
const JINIUS_KEY = "dev-jinius-partner-key";

async function connect(request: APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
}

async function shot(page: Page, name: string, project: string) {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}-${project}.png`, fullPage: true });
}

async function check(page: Page) {
  await page.waitForLoadState("networkidle");
  await axe(page);
  await noOverflow(page);
}

test("staff invite from payroll → join page → salary account → personal onboarding", async ({ page, request }, info) => {
  await connect(request);
  const before = await (await request.get(`${API}/staff`)).json();
  const [a, b] = before.people.filter((p: { bank: string }) => p.bank === "other");

  await page.goto("/staff");
  await expect(page.getByRole("heading", { name: before.offer_en })).toBeVisible({ timeout: 20_000 });
  await check(page);
  await shot(page, "staff-offer", info.project.name);
  await page.getByRole("button", { name: "Yes, invite them" }).click();
  const consent = page.getByTestId("staff-consent");
  for (const s of before.shared_en) await expect(consent.getByText(s)).toBeVisible();
  await expect(consent.getByText(before.not_shared_en)).toBeVisible();
  await page.getByLabel(`Mobile or email for ${a.name}`).fill("+357 99 123456");
  await page.getByLabel(`Mobile or email for ${b.name}`).fill("staff@example.com");
  await check(page);
  await page.getByRole("button", { name: "Yes, make the invitations" }).click();

  const list = page.getByTestId("staff-list");
  await expect(list.getByTestId(`staff-${a.id}`)).toContainText("Invited");
  await list.getByTestId(`staff-${a.id}`).getByRole("button", { name: "Send the invitation" }).click();
  const after = await (await request.get(`${API}/staff`)).json();
  const invited = after.people.find((p: { id: string }) => p.id === a.id);
  await expect(page.getByTestId(`staff-text-${a.id}`)).toHaveText(invited.text_en);
  await expect(list.getByRole("link", { name: "WhatsApp" })).toBeVisible();
  await check(page);
  await shot(page, "staff-invited", info.project.name);

  // The employee's own page: public, plain, the salary account first
  await page.goto(`/join/${invited.code}`);
  await expect(page.getByRole("heading", { name: `Hi ${invited.name.split(" ")[0]}!` })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("join-first-suggestion")).toContainText("Open your free salary account");
  await check(page);
  await page.getByRole("button", { name: "Join Pyxis" }).click();
  await expect(page.getByText("You're in. Welcome!")).toBeVisible();
  await page.getByRole("button", { name: "Open my Bank of Cyprus account" }).click();
  await page.getByLabel("Your full name").fill(invited.name);
  await page.getByLabel("Your mobile number").fill("+357 99 765432");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Yes, open my account" }).click();
  await expect(page.getByTestId("join-account-opened")).toContainText("Account opened (demo)");
  await check(page);
  await shot(page, "join-opened", info.project.name);

  const counts = (await (await request.get(`${API}/staff`)).json()).counts;
  expect(counts.accounts_opened).toBe(1);
  await page.getByRole("link", { name: "Open my personal Pyxis" }).click();
  await expect(page).toHaveURL(/\/personal$/);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible({ timeout: 20_000 });
});

test("checkout instalments on a Jinius listing, merchant paid in full by Bank of Cyprus", async ({ page, request }, info) => {
  await connect(request);
  const search = await (await request.get(`${API}/marketplace/search?q=phone&workspace=personal`)).json();
  const x = search.items[0];
  const nudge = await (await request.get(`${API}/marketplace/listings/${x.id}/instalments`)).json();
  expect(nudge.available).toBe(true);

  await page.goto("/personal/offers?q=phone");
  const card = page.getByTestId(`listing-${x.id}`);
  await expect(card.getByTestId(`instalment-nudge-${x.id}`)).toBeVisible({ timeout: 20_000 });
  await card.getByRole("button", { name: "Pay in 3, 6 or 12 instalments with Bank of Cyprus" }).click();
  const flow = card.getByTestId("checkout-flow");
  await expect(flow.getByRole("radio")).toHaveCount(3);
  await expect(flow.getByRole("radio", { checked: true })).toBeVisible();
  await check(page);
  await shot(page, "checkout-options", info.project.name);
  await flow.getByRole("button", { name: /Yes, buy it in \d+ instalments/ }).click();
  await expect(card.getByTestId("checkout-done")).toContainText("Bank of Cyprus paid", { timeout: 20_000 });
  await shot(page, "checkout-done", info.project.name);

  const orders = (await (await request.get(`${API}/marketplace/orders`)).json()).items;
  const order = orders[0];
  expect(order.pay_with).toBe("instalments");
  const upcoming = (await (await request.get(`${API}/personal/overview`)).json()).upcoming;
  expect(upcoming.some((u: { label: string; amount_cents: number }) => u.label.includes("Bank of Cyprus instalments") && u.amount_cents === -order.instalments.monthly_cents)).toBe(true);

  // The merchant's side: Jinius sees the order paid in full by Bank of Cyprus
  await page.goto("/partner/jinius");
  await page.getByLabel("Partner key").fill(JINIUS_KEY);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("tab", { name: /Marketplace orders/ }).click({ timeout: 20_000 });
  await expect(page.getByTestId(`paid-boc-${order.ref}`)).toContainText("Paid in full by Bank of Cyprus");
  await shot(page, "checkout-portal", info.project.name);
});

test("home goal → standing order → readiness → mortgage pre-approval", async ({ page, request }, info) => {
  await connect(request);
  const templates = await (await request.get(`${API}/personal/goals/templates`)).json();
  const home = templates.big.find((t: { key: string }) => t.key === "home");

  await page.goto("/personal/goals");
  await expect(page.getByTestId("template-home")).toBeVisible({ timeout: 20_000 });
  await check(page);
  await page.getByTestId("template-home").click();
  await expect(page.getByTestId("goal-new")).toBeVisible();
  await page.getByRole("button", { name: "Yes, set this goal" }).click();
  const card = page.getByTestId("big-goal-home");
  await expect(card).toBeVisible({ timeout: 20_000 });
  const goal = (await (await request.get(`${API}/personal/goals/big`)).json()).goals[0];
  expect(goal.target_cents).toBe(home.example.deposit_cents);
  await expect(card.getByTestId("goal-sentence")).toHaveText(goal.readiness.sentence_en, { timeout: 20_000 });
  await expect(card.getByRole("meter")).toBeVisible();
  await check(page);
  await shot(page, "goal-home", info.project.name);

  await card.getByRole("button", { name: /Yes, save .* every month/ }).click();
  await expect(card.getByRole("button", { name: "Check now" })).toBeVisible({ timeout: 20_000 });
  await card.getByRole("button", { name: "Check now" }).click();
  await card.getByRole("button", { name: "How Pyxis works it out" }).click();
  await check(page);
  await card.getByRole("button", { name: "Get pre-approved for your mortgage" }).click();

  await expect(page).toHaveURL(/\/personal\/loans\?.*kind=mortgage/);
  await expect(page.getByRole("heading", { name: "Can you pay cash?" })).toBeVisible({ timeout: 20_000 });
  // Step 2 → 3 → 4: on to the options (or "spread the cost" when cash is advised), Next, then Send.
  await page.getByRole("button", { name: /See how to pay it back|spread the cost/ }).click();
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await page.getByRole("button", { name: "Send to Bank of Cyprus" }).click();
  const dialog = page.getByRole("dialog", { name: "Send this to Bank of Cyprus?" });
  await expect(dialog.getByText(/savings for this goal/)).toBeVisible();
  await dialog.getByRole("button", { name: "Yes, send it" }).click();
  await expect(page.getByRole("heading", { name: /Bank of Cyprus (said yes|answered)/ })).toBeVisible({ timeout: 30_000 });
  await shot(page, "goal-preapproved", info.project.name);
  const apps = (await (await request.get(`${API}/loans/applications?workspace=personal`)).json()).applications;
  expect(apps[0].kind).toBe("mortgage");
  expect(apps[0].goal_id).toBe(goal.id);
});

for (const lang of ["en", "el"]) {
  test(`new personal-side pages are accessible (${lang})`, async ({ page, request }, info) => {
    await connect(request);
    await page.addInitScript((l) => localStorage.setItem("pyxis.lang", l), lang);
    const ov = await (
      await request.post(`${API}/staff/invitations`, { data: { consent: true, lang, people: [{ id: "s2", contact: "+357 99 123456" }] } })
    ).json();
    await request.post(`${API}/personal/goals/big`, { data: { template: "car", price_cents: 1_800_000 } });
    const code = ov.people.find((p: { id: string }) => p.id === "s2").code;
    for (const route of ["/staff", "/personal/goals", `/join/${code}`, "/personal", "/personal/offers?q=laptop"]) {
      await page.goto(route);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible({ timeout: 20_000 });
      await check(page);
    }
    await page.goto("/personal/goals");
    await expect(page.getByTestId("big-goal-car")).toBeVisible({ timeout: 20_000 });
    await shot(page, `goals-${lang}`, info.project.name);
    await page.goto(`/join/${code}`);
    await expect(page.getByTestId("join-first-suggestion")).toBeVisible();
    await shot(page, `join-${lang}`, info.project.name);
    await page.goto("/staff");
    await expect(page.getByTestId("staff-list")).toBeVisible();
    await shot(page, `staff-${lang}`, info.project.name);
  });
}
