import { expect, test } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const ROUTES = ["/cashflow", "/invoices", "/agents", "/afford", "/reports", "/financing", "/brief", "/settings"];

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
  for (const route of ROUTES.filter((r) => r !== "/settings")) {
    await page.goto(route);
    await expect(page.getByRole("link", { name: "Go to overview" })).toBeVisible();
  }
});

test("navigation reaches every page", async ({ page, request }, info) => {
  await connect(request);
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("short on", { timeout: 15_000 });
  const pages: [string, string][] = [
    ["Cash flow", "/cashflow"],
    ["Invoices & bills", "/invoices"],
    ["Agents", "/agents"],
    ["Weekly brief", "/brief"],
    ["Can I afford it?", "/afford"],
    ["Reports", "/reports"],
    ["Financing", "/financing"],
    ["Settings", "/settings"],
    ["Overview", "/"],
  ];
  for (const [name, path] of pages) {
    if (info.project.name === "mobile") await page.getByRole("button", { name: "Menu" }).click();
    await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`${path}$`));
    if (info.project.name !== "mobile") {
      await expect(page.getByRole("navigation", { name: "Main" }).getByRole("link", { name, exact: true })).toHaveAttribute("aria-current", "page");
    }
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  }
});

for (const lang of ["en", "el"]) {
  test(`inner pages are accessible and don't overflow (${lang})`, async ({ page, request }) => {
    await connect(request);
    await page.addInitScript((l) => localStorage.setItem("tameio.lang", l), lang);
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
