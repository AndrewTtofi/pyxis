// Records the side-by-side demo: the web app (Playwright, CDP screencast at 1440×900) and the iPhone app
// (simulator, `simctl io recordVideo`, driven by ios/PyxisUITests/DemoVideoUITests.swift) from one timeline.
// The two talk over a tiny HTTP control server: the iOS test polls GET /step and reports GET /ev?name=….
// Output (in $OUT, default scripts/demo-video/out): web-frames/*.jpg, phone.mp4, timeline.json.
// Then `node compose.mjs` builds the final video. See README.md. CC BY-SA 4.0.
import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { CAPTIONS } from "./captions.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");
const require = createRequire(path.join(ROOT, "web/package.json"));
const { chromium } = require("@playwright/test");

const API = process.env.API_URL ?? "http://localhost:8109";
const WEB = process.env.WEB_URL ?? "http://localhost:3109";
const CTRL_PORT = Number(process.env.CTRL_PORT ?? 8119);
const UDID = process.env.SIM_UDID;
const XCTESTRUN = process.env.XCTESTRUN;
const OUT = process.env.OUT ?? path.join(HERE, "out");
const WITH_GREEK = process.env.WITH_GREEK === "1"; // the optional step 6 (Ask Pyxis in Greek), ~15 s more
if (!UDID || !XCTESTRUN) throw new Error("Set SIM_UDID and XCTESTRUN (run.sh does this)");

const now = () => Date.now() / 1000;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const log = (...a) => console.log(`[${new Date().toISOString().slice(11, 19)}]`, ...a);

fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(path.join(OUT, "web-frames"), { recursive: true });

// --- Control server -------------------------------------------------------------------------------
let step = "idle";
const events = [];
const waiters = [];
http
  .createServer((req, res) => {
    const u = new URL(req.url, "http://x");
    if (u.pathname === "/step") return res.end(step);
    if (u.pathname === "/ev") {
      const ev = { name: u.searchParams.get("name"), t: now() };
      if (u.searchParams.has("x")) Object.assign(ev, { x: Number(u.searchParams.get("x")), y: Number(u.searchParams.get("y")) });
      events.push(ev);
      log("ios:", ev.name);
      for (const w of waiters.splice(0)) w();
      return res.end("ok");
    }
    res.statusCode = 404;
    res.end();
  })
  .listen(CTRL_PORT);

async function waitEv(name, timeoutS = 120) {
  const deadline = now() + timeoutS;
  while (!events.some((e) => e.name === name)) {
    if (now() > deadline) throw new Error(`Timed out waiting for iOS event ${name}`);
    await new Promise((r) => { waiters.push(r); setTimeout(r, 500); });
  }
}
function setStep(s) { step = s; log("step:", s); }

// --- Segments (each becomes one clip with one caption) ----------------------------------------------
const segs = [];
function seg(id) {
  const t = now();
  if (segs.length && segs.at(-1).end == null) segs.at(-1).end = t;
  if (id) segs.push({ id, caption: CAPTIONS[id], start: t, end: null });
  log("segment:", id ?? "(gap)");
}

// --- Web helpers -----------------------------------------------------------------------------------
const CURSOR = `
(() => {
  const add = () => {
    if (document.getElementById('demo-cursor')) return;
    const c = document.createElement('div');
    c.id = 'demo-cursor';
    let pos = { x: 1150, y: 830 };
    try { pos = JSON.parse(sessionStorage.getItem('demo-cursor') || '') || pos; } catch {}
    c.style.cssText = 'position:fixed;z-index:2147483647;pointer-events:none;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;background:rgba(192,105,45,.85);border:3px solid #fff;box-shadow:0 2px 10px rgba(0,0,0,.35);transition:left .8s cubic-bezier(.4,0,.2,1),top .8s cubic-bezier(.4,0,.2,1),transform .15s;left:'+pos.x+'px;top:'+pos.y+'px';
    document.documentElement.appendChild(c);
    window.__demoCursor = (x, y) => { c.style.left = x + 'px'; c.style.top = y + 'px'; sessionStorage.setItem('demo-cursor', JSON.stringify({ x, y })); };
    window.__demoPress = () => { c.style.transform = 'scale(.7)'; setTimeout(() => (c.style.transform = 'scale(1)'), 220); };
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', add); else add();
})();`;

