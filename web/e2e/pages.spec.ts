import { expect, test } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const ROUTES = ["/cashflow", "/invoices", "/agents", "/afford", "/reports", "/financing", "/brief", "/settings", "/personal", "/personal/spending", "/personal/save", "/personal/invest", "/offers", "/personal/offers", "/city", "/jinius", "/inventory", "/import", "/loans", "/personal/loans", "/funding", "/plans", "/staff", "/personal/goals", "/personal/goals/path?goal=1", "/personal/city", "/transactions", "/personal/transactions"];

// Every page of the app: reachable from the navigation, accessible, no overflow, in both languages,
// before and after the plan is approved.
async function connect(request: import("@playwright/test").APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
  await request.post(`${API}/agents/run`);
}

test("inner pages ask to connect the bank first", async ({ page, request }) => {
  await request.post(`${API}/demo/reset`);
  // /import works before any connection (it is how you bring your own data).
  for (const route of ROUTES.filter((r) => r !== "/settings" && r !== "/import")) {
    await page.goto(route);
    await expect(page.getByRole("link", { name: "Go to Home" })).toBeVisible();
  }
});

test("navigation reaches every page", async ({ page, request }, info) => {
  await connect(request);
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Here's your day", { timeout: 15_000 });
  // Top level first, then the pages under "More" (opened when the link is not shown yet).
  const pages: [string, string][] = [
    ["Cash flow", "/cashflow"],
    ["Invoices & bills", "/invoices"],
    ["Offers & suppliers", "/offers"],
    ["Loans & growth", "/financing"],
    ["Inventory", "/inventory"],
    ["Pyxis helpers", "/agents"],
    ["Weekly brief", "/brief"],
    ["Can I afford it?", "/afford"],
    ["Reports", "/reports"],
    ["Smart Nicosia", "/city"],
    ["Through Jinius", "/jinius"],
    ["Settings", "/settings"],
    ["Home", "/"],
  ];
  const nav = page.getByRole("navigation", { name: "Main" });
  for (const [name, path] of pages) {
    if (info.project.name === "mobile") await page.getByRole("button", { name: "Menu" }).click();
    const link = nav.getByRole("link", { name, exact: true });
    if (!(await link.isVisible())) await nav.getByRole("button", { name: "More" }).click();
    await link.click();
    await expect(page).toHaveURL(new RegExp(`${path}$`));
    if (info.project.name !== "mobile") {
      await expect(page.getByRole("navigation", { name: "Main" }).getByRole("link", { name, exact: true })).toHaveAttribute("aria-current", "page");
    }
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  }
});

for (const lang of ["en", "el"]) {
  test(`inner pages are accessible and don't overflow (${lang})`, async ({ page, request }) => {
    // 26 pages × 2 states, each with an axe scan: about a minute on a laptop, longer on a CI runner.
    test.setTimeout(300_000);
    await connect(request);
    await page.addInitScript((l) => localStorage.setItem("pyxis.lang", l), lang);
    for (const approved of [false, true]) {
      if (approved) {
        const proposals: { id: number; status: string; agent: string }[] = await (await request.get(`${API}/proposals`)).json();
        for (const p of proposals.filter((p) => p.status === "proposed")) await request.post(`${API}/proposals/${p.id}/approve`);
      }
      for (const route of ROUTES) {
        await page.goto(route);
        await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
        await page.waitForLoadState("networkidle");
        await noOverflow(page);
        await axe(page);
      }
    }
  });
}

test("the workspace switch reaches every personal page", async ({ page, request }, info) => {
  await connect(request);
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Here's your day", { timeout: 15_000 });
  const open = async () => {
    if (info.project.name === "mobile") await page.getByRole("button", { name: "Menu" }).click();
  };
  await open();
  await page.getByRole("group", { name: "Switch between business and personal" }).getByRole("link", { name: "Personal" }).click();
  await expect(page).toHaveURL(/\/personal$/);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Maria", { timeout: 15_000 });
  const nav = page.getByRole("navigation", { name: "Main" });
  for (const [name, path] of [["Spending", "/personal/spending"], ["Save", "/personal/save"], ["Invest", "/personal/invest"], ["Home", "/personal"]]) {
    await open();
    const link = nav.getByRole("link", { name, exact: true });
    if (!(await link.isVisible())) await nav.getByRole("button", { name: "More" }).click();
    await link.click();
    await expect(page).toHaveURL(new RegExp(`${path}$`));
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible({ timeout: 15_000 });
  }
});

