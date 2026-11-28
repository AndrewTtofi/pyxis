// usage: node render.mjs <html> <png> [width] [scale]
import { createRequire } from "node:module";
const require = createRequire(new URL("../../../../web/package.json", import.meta.url));
const { chromium } = require("@playwright/test");
const [html, png, w = "1400", scale = "2", sel = "body"] = process.argv.slice(2);
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: +w, height: 900 }, deviceScaleFactor: +scale });
await p.goto("file://" + html);
await p.evaluate(() => document.fonts.ready);
await p.waitForTimeout(300);
if (sel === "body") await p.screenshot({ path: png, fullPage: true });
else await p.locator(sel).screenshot({ path: png });
await b.close();
