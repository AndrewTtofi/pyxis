import { expect, test } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

for (const lang of ["en", "el"]) {
  test(`landing and dashboard are accessible and don't overflow (${lang})`, async ({ page, request }) => {
    await request.post(`${API}/demo/reset`);
    await page.addInitScript((l) => localStorage.setItem("tameio.lang", l), lang);
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await noOverflow(page);
    await axe(page);

    await page.getByRole("button", { name: /Connect Bank of Cyprus|Σύνδεση με Τράπεζα Κύπρου/ }).click();
    await expect(page.getByRole("button", { name: /Approve all|Έγκριση όλων/ })).toBeVisible({ timeout: 15_000 });
    await noOverflow(page);
    await axe(page);

    await page.getByRole("button", { name: /Approve all|Έγκριση όλων/ }).click();
    await expect(page.getByRole("button", { name: /Apply in one tap|Αίτηση με ένα άγγιγμα/ })).toBeVisible({ timeout: 15_000 });
    await page.getByRole("button", { name: /Show as table|Προβολή ως πίνακας/ }).click();
    await noOverflow(page);
    await axe(page);
  });
}

test("pitch deck has no overflow on any slide", async ({ page }) => {
  for (let i = 1; i <= 10; i++) {
    await page.goto(`/pitch#${i}`);
    await page.reload();
    await noOverflow(page);
  }
});
