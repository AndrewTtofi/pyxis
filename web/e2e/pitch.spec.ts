import { expect, test } from "@playwright/test";

import { noOverflow } from "./helpers";

test("pitch deck has no overflow on any slide", async ({ page }) => {
  await page.goto("/pitch#1");
  // Main slides count "1 / 10", the appendix follows: <main data-slide-count> holds the total, so every slide is checked.
  const total = Number(await page.locator("main[data-slide-count]").getAttribute("data-slide-count"));
  expect(total).toBeGreaterThan(10);
  for (let i = 1; i <= total; i++) {
    await page.goto(`/pitch#${i}`);
    await page.reload();
    await noOverflow(page);
  }
});
