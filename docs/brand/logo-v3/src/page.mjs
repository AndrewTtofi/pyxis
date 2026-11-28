// Builds docs/brand/logo-v3/finalists.html (self-contained apart from the web font, the icon PNGs and test-photo.jpg).
import fs from "node:fs"; import { execFileSync } from "node:child_process";
import { f, pol, circ, LEAN } from "./geo.mjs";
import { ALL, PAL as P, inner, paint, favLayers } from "./marks.mjs";
import { lockup, stacked, icon, ICON } from "./build.mjs";
import { wordmark } from "./wordmark.mjs";
const OUT = new URL("../", import.meta.url).pathname;
const M = (F, ver, size, detail = size >= 28) => `<svg viewBox="0 0 64 64" width="${size}" height="${size}" aria-hidden="true">${inner(F, ver, detail)}</svg>`;
const FAV = (F, size = 16) => `<svg viewBox="0 0 16 16" width="${size}" height="${size}" aria-hidden="true">${paint(favLayers(F))}</svg>`;
const AT = (F, ver, size) => (size < 20 && ver !== "mono" && ver !== "mono-rev" ? FAV(F, size) : M(F, ver, size));
const LK = (F, dark, h) => { const l = lockup(F, dark); return `<svg viewBox="${l.vb}" height="${h}" width="${f((l.W / 64) * h)}" aria-label="Pyxis">${l.body}</svg>`; };
const ST = (F, dark, h) => { const l = stacked(F, dark); return `<svg viewBox="${l.vb}" height="${h}" width="${f((l.W / l.H) * h)}" aria-label="Pyxis">${l.body}</svg>`; };
// One-colour lockup (for copper and photo backgrounds)
const LK1 = (F, color, h) => { const l = lockup(F, false); return `<svg viewBox="${l.vb}" height="${h}" width="${f((l.W / 64) * h)}"><g transform="translate(${f(l.dx)} 0)"><path d="${F.mono}" fill="${color}"/></g><path d="${l.wm.body} ${l.wm.accent}" fill="${color}"/></svg>`; };
const png = (F, px) => { const t = `${process.cwd()}/tmp-${F.key}-${px}.png`; execFileSync("rsvg-convert", ["-w", String(px), "-h", String(px), OUT + `${F.key}-favicon.svg`, "-o", t]); const b = fs.readFileSync(t).toString("base64"); fs.unlinkSync(t); return `data:image/png;base64,${b}`; };

