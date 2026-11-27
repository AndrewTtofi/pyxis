import { expect, test, type APIRequestContext } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";
// Set SCREENSHOT_DIR to save pictures of the Grow section (for review; not needed in CI).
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

test("the growth plan shows honest numbers, a win-win, and applying changes nothing in the forecast", async ({ page, request }, info) => {
  await connect(request);
  // The growth plan is the "Grow" tab of Loans & growth (old /financing#grow links open it).
  await page.goto("/financing#grow");
  const grow = page.locator("section", { has: page.getByRole("heading", { level: 2, name: "Grow out of it" }) });
  await expect(grow.getByTestId("growth-headline")).toContainText("The oven pays for itself", { timeout: 15_000 });
  // Who gains, and the month-by-month chart, sit behind "more" so the plan stays short.
  await grow.locator("summary", { hasText: "Who gains" }).click();
  await expect(grow.getByRole("heading", { name: "For Bank of Cyprus" })).toBeVisible();
  await expect(grow.getByText("Interest income over the loans' terms")).toBeVisible();
  await expect(grow.getByTestId("lever-oven")).toContainText("BoC equipment loan");
  await expect(grow.getByTestId("lever-marketplace")).toContainText("Jinius Marketplace");
  await expect(grow.getByTestId("lever-suppliers")).toContainText("Jinius Tenders");

  // The table alternative to the chart
  await grow.locator("summary", { hasText: "See it month by month" }).click();
  await grow.getByText("Show the figures as a table").click();
  await expect(grow.getByRole("table")).toBeVisible();
  await expect(grow.getByRole("table").getByRole("row")).toHaveCount(14); // header + 12 months + total

  if (SHOTS && info.project.name === "desktop") await grow.screenshot({ path: `${SHOTS}/grow-desktop-en.png` });

  // Without the oven there is no loan to repay
  await grow.getByTestId("lever-oven").getByLabel("Include in the plan").uncheck();
  await expect(grow.getByText("The steps you picked don't need a loan.")).toBeVisible({ timeout: 10_000 });
  await grow.getByTestId("lever-oven").getByLabel("Include in the plan").check();
  await expect(grow.getByText("The steps you picked don't need a loan.")).toBeHidden({ timeout: 10_000 });

  const before = await (await request.get(`${API}/forecast`)).json();
  const proposals = await (await request.get(`${API}/proposals`)).json();

  await grow.getByRole("button", { name: "Apply for the growth plan" }).click();
  await expect(grow.getByText(/A business banker will call you within 2 working days/)).toBeVisible();
  await grow.getByRole("button", { name: "Send the application" }).click();
  await expect(grow.getByTestId("growth-sent")).toContainText("Application sent", { timeout: 15_000 });
  await expect(grow.getByTestId("growth-sent")).toContainText(/Reference GRW-/);

  const after = await (await request.get(`${API}/forecast`)).json();
  expect(after.summary).toEqual(before.summary);
  expect(await (await request.get(`${API}/proposals`)).json()).toEqual(proposals);
  const audit: { action: string; actor: string }[] = await (await request.get(`${API}/audit`)).json();
  expect(audit.some((e) => e.action === "growth.apply" && e.actor === "user")).toBe(true);

  await axe(page);
  await noOverflow(page);
});

test("the growth plan in Greek is accessible and wraps on a phone", async ({ page, request }, info) => {
  await connect(request);
  await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  await page.goto("/financing");
  await page.getByRole("tab", { name: "Ανάπτυξη" }).click();
  const grow = page.locator("section", { has: page.getByRole("heading", { level: 2, name: "Ανάπτυξη, όχι μόνο μπάλωμα" }) });
  await expect(grow.getByTestId("growth-headline")).toContainText("Ο φούρνος αποπληρώνει τον εαυτό του", { timeout: 15_000 });
  await grow.locator("summary", { hasText: "Ποιος κερδίζει" }).click();
  await expect(grow.getByRole("heading", { name: "Για την Τράπεζα Κύπρου" })).toBeVisible();
  await grow.locator("summary", { hasText: "Δείτε το μήνα με τον μήνα" }).click();
  await grow.getByText("Εμφάνιση των ποσών σε πίνακα").click();
  await grow.getByText("Πώς το υπολογίζουμε").click();
  await axe(page);
  await noOverflow(page);
  if (SHOTS && info.project.name === "mobile") await grow.screenshot({ path: `${SHOTS}/grow-mobile-el.png` });
});