async function cursorTo(page, locator) {
  const box = await locator.boundingBox();
  const x = box.x + box.width / 2;
  const y = box.y + box.height / 2;
  await page.evaluate(([x, y]) => window.__demoCursor?.(x, y), [x, y]);
  await sleep(900);
  return { x, y };
}
async function click(page, locator) {
  await cursorTo(page, locator);
  await page.evaluate(() => window.__demoPress?.());
  await sleep(150);
  await locator.click();
  await page.mouse.move(1438, 898); // keep the real (invisible) mouse off the charts' tooltips
}
async function smoothTo(page, locator, block = "center") {
  await locator.evaluate((el, block) => el.scrollIntoView({ behavior: "smooth", block }), block);
  await sleep(1300);
}
async function smoothTop(page) {
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
  await sleep(1300);
}

// --- Prepare: reset, connect, start the iOS test -------------------------------------------------------
log("reset + connect via the web");
const r = await fetch(`${API}/demo/reset`, { method: "POST" });
if (!r.ok) throw new Error(`reset failed: ${r.status}`);

const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
await context.addInitScript(CURSOR);
const page = await context.newPage();
await page.goto(WEB);
await page.getByRole("button", { name: "Connect Bank of Cyprus" }).click();
const h1 = page.getByRole("heading", { level: 1 });
await h1.filter({ hasText: "Maria" }).waitFor({ timeout: 30_000 });

log("starting the iOS test");
// Children are stopped on any exit, so a failed run never leaves a recorder or a test runner behind.
const children = [];
process.on("exit", () => { for (const c of children) if (c.exitCode == null) c.kill("SIGINT"); });
for (const sig of ["SIGINT", "SIGTERM"]) process.on(sig, () => process.exit(1));
process.on("unhandledRejection", (e) => { console.error(e); process.exit(1); });
const xcode = spawn(
  "xcodebuild",
  ["test-without-building", "-xctestrun", XCTESTRUN, "-destination", `id=${UDID}`,
   "-only-testing:PyxisUITests/DemoVideoUITests/testRecordDemoVideo"],
  {
    env: { ...process.env, TEST_RUNNER_PYXIS_RECORD: "1", TEST_RUNNER_PYXIS_CTRL_URL: `http://localhost:${CTRL_PORT}`, TEST_RUNNER_PYXIS_API_URL: API },
    stdio: ["ignore", fs.openSync(path.join(OUT, "xcodebuild.log"), "w"), "inherit"],
  },
);
children.push(xcode);
await waitEv("ready", 300);

// A fresh Home on the web, then start both recordings.
await page.goto(WEB);
await h1.filter({ hasText: "Maria" }).waitFor({ timeout: 30_000 });
await page.mouse.move(1438, 898);
await sleep(1500);

const phonePath = path.join(OUT, "phone.mp4");
const rec = spawn("xcrun", ["simctl", "io", UDID, "recordVideo", "--codec=h264", "--force", phonePath]);
children.push(rec);
let phoneStart = null;
await new Promise((resolve, reject) => {
  const onData = (d) => {
    if (!phoneStart && /Recording started/i.test(String(d))) { phoneStart = now(); resolve(); }
  };
  rec.stderr.on("data", onData);
  rec.stdout.on("data", onData);
  setTimeout(() => reject(new Error("simctl recordVideo did not start")), 20_000);
});

const cdp = await context.newCDPSession(page);
const frames = [];
cdp.on("Page.screencastFrame", async ({ data, metadata, sessionId }) => {
  const file = `f${String(frames.length).padStart(5, "0")}.jpg`;
  frames.push({ file, ts: metadata.timestamp ?? now() });
  fs.writeFile(path.join(OUT, "web-frames", file), Buffer.from(data, "base64"), () => {});
  await cdp.send("Page.screencastFrameAck", { sessionId }).catch(() => {});
});
await cdp.send("Page.startScreencast", { format: "jpeg", quality: 92, maxWidth: 1440, maxHeight: 900, everyNthFrame: 1 });
await sleep(1500);
// Nudge a repaint so the first screencast frame exists from the start.
await page.evaluate(() => window.__demoCursor?.(1150, 830));
await sleep(1000);

