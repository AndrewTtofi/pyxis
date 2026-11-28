// Builds docs/demo/pyxis-demo.mp4 from a recording made by record.mjs: the web app (left, ~2/3) and the iPhone
// (right) on the Pyxis ink background, a caption bar per step, "Web" / "iPhone" labels, the wordmark, tap
// markers on the iPhone and a closing card. Overlays are rendered with Playwright (Chromium), the video with
// ffmpeg (H.264, yuv420p, 30 fps, no audio, faststart). Also writes web/public/pitch/demo.mp4 and
// demo-poster.jpg. CC BY-SA 4.0.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { FINAL, STEP_OF } from "./captions.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");
const require = createRequire(path.join(ROOT, "web/package.json"));
const { chromium } = require("@playwright/test");

const OUT = process.env.OUT ?? path.join(HERE, "out");
const BUILD = path.join(OUT, "build");
const FINAL_MP4 = path.join(ROOT, "docs/demo/pyxis-demo.mp4");
const PUBLIC_MP4 = path.join(ROOT, "web/public/pitch/demo.mp4");
const POSTER = path.join(ROOT, "web/public/pitch/demo-poster.jpg");
const FINAL_CARD_S = 2;

// Layout (1920×1080).
const INK = "#0b2a30";
const WEB = { x: 76, y: 240, w: 1200, h: 750 }; // the browser's content area (1440×900 scaled)
const WEB_FRAME = { x: 60, y: 196, w: 1232, h: 810, r: 18 };
const PHONE = { x: 1415, y: 214, w: 382, h: 830, r: 56 }; // the simulator screen (1206×2622 scaled)
const PHONE_FRAME = { x: 1401, y: 200, w: 410, h: 858, r: 68 };

const tl = JSON.parse(fs.readFileSync(path.join(OUT, "timeline.json"), "utf8"));
// One step dot per step that is in this recording.
const STEPS = [...new Set(tl.segs.map((s) => STEP_OF[s.id]))];
fs.rmSync(BUILD, { recursive: true, force: true });
fs.mkdirSync(BUILD, { recursive: true });

const ff = (args) => execFileSync("ffmpeg", ["-hide_banner", "-loglevel", "error", "-y", ...args], { stdio: "inherit" });

// --- 1. Constant-frame-rate sources -----------------------------------------------------------------
const webStart = tl.frames[0].ts;
{
  const lines = ["ffconcat version 1.0"];
  tl.frames.forEach((f, i) => {
    const next = tl.frames[i + 1]?.ts ?? f.ts + 2;
    lines.push(`file '${path.join(OUT, "web-frames", f.file)}'`, `duration ${Math.max(0.001, next - f.ts).toFixed(4)}`);
  });
  lines.push(`file '${path.join(OUT, "web-frames", tl.frames.at(-1).file)}'`);
  fs.writeFileSync(path.join(BUILD, "web.ffconcat"), lines.join("\n"));
  ff(["-f", "concat", "-safe", "0", "-i", path.join(BUILD, "web.ffconcat"),
      "-vf", `fps=30,scale=${WEB.w}:${WEB.h}:flags=lanczos,format=yuv420p`, "-c:v", "libx264", "-crf", "12", "-preset", "fast",
      path.join(BUILD, "web.mp4")]);
}
ff(["-i", path.join(OUT, "phone.mp4"),
    "-vf", `fps=30,scale=${PHONE.w}:${PHONE.h}:flags=lanczos,format=yuv420p`, "-c:v", "libx264", "-crf", "12", "-preset", "fast",
    path.join(BUILD, "phone.mp4")]);

// --- 2. Overlays ------------------------------------------------------------------------------------
const rr = ({ x, y, w, h, r }) =>
  `M${x + r} ${y}H${x + w - r}A${r} ${r} 0 0 1 ${x + w} ${y + r}V${y + h - r}A${r} ${r} 0 0 1 ${x + w - r} ${y + h}` +
  `H${x + r}A${r} ${r} 0 0 1 ${x} ${y + h - r}V${y + r}A${r} ${r} 0 0 1 ${x + r} ${y}Z`;
const logo = pathToFileURL(path.join(BUILD, "wordmark.png")).href;
execFileSync("rsvg-convert", ["-h", "160", "-o", path.join(BUILD, "wordmark.png"), path.join(ROOT, "docs/brand/logo-v3/f1-lockup-dark.svg")]);

