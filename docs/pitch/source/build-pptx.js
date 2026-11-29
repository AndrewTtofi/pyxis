// Pyxis investor pitch -> editable PowerPoint. Content mirrors web/app/pitch/deck.tsx; notes are read from it.
const fs = require("fs");
const path = require("path");
const sharp = require("sharp");
const pptxgen = require("pptxgenjs");

const REPO = path.resolve(__dirname, "../../..");
const OUT = process.argv[2] || path.join(__dirname, "Pyxis-pitch.pptx");
const { applyTheme } = require(process.env.APPLY_THEME || "./apply_theme.js");

const HEX = {
  ink: "0B2A30", inkRaised: "163C43", limestone: "F2F4F3", white: "FFFFFF",
  verdigris: "2B8A7E", verdigrisDeep: "1B6A60", sea: "86D8C7", accent: "E3F0EC",
  copper: "A95A26", copperLight: "E39B67", copperDeep: "8C4A1E", muted: "4A6166", mutedDark: "AFC4C3",
};
const THEME = {
  name: "Pyxis",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: HEX.ink, lt1: HEX.white, dk2: HEX.inkRaised, lt2: HEX.limestone,
    accent1: HEX.verdigrisDeep, accent2: HEX.copper, accent3: HEX.sea, accent4: HEX.copperLight,
    accent5: HEX.verdigris, accent6: HEX.copperDeep, hlink: HEX.verdigrisDeep, folHlink: HEX.copperDeep,
  },
};

