import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

// Accessibility (WCAG 2.1 AA via axe) and layout overflow on the demo's key screens.
async function noOverflow(page: Page) {
  const problems = await page.evaluate(() => {
    const vw = document.documentElement.clientWidth;
    const bad: string[] = [];
    if (document.documentElement.scrollWidth > vw) bad.push(`page scrolls sideways (${document.documentElement.scrollWidth}px)`);
    for (const el of Array.from(document.querySelectorAll("main *, header *, footer *"))) {
      if (el.closest("svg") || el.closest(".recharts-responsive-container")) continue;
      const cs = getComputedStyle(el);
      if (cs.display === "inline") continue;
      const spills = el.scrollWidth > el.clientWidth + 1 && !["auto", "scroll", "hidden", "clip"].includes(cs.overflowX);
      if (spills && cs.textOverflow !== "ellipsis") bad.push(`${el.tagName} "${(el.textContent ?? "").slice(0, 30)}"`);
    }
    return bad.slice(0, 5);
  });
  expect(problems).toEqual([]);
}

async function axe(page: Page) {
  const res = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect(res.violations.map((v) => `${v.id}: ${v.nodes[0]?.target.join(" ")}`)).toEqual([]);
}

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
