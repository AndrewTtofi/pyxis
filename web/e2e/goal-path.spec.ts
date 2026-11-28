import { expect, test } from "@playwright/test";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

// The path to a goal: real numbers, the date with and without, and each step done after an explicit yes.
async function connect(request: import("@playwright/test").APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
}

test("a home goal's path: save, free up, Jinius and Bank of Cyprus", async ({ page, request }) => {
  await connect(request);
  const tpl = await (await request.get(`${API}/personal/goals/templates`)).json();
  const res = await request.post(`${API}/personal/goals/big`, {
    data: { template: "home", price_cents: 14_000_000, place: "Latsia", start_cents: tpl.start_cents },
  });
  const goal = await res.json();
  const path = await (await request.get(`${API}/personal/goals/${goal.id}/path`)).json();
  expect(path.reach.months_without).toBe(28);

  await page.goto("/personal/goals");
  await page.getByTestId(`path-link-${goal.id}`).click();
  await expect(page).toHaveURL(new RegExp(`/personal/goals/path\\?goal=${goal.id}$`));
  await expect(page.getByTestId("path-headline")).toContainText("€10,600 to go");
  await expect(page.getByTestId("path-without")).toContainText("April 2029");
  await expect(page.getByTestId("path-with")).toContainText(`${path.reach.months_sooner} months sooner`);
  await expect(page.getByTestId("path-progress")).toHaveText("0 of 4 steps done");

  // Step 1: Bank of Cyprus standing order, after "Do this now?".
  const save = page.getByTestId("path-step-save");
  await expect(save).toHaveAttribute("data-status", "next");
  await expect(save).toContainText("Bank of Cyprus");
  await save.getByRole("button", { name: /Yes, save €390 a month/ }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Yes, do it" }).click();
  await expect(save).toHaveAttribute("data-status", "done");

  // Step 2: free up money (Pyxis cuts + Jinius cheaper deals), one yes for all of them.
  const free = page.getByTestId("path-step-free_up");
  await expect(free).toHaveAttribute("data-status", "next");
  await expect(free.getByTestId("path-cuts")).toContainText("Jinius");
  await free.getByRole("button", { name: /Yes, free up/ }).click();
  await expect(page.getByRole("dialog")).toContainText("Bank of Cyprus");
  await page.getByRole("dialog").getByRole("button", { name: "Yes, do it" }).click();
  await expect(free).toHaveAttribute("data-status", "done");
  await expect(page.getByTestId("path-progress")).toHaveText("2 of 4 steps done");

  // Step 3: Jinius Marketplace, with Bank of Cyprus instalments.
  const jinius = page.getByTestId("path-step-jinius");
  await expect(jinius).toHaveAttribute("data-status", "next");
  await jinius.getByRole("button", { name: "See it on Jinius" }).click();
  await expect(jinius.getByTestId("marketplace-offers")).toBeVisible();

  // Step 4: the mortgage pre-approval opens the loans flow for this goal.
  const boc = page.getByTestId("path-step-boc");
  await boc.getByRole("button", { name: /Get pre-approved/ }).first().click();
  await expect(boc.getByRole("link", { name: "Get pre-approved for your mortgage" })).toHaveAttribute("href", new RegExp(`kind=mortgage.*goal=${goal.id}`));

  // The activity log has the proposals and the yes for each.
  const log = await (await request.get(`${API}/audit`)).json();
  const actions = log.map((e: { action: string }) => e.action);
  expect(actions).toContain("personal.standing_order.created");
  expect(actions).toContain("personal.goal_path.freed_up");
});

test("a simple goal links to its path from Save", async ({ page, request }) => {
  await connect(request);
  await page.goto("/personal/save#goals");
  await page.getByTestId("path-link-1").click();
  await expect(page.getByTestId("goal-path")).toBeVisible();
  await expect(page.getByTestId("path-afford")).toContainText("fits");
  await expect(page.getByTestId("path-step-boc")).toContainText("Only if you need it sooner");
});