test("approving a savings suggestion marks it done", async ({ page, request }) => {
  await connect(request);
  await page.goto("/personal/save");
  const first = page.getByRole("listitem").filter({ has: page.getByRole("button", { name: "Not now" }) }).first();
  await expect(first).toBeVisible({ timeout: 15_000 });
  const title = await first.getByRole("heading").textContent();
  await first.getByRole("button").first().click();
  await expect(page.getByRole("listitem").filter({ hasText: title ?? "" }).getByRole("status")).toHaveText("Done");
});

test("the assistant answers a spoken-style question with figures and an action", async ({ page, request }, info) => {
  await connect(request);
  await page.goto("/cashflow");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("short on", { timeout: 15_000 });
  if (info.project.name === "mobile") await page.getByRole("button", { name: "Ask Pyxis" }).click();
  else await page.getByRole("banner").getByRole("button", { name: "Ask Pyxis" }).click();
  const panel = page.getByRole("dialog", { name: "Pyxis assistant" });
  await panel.getByRole("textbox").fill("Who owes me money?");
  await panel.getByRole("button", { name: "Send", exact: true }).click();
  await expect(panel.getByRole("listitem").last()).toContainText("€", { timeout: 15_000 });
  await axe(page);
  // A Greek question in the English app (the stage's spoken one) gets a Greek answer.
  await panel.getByRole("textbox").fill("Μπορώ να αγοράσω φούρνο 3.000 ευρώ τον Ιανουάριο;");
  await panel.getByRole("button", { name: "Send", exact: true }).click();
  // The answer's own paragraph (its cards hold nested list items), and its cards are in Greek too.
  await expect(panel.getByText(/^Όχι ακόμα/)).toBeVisible({ timeout: 15_000 });
  await expect(panel.getByText("Yes, you can afford it")).toHaveCount(0);
});

test("business offers show yearly savings and a quote request is marked requested", async ({ page, request }) => {
  await connect(request);
  await page.goto("/offers");
  await expect(page.getByRole("heading", { level: 2, name: /a year you could keep/ })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText(/Demo catalogue/).first()).toBeVisible();
  const ask = page.getByRole("button", { name: "Ask for prices" }).first();
  const title = await page.getByRole("listitem").filter({ has: ask }).first().getByRole("heading").textContent();
  const card = () => page.getByRole("listitem").filter({ has: page.getByRole("heading", { name: title ?? "", exact: true }) });
  await card().getByRole("button", { name: "Ask for prices" }).click();
  // The same "Do this now?" dialog as every other decision.
  await page.getByRole("dialog", { name: "Do this now?" }).getByRole("button", { name: "Yes, do it" }).click();
  await expect(card().getByRole("status")).toContainText("Asked for prices via Jinius");
  await expect(page.getByRole("heading", { level: 2, name: /Waiting for prices/ })).toBeVisible();
});

test("compare prices lists oven offers with the best value marked", async ({ page, request }) => {
  await connect(request);
  await page.goto("/offers#compare");
  const search = page.getByRole("search");
  await search.getByRole("searchbox", { name: "What do you want to buy?" }).fill("oven");
  await search.getByRole("button", { name: "Compare" }).click();
  await expect(page.getByText(/offers for “oven”/).first()).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("Best value", { exact: true }).filter({ visible: true })).toHaveCount(1);
  await axe(page);
});

test("a personal-only account hides the business side", async ({ page, request }, info) => {
  await connect(request);
  const profile = await (await request.get(`${API}/profile`)).json();
  const body = Object.fromEntries(Object.entries(profile).filter(([k]) => !["name_el", "saved", "updated_at"].includes(k)));
  expect((await request.put(`${API}/profile`, { data: { ...body, account_type: "personal" } })).ok()).toBeTruthy();
  try {
    await page.goto("/");
    await expect(page).toHaveURL(/\/personal$/, { timeout: 15_000 });
    await expect(page.getByRole("heading", { level: 1 })).toContainText("Maria", { timeout: 15_000 });
    if (info.project.name === "mobile") await page.getByRole("button", { name: "Menu" }).click();
    await expect(page.getByRole("group", { name: "Switch between business and personal" })).toHaveCount(0);
    await expect(page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Better deals" })).toBeVisible();
    await expect(page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Cash flow" })).toHaveCount(0);
    await page.goto("/cashflow");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("This is a business page");
    await expect(page.getByRole("link", { name: "Open Settings" })).toBeVisible();
  } finally {
    // /demo/reset deletes the profile, so the account type goes back to "both".
    await request.post(`${API}/demo/reset`);
  }
  expect((await (await request.get(`${API}/profile`)).json()).account_type ?? "both").toBe("both");
});
