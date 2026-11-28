// Writes every SVG asset for the three finalists into docs/brand/logo-v3/ and a data.json for the page/TSX.
import fs from "node:fs"; import { execFileSync } from "node:child_process";
import { f } from "./geo.mjs";
import { ALL, PAL as P, layers, favLayers, paint, inner } from "./marks.mjs";
import { wordmark } from "./wordmark.mjs";
const OUT = new URL("../", import.meta.url).pathname;
fs.mkdirSync(OUT, { recursive: true });
const head = (t) => `<!-- Pyxis logo v3 · ${t} · CC BY-SA 4.0 · geometry and credits: docs/brand/logo-v3/brief.md. Wordmark outlines from Commissioner (SIL OFL 1.1). -->`;
const svg = (vb, body, title, extra = "") => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${vb}" role="img" aria-label="${title}"${extra}>\n${head(title)}\n<title>${title}</title>\n${body.replace(/></g, ">\n<")}\n</svg>\n`;
const CAP = 27, GAP = 13, STCAP = 21, STGAP = 12;
export const lockup = (F, dark, withBg = false) => {
  const dx = 3 - F.bbox[0], tx = F.bbox[2] + dx + GAP, base = 32 + CAP / 2;
  const w = wordmark("Pyxis", CAP, tx, base), W = tx + w.width + 3;
  const body = `<g transform="translate(${f(dx)} 0)">${inner(F, dark ? "dark" : "light", true)}</g><path d="${w.body}" fill="${dark ? P.white : P.ink}"/><path d="${w.accent}" fill="${dark ? P.copperLight : P.copper}"/>`;
  return { vb: `0 0 ${f(W)} 64`, W, H: 64, body, wm: w, tx, base, dx };
};
export const stacked = (F, dark) => {
  const w0 = wordmark("Pyxis", STCAP, 0, 0), W = Math.max(64, w0.width) + 6, mh = F.bbox[3] + STGAP, base = mh + STCAP, H = base + 0.3 * STCAP + 3;
  const w = wordmark("Pyxis", STCAP, (W - w0.width) / 2, base);
  const body = `<g transform="translate(${f((W - 64) / 2)} 0)">${inner(F, dark ? "dark" : "light", true)}</g><path d="${w.body}" fill="${dark ? P.white : P.ink}"/><path d="${w.accent}" fill="${dark ? P.copperLight : P.copper}"/>`;
  return { vb: `0 0 ${f(W)} ${f(H)}`, W, H, body };
};
// iOS app icon: 1024 full-bleed ink tile (the system applies the mask); the mark sits inside the 824 px safe square
// and its main mass inside the 640 px keyline circle.
export const ICON = { f1: 10.6, f2: 10.9, f3: 11.3 }; // scale of the 64-box mark
export const icon = (F) => { const s = ICON[F.key]; return `<path d="M0 0 L1024 0 L1024 1024 L0 1024Z" fill="${P.ink}"/><g transform="translate(512 512) scale(${s}) translate(-32 -32)">${inner(F, "dark", true)}</g>`; };
if (process.argv[1].endsWith("build.mjs")) {
const data = { palette: P, finalists: {} };
for (const F of ALL) {
  const k = F.key, w = (n, s) => fs.writeFileSync(OUT + `${k}-${n}`, s);
  w("mark.svg", svg("0 0 64 64", inner(F, "light", true), `Pyxis mark, ${F.name}`));
  w("mark-dark.svg", svg("0 0 64 64", inner(F, "dark", true), `Pyxis mark, ${F.name}, for dark surfaces`));
  w("mark-small.svg", svg("0 0 64 64", inner(F, "light", false), `Pyxis mark, ${F.name}, simplified for 20-27 px`));
  w("mono.svg", svg("0 0 64 64", inner(F, "mono", true), `Pyxis mark, ${F.name}, one colour`));
  w("mono-reverse.svg", svg("0 0 64 64", inner(F, "mono-rev", true), `Pyxis mark, ${F.name}, one colour reversed`));
  w("favicon.svg", svg("0 0 16 16", paint(favLayers(F)), `Pyxis favicon, ${F.name}`));
  w("icon.svg", svg("0 0 1024 1024", icon(F), `Pyxis app icon, ${F.name}`));
  for (const dark of [false, true]) { const l = lockup(F, dark), s = stacked(F, dark); w(`lockup${dark ? "-dark" : ""}.svg`, svg(l.vb, l.body, `Pyxis logo, ${F.name}`)); w(`lockup-stacked${dark ? "-dark" : ""}.svg`, svg(s.vb, s.body, `Pyxis logo, ${F.name}, stacked`)); }
  execFileSync("rsvg-convert", ["-w", "1024", "-h", "1024", "-b", P.ink, OUT + `${k}-icon.svg`, "-o", OUT + `${k}-icon-1024.png`]);
  execFileSync("python3", ["-I", "-c", `from PIL import Image; import sys; p=sys.argv[1]; im=Image.open(p).convert("RGB"); im.save(p, optimize=True); print(p.split("/")[-1], im.mode, im.size)`, OUT + `${k}-icon-1024.png`], { stdio: "inherit" });
  data.finalists[k] = { name: F.name, parts: Object.fromEntries(Object.entries(F).filter(([, v]) => typeof v === "string" && /^M/.test(v))), fav: F.fav, bbox: F.bbox, layers: { light: layers(F, "light", true), lightSmall: layers(F, "light", false), dark: layers(F, "dark", true), darkSmall: layers(F, "dark", false) } };
}
const wm = wordmark("Pyxis", CAP, 0, CAP), el = wordmark("Πυξίς", CAP, 0, CAP + 6);
data.wordmark = { cap: CAP, width: wm.width, body: wm.body, accent: wm.accent };
fs.writeFileSync(OUT + "wordmark.svg", svg(`0 -4 ${f(wm.width)} ${f(CAP * 1.3 + 6)}`, `<path d="${wm.body}" fill="${P.ink}"/><path d="${wm.accent}" fill="${P.copper}"/>`, "Pyxis wordmark"));
fs.writeFileSync(OUT + "wordmark-el.svg", svg(`0 -4 ${f(el.width)} ${f(CAP * 1.3 + 12)}`, `<path d="${el.body}" fill="${P.ink}"/><path d="${el.accent}" fill="${P.copper}"/>`, "Πυξίς, the wordmark in Greek (for Greek-only contexts)"));

console.log(fs.readdirSync(OUT).length, "files");
}