// --- The story ----------------------------------------------------------------------------------------
// About 75 s in total: each segment is the action, then a visible pause on its result (for a projector).

// 1. Both connected: Home on the web, the same briefing on the iPhone.
seg("home");
await sleep(5000);
const seeCash = page.getByRole("link", { name: "See your cash flow" });
await cursorTo(page, seeCash);
await sleep(3000);

// 2. Cash flow: €4,607 short on 12 February, the red dip. The iPhone scrolls to its chart.
seg("gap");
setStep("chart");
await click(page, seeCash);
await h1.filter({ hasText: "short on" }).waitFor({ timeout: 20_000 });
await sleep(1000);
await page.evaluate(() => window.__demoCursor?.(1232, 790)); // the red dip
await waitEv("chart-done");
await sleep(4000);

// 3. Approve all → €668; the iPhone refreshes and shows the same.
seg("approve");
const approve = page.getByRole("button", { name: /Approve all/ });
await smoothTo(page, approve);
await sleep(700);
await click(page, approve);
const applyBridge = page.getByRole("button", { name: "Apply in one tap" });
await applyBridge.waitFor({ timeout: 20_000 });
setStep("refresh-plan");
await sleep(500);
await smoothTop(page);
await cursorTo(page, h1);
await waitEv("refresh-plan-done");
await sleep(3500);

// 4. The Bank of Cyprus bridge, in one tap on the web; the iPhone refreshes.
seg("bridge");
await smoothTo(page, applyBridge);
await sleep(1000);
await click(page, applyBridge);
await page.getByText(/Approved\. .* will be paid into your account/).waitFor({ timeout: 20_000 });
setStep("refresh-bridge");
await sleep(1500);
await smoothTop(page);
await cursorTo(page, h1);
await waitEv("refresh-bridge-done");
await sleep(3000);

// 5. Now grow: +€19,087, the oven pays for itself in 9 months; apply on the iPhone, the web shows it.
seg("grow");
const grow = page.getByTestId("now-grow");
await smoothTo(page, grow, "center");
await cursorTo(page, grow.getByText("+€19,087").first());
await sleep(4500);
seg("applied");
setStep("grow");
await waitEv("grow-done", 60);
await sleep(300);
// The web refetches in place (the same event the app fires after any change), no reload.
await page.evaluate(() => window.dispatchEvent(new Event("pyxis:data-changed")));
const sentNote = page.getByTestId("now-grow-sent");
await sentNote.waitFor({ timeout: 20_000 });
await cursorTo(page, sentNote);
await sleep(3000);
await smoothTo(page, page.getByTestId("growth-path-chart"), "center");
await page.evaluate(() => window.__demoCursor?.(1180, 420));
await sleep(2500);

if (WITH_GREEK) {
  // (off camera) the iPhone relaunches in Greek.
  seg(null);
  setStep("greek");
  await waitEv("greek-ready", 120);
  await smoothTo(page, page.getByTestId("win-win-strip"), "center");
  await page.evaluate(() => window.__demoCursor?.(1180, 560));
  await sleep(800);
  // 6. Ask Pyxis in Greek on the iPhone; the web shows who wins.
  seg("greek");
  setStep("ask");
  await waitEv("ask-done", 60);
  await sleep(4000);
}
seg(null);
setStep("end");

// --- Stop ----------------------------------------------------------------------------------------------
await cdp.send("Page.stopScreencast").catch(() => {});
rec.kill("SIGINT");
await new Promise((r) => rec.on("exit", r));
await sleep(500);
await browser.close();
await Promise.race([new Promise((r) => xcode.on("exit", r)), sleep(60_000)]);
xcode.kill();

fs.writeFileSync(
  path.join(OUT, "timeline.json"),
  JSON.stringify({ phoneStart, frames, segs, events }, null, 2),
);
log(`done: ${frames.length} web frames, ${segs.length} segments → ${OUT}`);
process.exit(0);
