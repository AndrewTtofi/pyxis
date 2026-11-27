import { expect, test } from "@playwright/test";

import { axe, noOverflow } from "./helpers";

const API = process.env.E2E_API_URL ?? "http://localhost:8000";

// The public front page (before a bank is connected): Bank of Cyprus and Jinius up front, the staged
// conversation, the calls to action, accessible and without sideways scroll at phone and desktop width.
test.beforeEach(async ({ request }) => {
  await request.post(`${API}/demo/reset`);
});

const COPY = {
  en: {
    h1: "The AI CFO that runs on Bank of Cyprus and Jinius.",
    connect: "Connect Bank of Cyprus",
    demo: "Try the demo",
    upload: "Upload statement",
    approve: "Approve",
    approved: /Approved in this example/,
    chat: /Maria, who runs a bakery/,
  },
  el: {
    h1: "Η οικονομική διευθύντρια με AI που δουλεύει με Τράπεζα Κύπρου και Jinius.",
    connect: "Σύνδεση με Τράπεζα Κύπρου",
    demo: "Δοκιμάστε την επίδειξη",
    upload: "Ανέβασμα κίνησης",
    approve: "Έγκριση",
    approved: /Εγκρίθηκε σε αυτό το παράδειγμα/,
    chat: /η Μαρία, που έχει φούρνο/,
  },
} as const;

for (const lang of ["en", "el"] as const) {
  test(`the landing leads with Bank of Cyprus and Jinius (${lang})`, async ({ page }) => {
    const c = COPY[lang];
    await page.addInitScript((l) => localStorage.setItem("pyxis.lang", l), lang);
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(c.h1);
    // No app chrome before connecting.
    await expect(page.getByRole("navigation", { name: /^(Main|Κύρια)$/ })).toHaveCount(0);

    // Exactly one "Connect Bank of Cyprus" button (the demo test clicks it by name).
    await expect(page.getByRole("button", { name: c.connect })).toHaveCount(1);
    await expect(page.getByRole("button", { name: c.demo }).first()).toBeVisible();
    await expect(page.getByRole("link", { name: c.upload }).last()).toHaveAttribute("href", "/import");

    // The conversation: the owner asks in Greek, Pyxis answers, the proposal can be approved (example only).
    const chat = page.getByRole("figure", { name: c.chat });
    await expect(chat.getByText("Θα μου φτάσουν τα μετρητά μέχρι τον Φεβρουάριο;")).toBeVisible();
    await expect(chat.getByRole("img")).toBeVisible();
    await chat.getByRole("button", { name: c.approve, exact: true }).click();
    await expect(chat.getByRole("status")).toHaveText(c.approved);

    // Partners as plain text, with the hackathon line.
    await expect(page.getByText(lang === "en" ? "Built for BoC Fintech Hackathon 7.0" : "Φτιάχτηκε για το BoC Fintech Hackathon 7.0").first()).toBeVisible();
    await axe(page);
  });
}

for (const [width, height] of [[390, 844], [1440, 900]]) {
  test(`the landing has no sideways scroll at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    for (const lang of ["en", "el"]) {
      await page.addInitScript((l) => localStorage.setItem("pyxis.lang", l), lang);
      await page.goto("/");
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await noOverflow(page);
    }
  });
}

test("with reduced motion the hero shows its final state at once", async ({ browser, baseURL }) => {
  const ctx = await browser.newContext({ baseURL, reducedMotion: "reduce" });
  const page = await ctx.newPage();
  await page.goto("/");
  const chat = page.getByTestId("landing-chat");
  await expect(chat).toBeVisible();
  // No waiting for the sequence: the proposal is already fully visible.
  const approve = chat.getByRole("button", { name: "Approve", exact: true });
  await expect(approve).toBeVisible({ timeout: 1_000 });
  const opacities = await chat.locator("li").evaluateAll((els) => els.map((el) => getComputedStyle(el).opacity));
  expect(opacities.every((o) => o === "1")).toBe(true);
  await ctx.close();
});

test("Try the demo connects and opens Maria's briefing; the manage choice defaults to Both", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("radio", { name: /Both/ })).toBeChecked();
  await page.getByRole("button", { name: "Try the demo" }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Here's your day", { timeout: 15_000 });
});