// The overview's last beat: after the bridge, the 12-month view and "Now grow" (EN on desktop, EL on a phone).
test("the overview ends on growth: 12-month view, Now grow, win-win", async ({ page, request }, info) => {
  const el = info.project.name === "mobile";
  await connect(request);
  if (el) await page.addInitScript(() => localStorage.setItem("pyxis.lang", "el"));
  const shot = async (name: string) => {
    if (SHOTS) await page.screenshot({ path: `${SHOTS}/overview-${name}-${info.project.name}-${el ? "el" : "en"}.png`, fullPage: true });
  };

  await page.goto("/cashflow");
  await expect(page.getByTestId("why-dip")).toContainText(el ? "από την ανάπτυξη, όχι από πτώση" : "growth, not decline", {
    timeout: 15_000,
  });
  await expect(page.getByRole("button", { name: el ? "Επόμενες 90 μέρες" : "Next 90 days" })).toHaveAttribute("aria-pressed", "true");
  await shot("1-before-plan");

  // The plan and the bridge, approved through the API (the demo spec clicks them).
  for (const p of await (await request.get(`${API}/proposals`)).json()) {
    if (p.status === "proposed" && p.agent !== "financing") await request.post(`${API}/proposals/${p.id}/approve`);
  }
  const offer = (await (await request.post(`${API}/agents/run`)).json()).find((p: { agent: string }) => p.agent === "financing");
  await request.post(`${API}/proposals/${offer.id}/approve`);

  await page.reload();
  await expect(page.getByRole("button", { name: el ? "Επόμενοι 12 μήνες" : "Next 12 months" })).toHaveAttribute("aria-pressed", "true", {
    timeout: 15_000,
  });
  const grow = page.getByTestId("now-grow");
  await expect(grow).toBeVisible();
  await expect(page.getByTestId("growth-path-legend")).toContainText(el ? "αν κάνετε αίτηση" : "if you apply");
  await axe(page);
  await noOverflow(page);
  await shot("2-after-bridge");

  // The table alternative to the 12-month chart: header + one row per point
  await page.getByRole("button", { name: el ? "Εμφάνιση σε πίνακα" : "Show as table" }).first().click();
  await expect(page.locator("#forecast-chart").getByRole("table")).toBeVisible();
  await page.getByRole("button", { name: el ? "Απόκρυψη πίνακα" : "Hide table" }).click();

  await grow.getByRole("button", { name: el ? "Αίτηση για το πακέτο ανάπτυξης" : "Apply for the growth package" }).click();
  await grow.getByRole("button", { name: el ? "Αποστολή αίτησης" : "Send the application" }).click();
  await expect(grow.getByTestId("now-grow-sent")).toContainText(el ? "Η αίτηση στάλθηκε" : "Application sent", { timeout: 15_000 });
  await expect(page.getByTestId("growth-path-legend")).not.toContainText(el ? "αν κάνετε αίτηση" : "if you apply");
  await expect(page.getByTestId("win-win-strip")).toContainText(el ? "Για το Jinius" : "For Jinius");
  const app = await (await request.get(`${API}/financing/growth/application`)).json();
  expect(app.levers).toEqual(["oven", "marketplace", "suppliers"]);
  await axe(page);
  await noOverflow(page);
  await page.waitForTimeout(800); // the card scrolls the chart into view
  await page.mouse.move(0, 0); // no hover tooltip over the picture
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/overview-3-after-growth-viewport-${info.project.name}-${el ? "el" : "en"}.png` });
  await shot("3-after-growth");

  // "See the full plan" opens the Grow section on the Financing page
  await grow.getByRole("link", { name: el ? "Δείτε όλο το πλάνο" : "See the full plan" }).click();
  await expect(page).toHaveURL(/\/financing#grow$/);
});

test("the optional second counter from city data: off by default, adds to the plan when switched on", async ({ page, request }, info) => {
  await connect(request);
  await page.goto("/financing#grow");
  const grow = page.locator("section", { has: page.getByRole("heading", { level: 2, name: "Grow out of it" }) });
  await grow.locator("summary", { hasText: "a second counter" }).click();
  const counter = grow.getByTestId("lever-counter");
  await expect(counter).toContainText("From Nicosia city data", { timeout: 15_000 });
  await expect(counter.getByLabel("Include in the plan")).not.toBeChecked();
  // The default plan's figure, read from the API (the engine computes it from the history).
  const plan = await (await request.get(`${API}/financing/growth`)).json();
  const net = `€${Math.round(plan.summary.net_year_cents / 100).toLocaleString("en-US")}`;
  await expect(grow.getByTestId("growth-headline")).toContainText(net);
  await counter.getByLabel("Include in the plan").check();
  await expect(grow.getByTestId("growth-headline")).not.toContainText(net, { timeout: 10_000 });
  await expect(counter).toContainText("Fit-out €4,500");
  await counter.getByLabel(/OXI open-air market/).check();
  await expect(counter).toContainText("Stall at the OXI open-air market (every Wednesday)", { timeout: 10_000 });
  await axe(page);
  await noOverflow(page);
  if (SHOTS && info.project.name === "desktop") await grow.screenshot({ path: `${SHOTS}/grow-counter-desktop-en.png` });
});