const FONT = `<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Commissioner:wght@500;600;700&display=block" rel="stylesheet">`;
const BASE_CSS = `*{margin:0;padding:0;box-sizing:border-box}html,body{width:1920px;height:1080px;background:transparent;overflow:hidden;
  font-family:Commissioner,-apple-system,"Helvetica Neue",Arial,sans-serif;-webkit-font-smoothing:antialiased}`;

function overlayHtml(caption, stepIndex) {
  const dots = STEPS.map((_, i) =>
    `<span style="display:inline-block;width:${i === stepIndex ? 34 : 12}px;height:12px;border-radius:6px;margin-left:10px;background:${i === stepIndex ? "#e08a4a" : i < stepIndex ? "#5fa79c" : "#2d5057"}"></span>`).join("");
  return `<!doctype html><html><head><meta charset="utf-8">${FONT}<style>${BASE_CSS}
  .cap{position:absolute;left:0;top:0;width:1920px;height:124px;background:#0f343b;border-bottom:3px solid #c0692d;display:flex;align-items:center;padding:0 60px}
  .cap p{flex:1;color:#fff;font-size:44px;font-weight:700;letter-spacing:-0.2px;line-height:1.1}
  .label{position:absolute;top:150px;color:#a9cbc5;font-size:26px;font-weight:600;letter-spacing:.3px}
  .logo{position:absolute;left:60px;top:1022px;height:42px}
  </style></head><body>
  <svg width="1920" height="1080" style="position:absolute;left:0;top:0">
    <path fill="${INK}" fill-rule="evenodd" d="M0 0H1920V1080H0Z ${rr(WEB_FRAME)} ${rr(PHONE_FRAME)}"/>
    <path fill="#e7edeb" fill-rule="evenodd" d="${rr(WEB_FRAME)} ${rr({ ...WEB, r: 6 })}"/>
    <circle cx="${WEB_FRAME.x + 26}" cy="${WEB_FRAME.y + 22}" r="7" fill="#d9776b"/>
    <circle cx="${WEB_FRAME.x + 50}" cy="${WEB_FRAME.y + 22}" r="7" fill="#e2b65a"/>
    <circle cx="${WEB_FRAME.x + 74}" cy="${WEB_FRAME.y + 22}" r="7" fill="#7bb37a"/>
    <rect x="${WEB_FRAME.x + 420}" y="${WEB_FRAME.y + 9}" width="392" height="26" rx="13" fill="#d6dfdc"/>
    <text x="${WEB_FRAME.x + 616}" y="${WEB_FRAME.y + 28}" text-anchor="middle" font-size="16" fill="#4d6b68" font-family="Commissioner,-apple-system,sans-serif">Pyxis · web app</text>
    <path fill="#15191b" fill-rule="evenodd" d="${rr(PHONE_FRAME)} ${rr(PHONE)}"/>
    <path fill="none" stroke="#3b4a4e" stroke-width="2" d="${rr(PHONE_FRAME)}"/>
  </svg>
  <div class="cap"><p>${caption}</p><div>${dots}</div></div>
  <div class="label" style="left:${WEB_FRAME.x}px">Web</div>
  <div class="label" style="left:${PHONE_FRAME.x}px;width:${PHONE_FRAME.w}px;text-align:center">iPhone</div>
  <img class="logo" src="${logo}">
  </body></html>`;
}

const finalHtml = `<!doctype html><html><head><meta charset="utf-8">${FONT}<style>${BASE_CSS}
  body{background:${INK};display:flex;flex-direction:column;align-items:center;justify-content:center;gap:56px}
  img{height:120px} p{color:#fff;font-size:68px;font-weight:700;letter-spacing:-0.5px} .sub{color:#a9cbc5;font-size:32px;font-weight:500;margin-top:-30px}
  </style></head><body><img src="${logo}"><p>${FINAL}</p><p class="sub">An AI CFO for every SME, on Bank of Cyprus and Jinius.</p></body></html>`;

const tapHtml = `<!doctype html><html><head><style>html,body{margin:0;width:84px;height:84px;background:transparent}</style></head><body>
  <div style="width:72px;height:72px;margin:6px;border-radius:50%;background:rgba(255,255,255,.35);border:4px solid #fff;box-shadow:0 0 12px rgba(0,0,0,.35)"></div></body></html>`;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
async function render(html, file, size) {
  const htmlFile = path.join(BUILD, file.replace(/\.png$/, ".html"));
  fs.writeFileSync(htmlFile, html);
  if (size) await page.setViewportSize(size);
  await page.goto(pathToFileURL(htmlFile).href);
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(150);
  await page.screenshot({ path: path.join(BUILD, file), omitBackground: true });
}
for (const [i, s] of tl.segs.entries()) await render(overlayHtml(s.caption, STEPS.indexOf(STEP_OF[s.id])), `overlay-${i}.png`);
await render(finalHtml, "final.png");
await render(tapHtml, "tap.png", { width: 84, height: 84 });
await browser.close();