// Speaker notes, in slide order, straight from the web deck.
const deck = fs.readFileSync(path.join(REPO, "web/app/pitch/deck.tsx"), "utf8");
const NOTES = [...deck.matchAll(/notes:\s*\n?\s*("(?:[^"\\]|\\.)*")/g)].map((m) => JSON.parse(m[1]));
if (NOTES.length !== 19) throw new Error(`expected 19 notes, got ${NOTES.length}`);
const TIMES = [...deck.matchAll(/time:\s*"([^"]+)"/g)].map((m) => m[1]);

async function png(svgOrPath, width) {
  const input = svgOrPath.startsWith("<") ? Buffer.from(svgOrPath) : fs.readFileSync(svgOrPath);
  const buf = await sharp(input, { density: 600 }).resize({ width }).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

function timingSvg() {
  const p = "M0 130 C90 120 150 70 250 75 C330 80 370 140 450 135 C530 130 600 140 660 175 C720 215 760 290 810 292 C860 294 890 230 930 185 C960 150 980 135 1000 130";
  const marks = [{ x: 700, l: "VAT" }, { x: 760, l: "Big supplier order" }, { x: 820, l: "Late payers" }];
  const months = ["Nov", "Dec", "Jan", "Feb", "Mar"];
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-10 0 1020 384" width="2040" height="768" font-family="Arial, Helvetica, sans-serif">
  <defs><clipPath id="b"><rect x="-10" y="220" width="1020" height="164"/></clipPath></defs>
  <line x1="0" x2="1000" y1="220" y2="220" stroke="#${HEX.ink}" stroke-opacity="0.25" stroke-dasharray="4 6"/>
  <text x="0" y="246" font-size="18" fill="#${HEX.ink}" opacity="0.55">€0</text>
  <path d="${p}" fill="none" stroke="#${HEX.verdigrisDeep}" stroke-width="6" stroke-linecap="round"/>
  <path d="${p}" fill="none" stroke="#${HEX.copper}" stroke-width="6" stroke-linecap="round" clip-path="url(#b)"/>
  ${marks.map((m, k) => `<line x1="${m.x}" x2="${m.x}" y1="${18 + k * 34}" y2="196" stroke="#${HEX.ink}" stroke-opacity="0.3"/><text x="${m.x - 8}" y="${32 + k * 34}" text-anchor="end" font-size="22" font-weight="700" fill="#${HEX.ink}">${m.l}</text>`).join("")}
  <circle cx="810" cy="292" r="9" fill="#${HEX.copper}"/>
  <text x="796" y="336" text-anchor="end" font-size="22" font-weight="700" fill="#${HEX.copperDeep}">The owner finds out here</text>
  ${months.map((m, k) => `<text x="${k * 250}" y="376" text-anchor="${k === 0 ? "start" : k === 4 ? "end" : "middle"}" font-size="18" fill="#${HEX.ink}" opacity="0.5">${m}</text>`).join("")}
</svg>`;
}

function arrowSvg() {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 120" width="320" height="480"><path d="M4 14 C40 14 40 60 72 60 M4 60 H72 M4 106 C40 106 40 60 72 60" fill="none" stroke="#${HEX.verdigris}" stroke-width="3"/><path d="M62 52 L74 60 L62 68" fill="none" stroke="#${HEX.verdigris}" stroke-width="3" stroke-linejoin="round"/></svg>`;
}

async function main() {
  const brand = path.join(REPO, "docs/brand/logo-v3");
  const A = {
    lockupDark: await png(path.join(brand, "f1-lockup-dark.svg"), 1400),
    markDark: await png(path.join(brand, "f1-mark-dark.svg"), 600),
    timing: await png(timingSvg(), 2040),
    arrow: await png(arrowSvg(), 320),
  };
  // No team slide (organisers' rule), so no founder photo.
  A.poster = "image/jpeg;base64," + fs.readFileSync(path.join(REPO, "web/public/pitch/demo-poster.jpg")).toString("base64");

  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.title = "Pyxis: BoC Fintech Hackathon 7.0 pitch, 29 November 2026";
  pres.author = "Andrew Ttofi";
  pres.company = "Pyxis";
  const C = pres.SchemeColor;
  const W = 13.333;
  const X = 0.8; // left margin
  const CW = W - 2 * X;

  const footer = (dark) => ({ text: { text: "Pyxis  ·  BoC Fintech Hackathon 7.0", options: { x: X, y: 6.95, w: 6, h: 0.3, fontSize: 10, color: dark ? C.background2 : C.text2, transparency: 40, margin: 0 } } });
  const num = (dark) => ({ x: W - X - 1, y: 6.95, w: 1, h: 0.3, fontSize: 10, color: dark ? C.background2 : C.text2, align: "right" });
  const titlePh = (dark) => ({ placeholder: { options: { name: "title", type: "title", x: X, y: 0.6, w: CW, h: 1.5, fontSize: 40, bold: true, align: "left", color: dark ? C.background1 : C.text1, valign: "top", margin: 0, fontFace: THEME.headFontFace }, text: "" } });

  pres.defineSlideMaster({ title: "Pyxis Dark", background: { color: HEX.ink }, objects: [footer(true)], slideNumber: num(true) });
  pres.defineSlideMaster({ title: "Pyxis Light", background: { color: HEX.limestone }, objects: [footer(false)], slideNumber: num(false) });
  pres.defineSlideMaster({ title: "Pyxis Title Light", background: { color: HEX.limestone }, objects: [footer(false), titlePh(false)], slideNumber: num(false) });

  const T = (s, text, o) => s.addText(text, { isTextBox: true, margin: 0, fontFace: THEME.bodyFontFace, ...o });
  let i = 0;
  const slide = (master, section) => {
    const s = pres.addSlide({ masterName: master, sectionTitle: section });
    s.addNotes(`[${TIMES[i]}] ${NOTES[i]}`);
    i++;
    return s;
  };

  pres.addSection({ title: "Pitch" });
  // 1 Hook (0:00-0:15): headline left, the real apps on a MacBook and an iPhone right
  {
    const s = slide("Pyxis Dark", "Pitch");
    s.addImage({ data: A.lockupDark, x: X, y: 0.65, w: 2.13, h: 0.8, altText: "Pyxis logo" });
    T(s, [
      { text: "Every SME in Cyprus", options: { color: C.background1, breakLine: true } },
      { text: "has a bank.", options: { color: C.background1, breakLine: true } },
      { text: "Almost none has a CFO.", options: { color: C.accent3 } },
    ], { x: X, y: 1.8, w: 8.6, h: 2.9, fontSize: 50, bold: true, fontFace: THEME.headFontFace, valign: "top", lineSpacingMultiple: 0.95, objectName: "Hook" });
    s.addImage({ path: path.join(REPO, "web/public/pitch/constellation.png"), x: W - 5.55, y: 0.75, w: 5.2, h: 5.2, altText: "The Pyxis constellation, the mariner's compass: alpha, beta and gamma Pyxidis in a compass ring" });
    T(s, "It keeps ships on course. Pyxis keeps cash on course.", { x: W - 5.45, y: 6.0, w: 5.0, h: 0.4, fontSize: 13, italic: true, color: C.background2, align: "center", valign: "top" });
    T(s, "IDEA Innovation Center, Nicosia · 29 November 2026", { x: X, y: 6.25, w: 6.5, h: 0.4, fontSize: 12, color: C.background2, transparency: 30 });
  }
  // 2 Problem (0:10-0:30)
  {
    const s = slide("Pyxis Title Light", "Pitch");
    s.addText("SMEs don’t run out of profit. They run out of timing", { placeholder: "title", align: "left" });
    s.addImage({ data: A.timing, x: X, y: 1.8, w: 10.6, h: (10.6 * 384) / 1020, altText: "Cash dips below zero in mid-February, when VAT, a big supplier order and late payers collide." });
    T(s, "64,586 SMEs in Cyprus employ 82.7% of the people in its business economy. Almost none has a finance team.", { x: X, y: 6.05, w: CW, h: 0.45, fontSize: 15, color: C.text2 });
  }
  // 3 Solution + challenges: the real web app and iPhone app, side by side (from the demo video)
  {
    const s = slide("Pyxis Light", "Pitch");
    T(s, "A CFO in your pocket", { x: X, y: 0.6, w: CW, h: 0.9, fontSize: 40, bold: true, color: C.text1, fontFace: THEME.headFontFace });
    T(s, [
      { text: "Sees cash problems 75 days ahead.", options: { breakLine: true } },
      { text: "Fixes them with your yes.", options: { breakLine: true } },
      { text: "Turns them into growth." },
    ], { x: X, y: 1.75, w: 4.3, h: 2.2, fontSize: 22, bold: true, color: C.text1, paraSpaceAfter: 10, valign: "top" });
    T(s, "Built for the SMEs and Open Banking challenge.", { x: X, y: 4.3, w: 4.2, h: 0.8, fontSize: 19, bold: true, color: C.accent2, valign: "top" });
    T(s, "Also covers: AI, financial wellbeing, Smart Cities, RegTech.", { x: X, y: 5.1, w: 4.2, h: 0.6, fontSize: 13, color: C.text2, valign: "top" });
    const iw = 7.4, ih = (iw * 1560) / 2511;
    s.addImage({ path: path.join(REPO, "web/public/pitch/web-and-iphone.png"), x: W - X - iw + 0.4, y: 1.55, w: iw, h: ih, altText: "Pyxis Home on the web and on the iPhone: cash is fine until 11 February, then €4,607 short." });
  }
  // 4 Goal, audience, business model (0:50-1:10)
  {
    const s = slide("Pyxis Title Light", "Pitch");
    s.addText("Goal, audience and business model", { placeholder: "title", align: "left" });
    T(s, [
      { text: "Goal: ", options: { bold: true } }, { text: "a CFO for every Bank of Cyprus business client.  " },
      { text: "Audience: ", options: { bold: true } }, { text: "64,586 SMEs in Cyprus and their staff and households, then any EU bank and any sector.", options: { breakLine: true } },
      { text: "Ready for Bank of Cyprus now: ", options: { bold: true } }, { text: "only its published APIs, plus a partner API and portal for the bank and Jinius." },
    ], { x: X, y: 1.45, w: CW, h: 1.05, fontSize: 17, color: C.text1, valign: "top" });
    const items = [
      ["The SME", "+€19,087", "more in year one, from one growth plan", "We earn: €29 a month"],
      ["Bank of Cyprus", "€1,000", "a well-timed bridge, not a €5,500 rescue loan", "We earn: 10% of the interest on loans we originate"],
      ["Jinius", "€9,900", "marketplace sales from one bakery", "We earn: 1% of those sales, from its fees"],
    ];
    const cw = (CW - 0.8) / 3;
    items.forEach(([who, n, label, more], k) => {
      const x = X + k * (cw + 0.4);
      s.addShape(pres.ShapeType.roundRect, { x, y: 2.65, w: cw, h: 3.4, rectRadius: 0.15, fill: { color: C.background1 }, line: { color: HEX.accent, width: 1 }, objectName: `Winner card ${k + 1}` });
      T(s, who, { x: x + 0.35, y: 2.9, w: cw - 0.7, h: 0.5, fontSize: 19, bold: true, color: C.accent2 });
      T(s, n, { x: x + 0.35, y: 3.5, w: cw - 0.7, h: 1.0, fontSize: 48, bold: true, color: C.accent1, fontFace: THEME.headFontFace });
      T(s, label, { x: x + 0.35, y: 4.55, w: cw - 0.7, h: 0.8, fontSize: 16, color: C.text1, valign: "top" });
      T(s, more, { x: x + 0.35, y: 5.35, w: cw - 0.7, h: 0.6, fontSize: 14, color: C.text2, valign: "top" });
    });
    T(s, [{ text: "≈ €490 per SME a year. ", options: { bold: true } }, { text: "Three parties gain; Pyxis earns from each.", options: { color: C.text2 } }], { x: X, y: 6.2, w: CW, h: 0.5, fontSize: 20, color: C.text1 });
  }
  // 5 Built during the hackathon (1:55-2:15): timeline + proof left, four real iPhone screens right
  {
    const s = slide("Pyxis Title Light", "Pitch");
    s.addText("Built during the hackathon", { placeholder: "title", align: "left" });
    const days = [["Friday", "Idea, BoC sandbox connected, forecast, AI helpers"], ["Saturday", "Jinius, approvals and payments, web and iOS apps, partner portals"], ["Sunday", "Live payments on the sandbox, tests, monitoring, this pitch"]];
    days.forEach(([when, what], k) => {
      const y = 1.6 + k * 0.72;
      T(s, when, { x: X, y, w: 1.25, h: 0.6, fontSize: 15, bold: true, color: C.accent2, valign: "top" });
      T(s, what, { x: X + 1.3, y, w: 2.95, h: 0.66, fontSize: 13, color: C.text1, valign: "top" });
    });
    T(s, "1,000", { x: X, y: 4.05, w: 3.5, h: 0.75, fontSize: 40, bold: true, color: C.accent1, fontFace: THEME.headFontFace });
    T(s, "automated tests (API, browser, iOS), green on every push", { x: X, y: 4.8, w: 4.0, h: 0.6, fontSize: 14, color: C.text2, valign: "top" });
    // What Pyxis connects to -> the Pyxis platform -> what is built on it
    const gx = 5.2, colW = 2.25, rowH = 0.62, gy = 1.6;
    const box = (x, y, w, h, title, sub, fill, txt) => {
      s.addShape(pres.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: { color: fill === HEX.white ? "D5DEDC" : fill, width: 1 } });
      T(s, [{ text: title, options: { bold: true, breakLine: !!sub } }, ...(sub ? [{ text: sub, options: { fontSize: 11 } }] : [])], { x: x + 0.15, y, w: w - 0.3, h, fontSize: 13, color: txt, valign: "middle" });
    };
    const srcs = [["Bank of Cyprus", "18 live sandbox endpoints"], ["Jinius", "integration API"], ["Nicosia open data", "6 feeds"], ["JCC", "card payments"], ["Claude", "assistant, tool use"]];
    srcs.forEach(([t, d], k) => box(gx, gy + k * (rowH + 0.14), colW, rowH, t, d, HEX.white, HEX.ink));
    const midY = gy + 1.05, midH = 1.9;
    box(gx + colW + 0.55, midY, 2.1, midH, "Pyxis", "forecast · 6 AI helpers · approvals · audit log", HEX.ink, HEX.white);
    const outs = [["Web app", "Greek and English"], ["iPhone app", "SwiftUI"], ["BoC and Jinius portals", "partner API + webhooks"]];
    const ox = gx + colW + 0.55 + 2.1 + 0.55;
    outs.forEach(([t, d], k) => box(ox, gy + 0.55 + k * (rowH + 0.25), 2.2, rowH, t, d, HEX.accent, HEX.ink));
    const link = (x1, y1, x2, y2, arrow) => {
      const up = y2 < y1;
      s.addShape(pres.ShapeType.line, { x: x1, y: Math.min(y1, y2), w: x2 - x1, h: Math.max(Math.abs(y2 - y1), 0.001), flipV: up, line: { color: "9FB3B0", width: 1, ...(arrow ? { endArrowType: "triangle" } : {}) } });
    };
    srcs.forEach((_, k) => link(gx + colW, gy + k * (rowH + 0.14) + rowH / 2, gx + colW + 0.55, midY + midH / 2, false));
    outs.forEach((_, k) => link(ox - 0.55, midY + midH / 2, ox, gy + 0.55 + k * (rowH + 0.25) + rowH / 2, true));
    T(s, "Around it: Prometheus, Grafana and Elastic for monitoring and logs, CI on every push, Terraform for Azure.", { x: gx, y: 5.6, w: W - gx - 0.6, h: 0.5, fontSize: 12, color: C.text2 });
    T(s, "Next.js 16 and React 19, FastAPI and PostgreSQL, SwiftUI, Claude with tool use.", { x: gx, y: 6.05, w: W - gx - 0.6, h: 0.4, fontSize: 12, color: C.text2 });
  }
  // 6 Demo: the side-by-side web + iPhone video (local file), with the three numbers underneath
  {
    const s = slide("Pyxis Dark", "Pitch");
    const vw = 10.9, vh = (vw * 9) / 16, vx = (W - vw) / 2;
    s.addMedia({ type: "video", path: path.join(REPO, "docs/demo/pyxis-demo.mp4"), cover: A.poster, x: vx, y: 0.35, w: vw, h: vh, objectName: "Demo video" });
    T(s, "−€4,607 on 12 February  →  €0 with a €1,000 bridge  →  +€19,087 in year one. The oven pays for itself in 9 months.", { x: X, y: 0.45 + vh, w: CW, h: 0.4, fontSize: 15, color: C.background2, align: "center" });
  }
  // 7 Close (3:40-4:00): short on screen; the rest is said aloud
  {
    const s = slide("Pyxis Dark", "Pitch");
    s.addImage({ path: path.join(REPO, "web/public/pitch/constellation.png"), x: W - 5.0, y: 1.1, w: 4.6, h: 4.6, transparency: 35, altText: "" });
    s.addImage({ data: A.lockupDark, x: X, y: 0.65, w: 2.13, h: 0.8, altText: "Pyxis logo" });
    T(s, [{ text: "Every SME", options: { breakLine: true } }, { text: "deserves a CFO." }], { x: X, y: 2.35, w: 8.2, h: 2.1, fontSize: 56, bold: true, color: C.background1, fontFace: THEME.headFontFace, valign: "top" });
    T(s, "Pyxis gives them one. Thank you.", { x: X, y: 4.6, w: 8, h: 0.7, fontSize: 26, color: C.accent3 });
  }

  pres.addSection({ title: "Appendix" });
  {
    const s = slide("Pyxis Dark", "Appendix");
    T(s, "Appendix", { x: X, y: 2.3, w: CW, h: 1.4, fontSize: 64, bold: true, color: C.background1, fontFace: THEME.headFontFace });
    T(s, "The evaluation, criterion by criterion; unit economics, sales, trust, Smart Nicosia, market, positioning, roadmap.", { x: X, y: 3.8, w: CW, h: 0.8, fontSize: 24, color: C.background2 });
  }
  const line = [{ type: "solid", pt: 0.75, color: "C9D3D1" }, { type: "none" }, { type: "none" }, { type: "none" }];
  const tableOpts = (extra = {}) => ({ x: X, w: CW, fontFace: THEME.bodyFontFace, color: HEX.ink, border: { type: "solid", pt: 0.75, color: "C9D3D1" }, margin: [5, 8, 5, 0], valign: "top", ...extra });
  // Evaluation: one slide per criterion, every question answered
  const evalSlide = (title, weight, rows) => {
    const s = slide("Pyxis Title Light", "Appendix");
    s.addText([{ text: title + "  " }, { text: weight, options: { color: C.accent2 } }], { placeholder: "title", align: "left" });
    s.addTable(rows.map(([q, a]) => [{ text: q, options: { bold: true, fontSize: 15, border: line } }, { text: a, options: { fontSize: 15, color: HEX.muted, border: line } }]), tableOpts({ y: 1.6, colW: [3.2, CW - 3.2], margin: [6, 8, 6, 0] }));
  };
  evalSlide("Technology and integration", "40%", [
    ["How complete?", "Every demo flow works end to end, on web and iOS at parity, plus BoC and Jinius portals. About 1,000 automated tests"],
    ["3rd-party systems", "Bank of Cyprus: 18 live sandbox endpoints. Jinius integration API. 6 Nicosia open-data feeds. JCC. Claude"],
    ["Functional features", "Forecast, 6 AI helpers, payments, payroll, VAT, reminders, loans, suppliers, inventory, staff, goals, transactions, city"],
    ["Business value", "Loans sized to the gap (12× cover), BoC payments and salary accounts, Jinius sales and instalments"],
    ["Different technologies", "One API for web, iOS and portals; monitoring, logs and Terraform deploy from one compose"],
    ["State of the art", "Next.js 16, React 19, FastAPI, PostgreSQL, SwiftUI, Claude tool use, OIDC, Prometheus, Grafana, Elastic, Terraform"],
  ]);
  evalSlide("Impact and business model", "40%", [
    ["Can BoC apply it now?", "Yes: only its published APIs; a partner API with webhooks and a portal for BoC and Jinius; revocable consent; audit log; deploy-ready"],
    ["Fintech impact", "Warns 75 days ahead, fixes for free first, then lends what is left: the bridge falls from €5,500 to €1,000"],
    ["People and audience", "64,586 SMEs in Cyprus (82.7% of jobs), their staff and households; then Greece and the EU"],
    ["Thematic areas", "SMEs and Open Banking, AI, financial wellbeing, inclusive fintech (plain Greek, voice), Smart Cities, RegTech"],
    ["Complete proposal", "Business model and unit economics (≈ €490 per SME a year), distribution, market, trust, roadmap, working build"],
  ]);
  evalSlide("Innovation", "20%", [
    ["Why people keep using it", "It shows what it found you in euros, and what is still waiting. Free for staff and households, with partner perks"],
    ["New way to solve it", "A CFO that acts: the fix is prepared (payment, reminder, loan), nothing moves without a yes"],
    ["Combined technologies", "Bank data, e-invoicing, city open data and AI in one forecast that can pay, borrow and sell"],
    ["Open data and APIs", "BoC PSD2 and B2B, Jinius, 6 Nicosia CC BY feeds, JCC, EC statistics, our own open REST API and webhooks"],
    ["Other sectors", "Any SME sector, households, municipalities (roadworks timing); any EU bank via PSD2 and any e-invoicing network"],
  ]);
  // Unit economics
  {
    const s = slide("Pyxis Title Light", "Appendix");
    s.addText("Unit economics, per SME, a year (illustrative)", { placeholder: "title", align: "left" });
    T(s, "Illustrative assumptions, not a forecast. Bank and Jinius figures from the demo bakery.", { x: X, y: 1.45, w: CW, h: 0.4, fontSize: 14, color: C.text2 });
    const rows = [["Subscription", "€29 a month", "€348"], ["Share of BoC interest on loans we originate", "10% of ≈ €410 (year one)", "€41"], ["Jinius fees on marketplace sales", "1% of €9,900", "€99"], ["Revenue per SME", "", "≈ €490"], ["Cost to acquire", "Partner channels, no paid ads", "Low"], ["Illustration: 1,000 BoC business clients", "", "≈ €0.49 million"]];
    s.addTable(rows.map((r, k) => r.map((c, j) => ({ text: c, options: { bold: k === 3 || k === 5 || j === 0, color: j === 1 ? HEX.muted : HEX.ink, align: j === 2 ? "right" : "left", fontSize: 18, border: [{ type: "solid", pt: 0.75, color: "C9D3D1" }, { type: "none" }, { type: "solid", pt: 0.75, color: "C9D3D1" }, { type: "none" }] } }))), tableOpts({ y: 2.1, w: 10.5, colW: [5.0, 3.5, 2.0] }));
  }
  // Sales strategy: pilot, bundle, spread
  {
    const s = slide("Pyxis Title Light", "Appendix");
    s.addText("Sales strategy: our partners sell for us", { placeholder: "title", align: "left" });
    const steps = [
      ["1. Pilot", "Q1 2027", "BoC relationship managers", "20 Nicosia businesses, free for 3 months. We measure € collected and days of warning."],
      ["2. Bundle", "2027", "Bank of Cyprus and Jinius", "Seeing ahead is free for every BoC business client; the helpers that act are €29 a month."],
      ["3. Spread", "2028", "Staff and other banks", "Each SME brings its staff to the personal side; other EU banks offer it on the same rails."],
    ];
    const cw = (CW - 0.6) / 3;
    steps.forEach(([step, when, who, what], k) => {
      const x = X + k * (cw + 0.3), y = 1.9;
      s.addShape(pres.ShapeType.roundRect, { x, y, w: cw, h: 2.7, rectRadius: 0.15, fill: { color: C.background1 }, line: { color: "D5DEDC", width: 1 }, objectName: `Sales step ${k + 1}` });
      T(s, step, { x: x + 0.3, y: y + 0.3, w: cw - 1.6, h: 0.5, fontSize: 24, bold: true, color: C.accent1 });
      T(s, when, { x: x + cw - 1.4, y: y + 0.38, w: 1.1, h: 0.4, fontSize: 13, color: C.text2, align: "right" });
      T(s, who, { x: x + 0.3, y: y + 1.0, w: cw - 0.6, h: 0.45, fontSize: 17, bold: true, color: C.text1 });
      T(s, what, { x: x + 0.3, y: y + 1.5, w: cw - 0.6, h: 1.7, fontSize: 16, color: C.text1, valign: "top" });
    });
  }
  // Trust
  {
    const s = slide("Pyxis Title Light", "Appendix");
    s.addText("An AI that moves money has to earn trust", { placeholder: "title", align: "left" });
    const items = [["A yes for every action.", " Agents propose; nothing moves without the owner’s tap."], ["Append-only audit log,", " enforced by the database."], ["Open Banking consent,", " revocable in one click; no bank tokens stored."], ["Partner APIs with keys", " for the bank and Jinius portals."]];
    T(s, items.flatMap(([b, r], k) => [{ text: b, options: { bold: true } }, { text: r, options: { breakLine: k < items.length - 1 } }]), { x: X, y: 1.9, w: 10.5, h: 3.6, fontSize: 24, color: C.text1, paraSpaceAfter: 16, valign: "top" });
  }
  // Smart Nicosia
  {
    const s = slide("Pyxis Title Light", "Appendix");
    s.addText("Smart Nicosia: city data that moves money", { placeholder: "title", align: "left" });
    const items = [["Roadworks, priced.", " Moving the Onasagorou works to mid-February leaves 8 businesses short of their safety cushion instead of 13."], ["Footfall in the forecast.", " Events, car parks and road closures adjust expected sales; residents see fees, parking and weekend events."], ["Open data.", " nicosia.org.cy, traffic4cyprus.org.cy, the Met Department (CC BY 4.0); streets under 5 businesses never shown."]];
    T(s, items.flatMap(([b, r], k) => [{ text: b, options: { bold: true } }, { text: r, options: { breakLine: k < items.length - 1 } }]), { x: X, y: 1.9, w: 10.5, h: 3.9, fontSize: 22, color: C.text1, paraSpaceAfter: 16, valign: "top" });
  }
  // Market + distribution
  {
    const s = slide("Pyxis Title Light", "Appendix");
    s.addText("Cyprus first. Then Greece and the EU", { placeholder: "title", align: "left" });
    [["64,586", "SMEs in Cyprus", 44], ["780,630", "in Greece", 52], ["25.8M", "in the EU", 64]].forEach(([n, where, size], k) => {
      const x = X + k * 3.9;
      T(s, n, { x, y: 1.6, w: 3.8, h: 1.4, fontSize: size, bold: true, color: C.accent1, valign: "bottom", fontFace: THEME.headFontFace });
      T(s, where, { x, y: 3.05, w: 3.8, h: 0.5, fontSize: 18, color: C.text1 });
    });
    T(s, "The same rails everywhere: open banking (PSD2) and EU e‑invoicing. Our partners distribute us: Bank of Cyprus business clients, the Jinius network, and the staff every SME brings.", { x: X, y: 3.9, w: CW, h: 1.2, fontSize: 20, color: C.text1, valign: "top" });
    T(s, "European Commission, SME Performance Review 2024 (2023 estimates).", { x: X, y: 5.9, w: CW, h: 0.4, fontSize: 12, color: C.text2 });
  }
  // Positioning
  {
    const s = slide("Pyxis Title Light", "Appendix");
    s.addText("Where Pyxis sits", { placeholder: "title", align: "left" });
    const head = ["", "Sees ahead", "Acts", "Funds growth"];
    const rows = [["Accounting software", "No: looks back", "No", "No"], ["Bank apps", "No: today's balance", "Payments only", "Loan forms"], ["Cash-flow forecasting tools", "Yes", "No", "No"], ["Pyxis", "75 days", "With a yes", "BoC and Jinius, built in"]];
    s.addTable([
      head.map((h) => ({ text: h, options: { fontSize: 15, color: HEX.muted, border: [{ type: "none" }, { type: "none" }, { type: "none" }, { type: "none" }] } })),
      ...rows.map((r, k) => r.map((c, j) => ({ text: c, options: { fontSize: 19, bold: k === 3 || j === 0, color: k === 3 ? HEX.verdigrisDeep : HEX.ink, fill: k === 3 ? { color: HEX.accent } : undefined, border: line } }))),
    ], tableOpts({ y: 2.0, colW: [3.6, 2.6, 2.4, CW - 8.6], margin: [8, 8, 8, 6] }));
  }

  // Roadmap: the phases on a Dec 2026 -> Dec 2027 track
  {
    const s = slide("Pyxis Title Light", "Appendix");
    s.addText("Roadmap", { placeholder: "title", align: "left" });
    const R = [
      ["Built", "27–29 Nov 2026", 0, 0, "Live BoC sandbox and Jinius, web and iPhone, six AI helpers", true],
      ["Follow-through", "Dec 2026", 0, 1, "Jinius on real documents, JCC test pay links"],
      ["Pilot", "Q1 2027", 1, 4, "20 Nicosia businesses, logins and roles, production PSD2"],
      ["Product", "Q2 2027", 4, 7, "Lock-screen approvals, VAT returns, an accountant view"],
      ["Bank integration", "Q3 2027", 7, 10, "Real BoC lending decisions, 1bank signing for batches"],
      ["Scale", "Q4 2027", 10, 13, "Every BoC business client, more Cypriot cities"],
    ];
    const tx = X + 2.4, tw = 3.3, dx = tx + tw + 0.4, dw = W - X - dx;
    R.forEach(([ph, when, a, b, what, done], k) => {
      const y = 1.95 + k * 0.72;
      T(s, ph, { x: X, y, w: 2.3, h: 0.34, fontSize: 17, bold: true, color: done ? C.accent1 : C.text1 });
      T(s, when, { x: X, y: y + 0.32, w: 2.3, h: 0.28, fontSize: 12, color: C.text2 });
      s.addShape(pres.ShapeType.roundRect, { x: tx, y: y + 0.17, w: tw, h: 0.2, rectRadius: 0.1, fill: { color: "DCE3E1" }, line: { color: "DCE3E1", width: 0 }, objectName: `Track ${k + 1}` });
      if (done) s.addShape(pres.ShapeType.ellipse, { x: tx, y: y + 0.17, w: 0.2, h: 0.2, fill: { color: HEX.verdigrisDeep }, line: { color: HEX.verdigrisDeep, width: 0 }, objectName: "Built" });
      else s.addShape(pres.ShapeType.roundRect, { x: tx + (a / 13) * tw, y: y + 0.17, w: ((b - a) / 13) * tw, h: 0.2, rectRadius: 0.1, fill: { color: HEX.copper }, line: { color: HEX.copper, width: 0 }, objectName: `Phase ${ph}` });
      T(s, what, { x: dx, y: y + 0.02, w: dw, h: 0.5, fontSize: 16, color: C.text1, valign: "middle" });
    });
    T(s, "Dec 2026", { x: tx, y: 6.3, w: 1.5, h: 0.3, fontSize: 12, color: C.text2 });
    T(s, "Dec 2027", { x: tx + tw - 1.5, y: 6.3, w: 1.5, h: 0.3, fontSize: 12, color: C.text2, align: "right" });
  }
  // Done and next: the GitHub project board
  {
    const s = slide("Pyxis Title Light", "Appendix");
    s.addText("Done and next, on GitHub", { placeholder: "title", align: "left" });
    const iw = CW, ih = (iw * 384) / 1532;
    s.addImage({ path: path.join(REPO, "web/public/pitch/roadmap-board.jpg"), x: X, y: 1.75, w: iw, h: ih, altText: "The Pyxis roadmap project on GitHub: built during the hackathon, then Phase 0 to Phase 4" });
    T(s, "The Pyxis roadmap project: 16 items built during the hackathon, 26 planned, each one a GitHub issue.", { x: X, y: 1.75 + ih + 0.2, w: CW, h: 0.4, fontSize: 15, color: C.text2 });
  }

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT, "slides:", i);
}
main().catch((e) => { console.error(e); process.exit(1); });