const T = {
  f1: { one: "A copper coin that is a compass: the needle lies on the bearing of Pyxis's own stars.",
    read: "“A compass.” “A coin with a compass needle.” Copper says money, the needle says direction; nothing needs explaining.",
    sim: "Safari: blue, tick ring, red/white needle at 45°. Compass (real estate): a wordmark, no symbol. Lucide/SF compass glyphs: outlined ring, hollow needle. Ours: solid copper disc, no ticks, white-over-ink needle at 16.5°, coin rim. Not close to BoC (blue cross-in-circle device), Jinius, JCC, Revolut (R), Wise (flag), Qonto (Q) or Cleo (wordmark).",
    build: ["Disc r = 29 in the 64 box (3 units of air).", "Needle: lozenge 48 × 18 (8 : 3) through the centre, on bearing 016.5° (β→γ Pyxidis).", "North blade white, south blade sea-ink: the two brand neutrals.", "From 28 px: coin rim (r 26.1–27, darker copper) and a pivot (r 2).", "One colour: both blades cut out, a 2.6-unit bar left between them."] },
  f2: { one: "The Cypriot copper ingot, redrawn compact, with the same needle pointing the way.",
    read: "“A cushion?” “A label with a compass needle.” The needle reads; the ingot still needs its sentence. In Cyprus, with the story told once, it becomes “the copper ingot”.",
    sim: "No finance or compass brand uses an oxhide; Hellenic Copper Mines and some Cypriot institutions show one, drawn flat and literal. Ours differs by the needle and the compact 5 : 4 body. Evolution of today's E2, so the app changes least.",
    build: ["Body 56 × 45 (5 : 4, was 1.8 : 1): the bone/bow-tie read goes.", "Sides are cubics bowed in 4.2 (long) and 4.05 (short) units; corners are rounded lobes, as on the Uluburun and Met ingots.", "Needle 35 × 13.2 (same 8 : 3 lozenge, same bearing).", "From 28 px the needle is faceted (lit from the north-west).", "One colour: blades cut out, 2.2-unit bar between them."] },
  f3: { one: "The lodestar: a star stretched into a compass needle, copper north and sea south.",
    read: "“A star.” “A compass point.” Guidance reads at once; money does not (only the copper carries it).",
    sim: "NATO: white, symmetric, in a ring, on blue. AI “sparkle” glyphs (Gemini and others): curved, symmetric, upright. Polestar: two chevrons. Ours: straight-edged, 60 × 34, two-colour, leaning 16.5°. Still the most generic family of the three.",
    build: ["Four-point star: 60 long on the needle's bearing, 34 across.", "Inner corners at r = 7.6: as heavy as the star can be before it stops reading as a needle.", "North half copper, south half sea-ink (sea on dark).", "From 28 px each half is faceted, lit from the north-west.", "One colour: the plain silhouette."] },
};
const diag = (F) => {
  const g = []; for (let i = 0; i <= 64; i += 8) g.push(`<path d="M${i} 0 L${i} 64 M0 ${i} L64 ${i}" stroke="#d5dedc" stroke-width="${i % 32 === 0 ? 0.3 : 0.15}"/>`);
  const a = pol(32, 32, 31, LEAN), b = pol(32, 32, 31, LEAN + 180), arcA = pol(32, 32, 14, 0), arcB = pol(32, 32, 14, LEAN);
  const guides = `<path d="M32 1 L32 63" stroke="#c93a3a" stroke-width=".25" stroke-dasharray="1 1"/><path d="M${f(b[0])} ${f(b[1])} L${f(a[0])} ${f(a[1])}" stroke="#c93a3a" stroke-width=".25"/><path d="M${f(arcA[0])} ${f(arcA[1])} A14 14 0 0 1 ${f(arcB[0])} ${f(arcB[1])}" stroke="#c93a3a" stroke-width=".3" fill="none"/><text x="24.5" y="15.5" font-size="2.6" fill="#c93a3a">16.5°</text>`;
  const extra = F.key === "f1" ? `<path d="${circ(32, 32, 29)}" fill="none" stroke="#1b6a60" stroke-width=".25"/><path d="${circ(32, 32, 24)}" fill="none" stroke="#1b6a60" stroke-width=".2" stroke-dasharray=".8 .8"/><text x="50" y="7.5" font-size="2.6" fill="#1b6a60">r 29</text><text x="46" y="20" font-size="2.6" fill="#1b6a60">r 24 (tips)</text>` : F.key === "f2" ? `<path d="M4 9.5 L60 9.5 L60 54.5 L4 54.5Z" fill="none" stroke="#1b6a60" stroke-width=".25" stroke-dasharray=".8 .8"/><text x="5" y="7.5" font-size="2.6" fill="#1b6a60">56 × 45</text>` : `<path d="${circ(32, 32, 30)}" fill="none" stroke="#1b6a60" stroke-width=".2" stroke-dasharray=".8 .8"/><path d="${circ(32, 32, 17)}" fill="none" stroke="#1b6a60" stroke-width=".2" stroke-dasharray=".8 .8"/><path d="${circ(32, 32, 7.6)}" fill="none" stroke="#1b6a60" stroke-width=".2" stroke-dasharray=".8 .8"/><text x="48" y="8" font-size="2.6" fill="#1b6a60">r 30 / 17 / 7.6</text>`;
  return `<svg viewBox="-1 -1 66 66" width="300" height="300"><rect x="0" y="0" width="64" height="64" fill="#fff"/>${g.join("")}<g opacity=".82">${inner(F, "light", true)}</g>${extra}${guides}</svg>`;
};
const clear = (F) => { const l = lockup(F, false), u = 16; return `<svg viewBox="${-u} ${-u} ${f(l.W + 2 * u)} ${64 + 2 * u}" height="150"><rect x="${-u}" y="${-u}" width="${f(l.W + 2 * u)}" height="${64 + 2 * u}" fill="#e3f0ec"/><rect x="0" y="0" width="${f(l.W)}" height="64" fill="#fff" stroke="#2a8a7d" stroke-width=".4" stroke-dasharray="2 1.5"/>${l.body}<path d="M${f(l.tx)} ${f(l.base)} L${f(l.W - 3)} ${f(l.base)} M${f(l.tx)} ${f(l.base - 27)} L${f(l.W - 3)} ${f(l.base - 27)}" stroke="#c93a3a" stroke-width=".25" stroke-dasharray="1 1"/><text x="${-u + 2}" y="-5" font-size="5" fill="#1b6a60">clear space = ¼ mark height (16) on every side</text><text x="${f(l.tx)}" y="${f(l.base + 14)}" font-size="4.4" fill="#c93a3a">cap height 27 = 0.42 × mark · gap 13</text></svg>`; };
const squircle = (size, content) => `<span class="sq" style="width:${size}px;height:${size}px;border-radius:${f(size * 0.2237)}px">${content}</span>`;
const iconImg = (F, size) => squircle(size, `<img src="${F.key}-icon-1024.png" width="${size}" height="${size}" alt="">`);
const iconGrid = (F) => `<span class="sq" style="width:180px;height:180px;border-radius:40px;position:relative">${`<img src="${F.key}-icon-1024.png" width="180" height="180" alt="">`}<svg viewBox="0 0 1024 1024" width="180" height="180" style="position:absolute;inset:0"><rect x="100" y="100" width="824" height="824" fill="none" stroke="#86d8c7" stroke-width="3" stroke-dasharray="14 10"/><circle cx="512" cy="512" r="320" fill="none" stroke="#86d8c7" stroke-width="3" stroke-dasharray="14 10"/></svg></span>`;
const tabGlyph = (d) => `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
const section = (F, i) => {
  const t = T[F.key];
  return `<section id="${F.key}">
