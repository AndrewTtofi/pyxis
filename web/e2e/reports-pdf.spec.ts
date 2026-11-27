import { readFileSync } from "node:fs";

import { expect, test } from "@playwright/test";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

// Reports: "Download PDF" saves the server-rendered report (EN and EL).
async function connect(request: import("@playwright/test").APIRequestContext) {
  await request.post(`${API}/demo/reset`);
  const { authorize_url } = await (await request.post(`${API}/bank/connect`)).json();
  const params = new URL(authorize_url).searchParams;
  await request.post(`${API}/bank/callback`, {
    data: { code: params.get("code"), subscription_id: params.get("subscription_id"), state: params.get("state") },
  });
}

for (const [lang, label] of [
  ["en", "Download PDF"],
  ["el", "Λήψη PDF"],
] as const) {
  test(`downloads the report as a PDF (${lang})`, async ({ page, request }) => {
    await connect(request);
    await page.addInitScript((l) => window.localStorage.setItem("pyxis.lang", l), lang);
    await page.goto("/reports");
    const button = page.getByRole("button", { name: label });
    await expect(button).toBeVisible({ timeout: 15_000 });

    const [download] = await Promise.all([page.waitForEvent("download"), button.click()]);
    expect(download.suggestedFilename()).toMatch(/^pyxis-report-\d{4}-\d{2}-\d{2}\.pdf$/);
    const path = await download.path();
    const bytes = readFileSync(path);
    expect(bytes.subarray(0, 4).toString()).toBe("%PDF");
    expect(bytes.length).toBeGreaterThan(5_000);
    await expect(button).toBeEnabled();
    await expect(page.getByText(/Couldn.t create the PDF|Δεν ήταν δυνατή/)).toHaveCount(0);
  });
}
