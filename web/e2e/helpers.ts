import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

// Accessibility (WCAG 2.1 AA via axe) and layout overflow on the demo's key screens.
export async function noOverflow(page: Page) {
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

export async function axe(page: Page) {
  const res = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect(res.violations.map((v) => `${v.id}: ${v.nodes[0]?.target.join(" ")}`)).toEqual([]);
}