<div class="hd"><h2>F${i + 1} · ${F.name}</h2><p class="one">${t.one}</p></div>
<div class="row vers">
 <figure class="t w">${M(F, "light", 132)}<figcaption>Primary, on white</figcaption></figure>
 <figure class="t l">${M(F, "light", 132)}<figcaption>On limestone</figcaption></figure>
 <figure class="t d">${M(F, "dark", 132)}<figcaption>Dark surfaces</figcaption></figure>
 <figure class="t w">${M(F, "mono", 132)}<figcaption>One colour (ink)</figcaption></figure>
 <figure class="t d">${M(F, "mono-rev", 132)}<figcaption>One colour, reversed</figcaption></figure>
 <figure class="t s">${M(F, "copper", 132)}<figcaption>One colour (copper): stamp, emboss</figcaption></figure>
</div>
<div class="row two">
 <div class="card"><h3>Construction (64-unit box, 8-unit grid)</h3><div class="cons">${diag(F)}<ul>${t.build.map((b) => `<li>${b}</li>`).join("")}</ul></div><h3 style="margin-top:18px">The 3-second read (designer's estimate, not yet tested on people)</h3><p class="note big">${t.read}</p><h3 style="margin-top:18px">Similarity check</h3><p class="note">${t.sim}</p></div>
 <div class="card"><h3>Sizes</h3>
  <div class="sizes">${[[16, "16 · favicon drawing"], [20, "20"], [28, "28 · nav"], [64, "64"], [128, "128"]].map(([s, l]) => `<figure>${AT(F, "light", s)}<figcaption>${l}</figcaption></figure>`).join("")}</div>
  <div class="sizes dk">${[[16, "16"], [20, "20"], [28, "28"], [64, "64"]].map(([s, l]) => `<figure>${s < 20 ? FAV(F, s) : M(F, "dark", s)}<figcaption>${l}</figcaption></figure>`).join("")}<figure><img class="px" src="${png(F, 16)}" width="96" height="96" alt=""><figcaption>16 px at 6×</figcaption></figure><figure><img class="px" src="${png(F, 32)}" width="96" height="96" alt=""><figcaption>32 px at 3×</figcaption></figure></div>
  <div class="sizes">${`<figure>${iconGrid(F)}<figcaption>iOS icon 1024 (shown 180): 824 safe square, 640 keyline circle</figcaption></figure><figure>${iconImg(F, 60)}<figcaption>60 pt</figcaption></figure><figure>${iconImg(F, 40)}<figcaption>40</figcaption></figure><figure>${iconImg(F, 29)}<figcaption>29</figcaption></figure>`}</div>
 </div>
</div>
<div class="row two">
 <div class="card"><h3>Lockups</h3><div class="locks"><span class="lk w">${LK(F, false, 56)}</span><span class="lk d">${LK(F, true, 56)}</span><span class="lk w">${ST(F, false, 104)}</span><span class="lk d">${ST(F, true, 104)}</span></div></div>
 <div class="card"><h3>Clear space and minimum size</h3>${clear(F)}<p class="note">Minimum: lockup 20 px high (62 px wide) on screen, 8 mm in print; mark alone 16 px (use the favicon drawing below 20 px, the simplified mark from 20 to 27 px, full detail from 28 px).</p><div class="mins"><span>${LK(F, false, 20)}</span><span>${LK(F, false, 28)}</span><span>${LK(F, false, 40)}</span></div></div>
</div>
<div class="row bgs">
 <figure class="bg" style="background:#fff">${LK(F, false, 44)}<figcaption>White</figcaption></figure>
 <figure class="bg" style="background:${P.lime}">${LK(F, false, 44)}<figcaption>Limestone</figcaption></figure>
 <figure class="bg" style="background:${P.ink}">${LK(F, true, 44)}<figcaption class="lt">Sea-ink</figcaption></figure>
 <figure class="bg" style="background:${P.copper}">${LK1(F, "#fff", 44)}<figcaption class="lt">Copper: one colour, reversed</figcaption></figure>
 <figure class="bg ph">${LK1(F, "#fff", 44)}<figcaption class="lt">Photo: one colour, reversed, over a 45% ink scrim</figcaption></figure>
</div>
<div class="row ctx">
 <figure class="c"><div class="browser"><div class="tabs"><span class="tab on">${FAV(F, 16)}<b>Pyxis: the compass for your money</b><i>×</i></span><span class="tab">${`<svg width="16" height="16"><rect width="16" height="16" rx="3" fill="#9fb2b5"/></svg>`}<b>Inbox</b></span></div><div class="bar"><span>pyxis.example/overview</span></div></div><div class="browser dk"><div class="tabs"><span class="tab on">${FAV(F, 16)}<b>Pyxis: the compass for your money</b><i>×</i></span><span class="tab">${`<svg width="16" height="16"><rect width="16" height="16" rx="3" fill="#4b6166"/></svg>`}<b>Inbox</b></span></div><div class="bar"><span>pyxis.example/overview</span></div></div><figcaption>Browser tab, light and dark (16 px favicon)</figcaption></figure>
 <figure class="c"><div class="nav">${LK(F, false, 28)}<span class="links"><b>Home</b><span>Cash flow</span></span></div><div class="nav dkn">${LK(F, true, 28)}<span class="links"><b>Home</b><span>Cash flow</span></span></div><figcaption>Web navigation, 28 px</figcaption></figure>
 <figure class="c"><div class="phone"><div class="home"><span class="app">${iconImg(F, 54)}<em>Pyxis</em></span><span class="app">${squircle(54, `<span style="display:block;width:54px;height:54px;background:#3b6ea5"></span>`)}<em>Mail</em></span><span class="app">${squircle(54, `<span style="display:block;width:54px;height:54px;background:#e4eae8"></span>`)}<em>Notes</em></span></div><div class="tabbar"><span class="on">${M(F, "light", 24, false)}<em>Home</em></span><span>${tabGlyph('<path d="M3 17l6-6 4 4 8-8"/>')}<em>Cash flow</em></span><span>${tabGlyph('<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6"/>')}<em>Invoices</em></span><span>${tabGlyph('<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>')}<em>More</em></span></div></div><figcaption>Home screen icon and iOS tab bar (24 pt)</figcaption></figure>
 <figure class="c"><div class="pdf"><div class="ph1">${LK(F, false, 22)}<span>Weekly brief</span></div><h4>You'll be €4,607 short on 12 February.</h4><p></p><p></p><p style="width:60%"></p></div><figcaption>PDF header, 22 px</figcaption></figure>
 <figure class="c"><div class="portal">${LK(F, true, 24)}<span class="sep"></span><span class="pt">Partner portal</span><span class="chip">Bank of Cyprus</span></div><div class="slide">${ST(F, true, 150)}<p>The compass for your money.</p></div><figcaption>Partner portal header; pitch slide hero</figcaption></figure>
</div>
</section>`;
};
const wm = wordmark("Pyxis", 60, 0, 62), el = wordmark("Πυξίς", 60, 0, 66);
const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pyxis logo v3: three finalists</title>
<!-- Licence: CC BY-SA 4.0. Generated; geometry and reasoning in brief.md. Photo: "Artisan Loaves of Bread" by Drew Coffman, CC0, via Wikimedia Commons. -->
<link href="https://fonts.googleapis.com/css2?family=Commissioner:wght@400;500;600;650&display=swap" rel="stylesheet">
<style>
:root{--ink:#0b2a30;--lime:#f2f4f3;--slate:#4b6166;--hair:#d5dedc;--copper:#a95a26}
*{box-sizing:border-box}body{margin:0;background:var(--lime);color:var(--ink);font-family:Commissioner,system-ui,sans-serif;padding:44px 48px;width:1400px;font-size:13px;line-height:1.45}
h1{font-size:30px;margin:0 0 6px;font-weight:650;letter-spacing:-.02em}p.sub{margin:0 0 20px;color:var(--slate);font-size:15px;max-width:1040px}
h2{font-size:22px;margin:0;font-weight:650;white-space:nowrap;letter-spacing:-.01em}h3{font-size:12px;color:var(--slate);margin:0 0 10px;font-weight:600}
section{border-top:1px solid var(--hair);padding:28px 0 12px;margin-top:20px}.hd{display:flex;gap:24px;align-items:baseline;margin-bottom:16px}.one{margin:0;font-size:15px;color:var(--slate)}
.row{display:grid;gap:14px;margin-bottom:14px}.vers{grid-template-columns:repeat(6,1fr)}.two{grid-template-columns:1fr 1fr}.bgs{grid-template-columns:repeat(5,1fr)}.ctx{grid-template-columns:1.3fr 1fr .95fr 1fr 1.15fr;align-items:start}
figure{margin:0;min-width:0}figcaption{font-size:11px;color:var(--slate);margin-top:8px;text-align:center}figcaption.lt{color:#d9e2df}
.t{border-radius:14px;padding:18px 8px 10px;text-align:center}.t svg{display:block;margin:0 auto}.w{background:#fff;border:1px solid var(--hair)}.l{background:var(--lime);border:1px solid var(--hair)}.d{background:var(--ink)}.d figcaption{color:#9fb2b5}.s{background:#f7e9df}
.card{background:#fff;border:1px solid var(--hair);border-radius:14px;padding:16px 18px}
.cons{display:flex;gap:18px;align-items:flex-start}.cons ul{margin:0;padding-left:16px;color:var(--ink)}.cons li{margin-bottom:7px}.cons svg{flex:none;border:1px solid var(--hair);border-radius:8px}
.sizes{display:flex;gap:22px;align-items:flex-end;padding:10px 12px;border-radius:10px;margin-bottom:8px}.sizes figure{text-align:center}.sizes svg,.sizes img{display:block;margin:0 auto}.sizes.dk{background:var(--ink)}.sizes.dk figcaption{color:#9fb2b5}
.px{image-rendering:pixelated;border-radius:3px;background:#fff}
.sq{display:inline-block;overflow:hidden;line-height:0}.sq img{display:block}
.locks{display:grid;grid-template-columns:1fr 1fr;gap:10px}.lk{display:flex;align-items:center;justify-content:center;border-radius:10px;padding:18px;min-height:96px}.lk.w{border:1px solid var(--hair)}.lk.d{background:var(--ink)}
.note{margin:6px 0 0;color:var(--slate);font-size:12.5px}.note.big{font-size:14px;color:var(--ink)}.mins{display:flex;gap:28px;align-items:flex-end;margin-top:12px}
.bg{border-radius:14px;height:132px;display:flex;flex-direction:column;align-items:center;justify-content:center;border:1px solid var(--hair)}.bg.ph{background:linear-gradient(rgba(11,42,48,.45),rgba(11,42,48,.45)),url(test-photo.jpg) center/cover;border:0}
.c{background:#fff;border:1px solid var(--hair);border-radius:14px;padding:12px;display:flex;flex-direction:column;justify-content:flex-start}.c figcaption{margin-top:auto;padding-top:10px}
.browser{background:#dfe5e3;border-radius:8px;overflow:hidden;margin-bottom:8px}.browser .tabs{display:flex;padding:6px 6px 0;gap:2px}.tab{display:flex;align-items:center;gap:7px;padding:6px 9px;border-radius:7px 7px 0 0;font-size:11px;max-width:150px;white-space:nowrap;overflow:hidden;color:#4b6166}.tab b{font-weight:500;overflow:hidden;text-overflow:ellipsis}.tab i{font-style:normal;opacity:.6}.tab svg{flex:none}.tab.on{background:#fff;color:var(--ink);max-width:210px}.browser .bar{background:#fff;padding:6px 8px}.bar span{display:block;background:#f2f4f3;border-radius:20px;padding:3px 10px;font-size:10.5px;color:#4b6166}
.browser.dk{background:#1d2426}.browser.dk .tab{color:#9fb2b5}.browser.dk .tab.on{background:#343c3e;color:#fff}.browser.dk .bar{background:#343c3e}.browser.dk .bar span{background:#1d2426;color:#9fb2b5}
.nav{display:flex;align-items:center;justify-content:space-between;border:1px solid var(--hair);border-radius:10px;padding:10px 12px;margin-bottom:8px}.nav .links{display:flex;gap:12px;font-size:11.5px;color:var(--slate);white-space:nowrap}.nav .links b{color:var(--ink);font-weight:600}.nav.dkn{background:var(--ink);border:0}.nav.dkn .links{color:#9fb2b5}.nav.dkn .links b{color:#fff}
.phone{border:1px solid var(--hair);border-radius:18px;overflow:hidden;background:linear-gradient(160deg,#2d5560,#0b2a30)}.home{display:flex;gap:9px;padding:14px 10px 16px}.app{display:flex;flex-direction:column;align-items:center;gap:4px}.app em{font-style:normal;font-size:10px;color:#fff}
.tabbar{display:flex;justify-content:space-around;background:#fff;padding:7px 4px 9px;border-top:1px solid var(--hair)}.tabbar span{display:flex;flex-direction:column;align-items:center;gap:2px;color:#768e92}.tabbar em{font-style:normal;font-size:9.5px}.tabbar .on{color:#1b6a60}.tabbar .on em{font-weight:600}
.pdf{border:1px solid var(--hair);border-radius:4px;padding:14px 14px 18px;box-shadow:0 1px 4px rgba(11,42,48,.08)}.ph1{display:flex;justify-content:space-between;align-items:center;gap:8px;white-space:nowrap;border-bottom:1px solid var(--hair);padding-bottom:8px;font-size:9.5px;color:var(--slate)}.pdf h4{font-size:13px;margin:12px 0 8px;font-weight:650}.pdf p{height:5px;background:#e4eae8;border-radius:3px;margin:6px 0}
.portal{display:flex;align-items:center;gap:8px;white-space:nowrap;overflow:hidden;background:var(--ink);border-radius:10px;padding:10px 12px;color:#fff;font-size:11px}.sep{width:1px;height:18px;background:#4b6166}.pt{color:#9fb2b5}.chip{margin-left:auto;background:#163c43;border-radius:20px;padding:2px 8px;font-size:9.5px;color:#86d8c7;white-space:nowrap}
.slide{background:var(--ink);border-radius:10px;margin-top:8px;padding:20px 10px 14px;text-align:center;color:#9fb2b5}.slide p{margin:10px 0 0;font-size:13px}
.wmk{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px;margin-bottom:6px}.wmk .card{display:flex;flex-direction:column;justify-content:space-between;min-height:150px}.old{font-size:74px;font-weight:650;letter-spacing:-.02em;line-height:1}
.rec{background:var(--ink);color:#fff;border-radius:16px;padding:26px 30px;margin-top:26px;display:grid;grid-template-columns:auto 1fr;gap:30px;align-items:center}.rec h2{color:#fff;white-space:normal}.rec p{color:#d9e2df;font-size:14.5px;margin:8px 0 0;max-width:900px}.rec b{color:#e39b67;font-weight:600}
.trio{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:16px 0 0}.trio a{background:#fff;border:1px solid var(--hair);border-radius:14px;padding:16px;display:flex;align-items:center;gap:16px;color:inherit;text-decoration:none}.trio b{display:block;font-size:15px;font-weight:650}.trio span{color:var(--slate)}
footer{border-top:1px solid var(--hair);margin-top:26px;padding-top:14px;font-size:11px;color:var(--slate)}
</style></head><body>
<h1>Pyxis logo v3: three finalists</h1>
<p class="sub">A proposal for the owner to choose from; nothing here is wired into the app. One needle, on the compass bearing of the constellation's own stars (β→γ Pyxidis, 016.5°), in three bodies: a copper coin, the copper ingot, and a star. Brief, contact sheet of 20 directions, construction and iOS port notes: <code>brief.md</code>. CC BY-SA 4.0.</p>
<div class="trio">${ALL.map((F, i) => `<a href="#${F.key}">${M(F, "light", 72)}<span><b>F${i + 1} · ${F.name}</b>${T[F.key].one}</span></a>`).join("")}</div>
<section><div class="hd"><h2>Wordmark</h2><p class="one">Same family as the product (Commissioner, by Kostas Bartsokas, SIL OFL), now with its flared terminals on: cut like an inscription, warmer than the plain sans. The dot of the i is the needle.</p></div>
<div class="wmk"><div class="card"><span class="old">Pyxis</span><h3 style="margin:10px 0 0">Today: weight 650, plain terminals</h3></div>
<div class="card"><svg viewBox="-2 -8 ${f(wm.width + 4)} 92" height="96">${`<path d="${wm.body}" fill="${P.ink}"/><path d="${wm.accent}" fill="${P.copper}"/>`}</svg><h3 style="margin:10px 0 0">v3: weight 600, FLAR 100, spaced by hand, needle dot (outlined, so it renders the same everywhere)</h3></div>
<div class="card"><svg viewBox="-2 -14 ${f(el.width + 4)} 104" height="104">${`<path d="${el.body}" fill="${P.ink}"/><path d="${el.accent}" fill="${P.copper}"/>`}</svg><h3 style="margin:10px 0 0">Greek-only contexts: Πυξίς, where the tonos is already a needle (copper). The brand name stays “Pyxis” in running Greek (“η Pyxis”).</h3></div></div></section>
${ALL.map(section).join("\n")}
<div class="rec">${M(ALL[0], "dark", 150)}<div><h2>Recommendation: F1 · Copper compass. Runner-up: F2 · Ingot north.</h2>
<p><b>F1</b> is the only one that says “money” and “direction” with no caption: a copper coin, a compass needle. It keeps its shape from 16 px to a slide, works in one colour, fills the app icon and the favicon without a tile, and carries all four stories at once (coin, compass, the round lid of the πυξίς, Cypriot copper).</p>
<p><b>F2</b> is the careful evolution of today's mark, for the least change in the app; it still needs the ingot explained. <b>F3</b> is the most elegant on a dark slide and the weakest at saying “money”.</p></div></div>
<footer>Drawn for Pyxis, BoC Fintech Hackathon 7.0, under CC BY-SA 4.0. Wordmark outlines: Commissioner (SIL OFL 1.1). Star positions: Hipparcos (van Leeuwen 2007). Test photo: “Artisan Loaves of Bread”, Drew Coffman, CC0, via Wikimedia Commons. Other companies are named only to describe differences; none of their artwork is reproduced.</footer>
</body></html>`;
fs.writeFileSync(OUT + "finalists.html", html);
console.log("ok", html.length);
