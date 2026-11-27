import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

// Smart loans (docs/smart-loans-and-partner-apis.md): cash first, Bank of Cyprus options, the grade,
// consent, the bank's answer, accept. And the bank's side: the partner portal at /partner/boc.
const API = process.env.E2E_API_URL ?? "http://localhost:8000";
const SHOTS = process.env.SCREENSHOT_DIR;
const KEY = "dev-boc-partner-key";

async function connect(request: APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
}

async function closeTheGap(request: APIRequestContext) {
  for (const p of await (await request.post(`${API}/agents/run`)).json()) await request.post(`${API}/proposals/${p.id}/approve`);
  const offer = (await (await request.get(`${API}/proposals`)).json()).find((p: { kind: string; status: string }) => p.kind === "financing.offer" && p.status === "proposed");
  if (offer) await request.post(`${API}/proposals/${offer.id}/approve`);
}

async function shot(page: Page, name: string, project: string) {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}-${project}.png`, fullPage: true });
}

/** Step 2 → 3 → 4 of the loan flow: on to the options (or "spread the cost" when cash is advised), then Next. */
async function toOptions(page: Page, el = false) {
  await page.getByRole("button", { name: el ? /Δείτε πώς θα το αποπληρώσετε|σε δόσεις/ : /See how to pay it back|spread the cost/ }).click();
}
async function toSend(page: Page, el = false) {
  await page.getByRole("button", { name: el ? "Επόμενο" : "Next", exact: true }).click();
}

async function greek(page: Page) {
  await page.addInitScript(() => window.localStorage.setItem("pyxis.lang", "el"));
}

test("the loan form is step 1 of 4 and Back keeps what you typed", async ({ page, request }) => {
  await connect(request);
  await page.goto("/personal/loans");
  await expect(page.getByText("Step 1 of 4")).toBeVisible({ timeout: 20_000 });
  await page.getByLabel("What is it?").fill("Laptop");
  await page.getByLabel("How much does it cost? (€)").fill("2500");
  await page.getByRole("button", { name: "Check" }).click();
  await expect(page.getByText("Step 2 of 4")).toBeVisible({ timeout: 20_000 });
  await page.getByRole("button", { name: "Back", exact: true }).click();
  await expect(page.getByText("Step 1 of 4")).toBeVisible();
  await expect(page.getByLabel("What is it?")).toHaveValue("Laptop");
  await expect(page.getByLabel("How much does it cost? (€)")).toHaveValue("2500");
});

test("Personal: a laptop on a Bank of Cyprus loan, from quote to accepted", async ({ page, request }, info) => {
  await connect(request);
  const quote = await (await request.post(`${API}/loans/quote`, { data: { workspace: "personal", purpose: "Laptop", amount_cents: 250000 } })).json();
  const best = quote.options.find((o: { id: string }) => o.id === quote.recommended_option_id);

  await page.goto("/personal/loans?purpose=Laptop&amount=250000");
  await expect(page.getByRole("heading", { name: "Can you pay cash?" })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByRole("heading", { name: quote.affordability.headline_en })).toBeVisible();
  // One step per screen: "Step 2 of 4", then the options, then the grade and Send.
  await expect(page.getByText("Step 2 of 4")).toBeVisible();
  await page.waitForLoadState("networkidle");
  await axe(page);
  await noOverflow(page);
  await toOptions(page);
  await expect(page.getByText("Step 3 of 4")).toBeVisible();
  const options = page.getByRole("radiogroup", { name: "Choose how to pay it back" }).getByRole("radio");
  await expect(options).toHaveCount(quote.options.length);
  await expect(page.getByRole("radio", { checked: true })).toContainText(best.summary_en.split(". ")[0]);
  await toSend(page);
  // The grade in one sentence; the APR stays in the details
  await expect(page.getByText("Step 4 of 4")).toBeVisible();
  await expect(page.getByText(best.risk.headline_en).first()).toBeVisible();
  await page.waitForLoadState("networkidle");
  await axe(page);
  await noOverflow(page);
  await shot(page, "loans-personal-quote", info.project.name);

  await page.getByRole("button", { name: "Send to Bank of Cyprus" }).click();
  const dialog = page.getByRole("dialog", { name: "Send this to Bank of Cyprus?" });
  await expect(dialog).toBeVisible();
  for (const item of quote.shared.en) await expect(dialog.getByText(item)).toBeVisible();
  await expect(dialog.getByText(quote.shared.not_shared_en)).toBeVisible();
  await axe(page);
  await shot(page, "loans-personal-consent", info.project.name);
  await dialog.getByRole("button", { name: "Yes, send it" }).click();

  await expect(page.getByRole("heading", { name: /Bank of Cyprus said yes/ })).toBeVisible({ timeout: 20_000 });
  await shot(page, "loans-personal-decision", info.project.name);
  await page.getByRole("button", { name: "Accept the offer" }).click();
  await page.getByRole("button", { name: "Yes, accept" }).click();
  await expect(page.getByRole("heading", { name: "Done. The loan and its repayments are in your plan." })).toBeVisible();
  await shot(page, "loans-personal-accepted", info.project.name);

  const apps = (await (await request.get(`${API}/loans/applications?workspace=personal`)).json()).applications;
  expect(apps[0].status).toBe("accepted");
  const upcoming = (await (await request.get(`${API}/personal/overview`)).json()).upcoming;
  expect(upcoming.some((u: { label: string; amount_cents: number }) => u.label.includes("Bank of Cyprus loan") && u.amount_cents === -apps[0].decision.monthly_cents)).toBe(true);
});

test("Business: the oven, pre-approved after the plan; the forecast moves only on accept", async ({ page, request }, info) => {
  await connect(request);
  await closeTheGap(request);
  const before = (await (await request.get(`${API}/forecast`)).json()).summary;
  await page.goto("/loans?purpose=Deck%20oven&amount=650000");
  await expect(page.getByRole("heading", { name: "Can you pay cash?" })).toBeVisible({ timeout: 20_000 });
  await toOptions(page);
  await toSend(page);
  await page.getByRole("button", { name: "Send to Bank of Cyprus" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Yes, send it" }).click();
  await expect(page.getByRole("heading", { name: /Bank of Cyprus said yes/ })).toBeVisible({ timeout: 20_000 });
  expect((await (await request.get(`${API}/forecast`)).json()).summary).toEqual(before);
  await page.getByRole("button", { name: "Accept the offer" }).click();
  await page.getByRole("button", { name: "Yes, accept" }).click();
  await expect(page.getByRole("link", { name: "See my cash flow" })).toBeVisible();
  await shot(page, "loans-business-accepted", info.project.name);
  const after = (await (await request.get(`${API}/forecast`)).json()).summary;
  expect(after.lowest_balance_cents).not.toBe(before.lowest_balance_cents);
});

test("Greek: the loan quote reads in Greek and passes axe", async ({ page, request }, info) => {
  await connect(request);
  await greek(page);
  await page.goto("/personal/loans?purpose=Laptop&amount=250000");
  await expect(page.getByRole("heading", { name: "Μπορείτε να πληρώσετε μετρητά;" })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("Βήμα 2 από 4")).toBeVisible();
  await toOptions(page, true);
  await toSend(page, true);
  await expect(page.getByRole("button", { name: "Αποστολή στην Τράπεζα Κύπρου" })).toBeVisible();
  await page.waitForLoadState("networkidle");
  await axe(page);
  await noOverflow(page);
  await shot(page, "loans-personal-quote-el", info.project.name);
});

test("Partner portal: a credit officer decides by hand and the customer sees it", async ({ page, request }, info) => {
  await connect(request);
  const q = await (await request.post(`${API}/loans/quote`, { data: { workspace: "personal", purpose: "Laptop", amount_cents: 250000 } })).json();
  const app = await (await request.post(`${API}/loans/applications`, { data: { workspace: "personal", quote_id: q.id, option_id: q.recommended_option_id, consent: true } })).json();
  // The officer opens it at once, so the demo auto-decision stands back.
  await request.get(`${API}/partner/v1/boc/applications/${app.id}`, { headers: { "X-Partner-Key": KEY } });

  await page.goto("/partner/boc");
  await expect(page.getByText("Partner portal (demo)")).toBeVisible();
  await page.getByLabel("Partner key").fill("wrong");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("That key doesn't open the Bank of Cyprus queue.")).toBeVisible();
  await page.getByLabel("Partner key").fill(KEY);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: app.ref }).click();
  await expect(page.getByRole("heading", { name: new RegExp(app.ref) })).toBeVisible();
  await page.waitForLoadState("networkidle");
  await axe(page);
  await shot(page, "portal-detail", info.project.name);

  await page.getByRole("radio", { name: "Conditional" }).click();
  await page.getByLabel("Amount (€)").fill("2000");
  await page.getByLabel("Conditions (one per line)").fill("Latest 3 payslips");
  await page.getByLabel("Reason").fill("Regular salary; a smaller amount");
  await page.getByRole("button", { name: "Send decision" }).click();
  await expect(page.getByRole("heading", { name: /Decision: conditional/ })).toBeVisible();
  await shot(page, "portal-decided", info.project.name);

  // Greek portal passes axe too
  await page.getByRole("button", { name: "Switch language to Greek" }).click();
  await expect(page.getByText("Πύλη συνεργατών (επίδειξη)")).toBeVisible();
  await axe(page);

  const seen = await (await request.get(`${API}/loans/applications/${app.id}`)).json();
  expect(seen.decision.amount_cents).toBe(200000);
  expect(seen.decision.by).toBe("partner:boc");
  await page.goto(`/personal/loans?application=${app.id}`);
  await page.evaluate(() => window.localStorage.setItem("pyxis.lang", "en"));
  await page.reload();
  await expect(page.getByRole("heading", { name: "Bank of Cyprus said yes, with conditions" })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("Latest 3 payslips")).toBeVisible();
  await shot(page, "loans-customer-conditional", info.project.name);
});