// --- 3. One clip per segment ------------------------------------------------------------------------------
const clips = [];
const taps = tl.events.filter((e) => e.x != null);
let outT = 0;
const timeline = [];
for (const [i, s] of tl.segs.entries()) {
  const dur = s.end - s.start;
  const tapsHere = taps.filter((e) => e.t >= s.start - 0.2 && e.t < s.end);
  let chain = `[0][w]overlay=${WEB.x}:${WEB.y}:eof_action=repeat[a];[a][p]overlay=${PHONE.x}:${PHONE.y}:eof_action=repeat[b];[b][3]overlay=0:0[c0]`;
  tapsHere.forEach((e, k) => {
    // The test reports the tap 0.45 s before it taps; show the marker around the tap itself.
    const a = (e.t - s.start + 0.3).toFixed(2);
    const b = (e.t - s.start + 1.0).toFixed(2);
    const x = Math.round(PHONE.x + e.x * PHONE.w - 42);
    const y = Math.round(PHONE.y + e.y * PHONE.h - 42);
    chain += `;[c${k}][4]overlay=${x}:${y}:enable='between(t,${a},${b})'[c${k + 1}]`;
  });
  const last = `c${tapsHere.length}`;
  const file = path.join(BUILD, `clip-${i}.mp4`);
  ff([
    "-f", "lavfi", "-i", `color=c=${INK}:s=1920x1080:r=30:d=${dur.toFixed(3)}`,
    "-ss", (s.start - webStart).toFixed(3), "-t", dur.toFixed(3), "-i", path.join(BUILD, "web.mp4"),
    "-ss", (s.start - tl.phoneStart).toFixed(3), "-t", dur.toFixed(3), "-i", path.join(BUILD, "phone.mp4"),
    "-loop", "1", "-i", path.join(BUILD, `overlay-${i}.png`),
    "-loop", "1", "-i", path.join(BUILD, "tap.png"),
    "-filter_complex", `[1]setpts=PTS-STARTPTS[w];[2]setpts=PTS-STARTPTS[p];${chain};[${last}]format=yuv420p[v]`,
    "-map", "[v]", "-t", dur.toFixed(3), "-r", "30", "-c:v", "libx264", "-crf", "14", "-preset", "fast", file,
  ]);
  clips.push(file);
  timeline.push({ id: s.id, from: +outT.toFixed(2), to: +(outT + dur).toFixed(2), caption: s.caption });
  outT += dur;
}
{
  const file = path.join(BUILD, "clip-final.mp4");
  ff(["-loop", "1", "-framerate", "30", "-t", String(FINAL_CARD_S), "-i", path.join(BUILD, "final.png"),
      "-vf", "fade=in:st=0:d=0.4,format=yuv420p", "-r", "30", "-c:v", "libx264", "-crf", "14", "-preset", "fast", file]);
  clips.push(file);
  timeline.push({ id: "final", from: +outT.toFixed(2), to: +(outT + FINAL_CARD_S).toFixed(2), caption: FINAL });
}

// --- 4. The final file --------------------------------------------------------------------------------------
fs.writeFileSync(path.join(BUILD, "clips.txt"), clips.map((c) => `file '${c}'`).join("\n"));
fs.mkdirSync(path.dirname(FINAL_MP4), { recursive: true });
ff(["-f", "concat", "-safe", "0", "-i", path.join(BUILD, "clips.txt"),
    "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-maxrate", "3200k", "-bufsize", "6400k",
    "-pix_fmt", "yuv420p", "-r", "30", "-profile:v", "high", "-movflags", "+faststart", "-an", FINAL_MP4]);
fs.copyFileSync(FINAL_MP4, PUBLIC_MP4);
const posterAt = timeline.find((t) => t.id === "applied") ?? timeline[0];
ff(["-ss", (posterAt.to - 1).toFixed(2), "-i", FINAL_MP4, "-frames:v", "1", "-q:v", "3", POSTER]);
fs.writeFileSync(path.join(OUT, "video-timeline.json"), JSON.stringify(timeline, null, 2));
console.log(timeline.map((t) => `${t.from.toFixed(1).padStart(5)}–${t.to.toFixed(1).padStart(5)} s  ${t.id}: ${t.caption}`).join("\n"));
console.log(`→ ${FINAL_MP4} (${(fs.statSync(FINAL_MP4).size / 1e6).toFixed(1)} MB)`);
