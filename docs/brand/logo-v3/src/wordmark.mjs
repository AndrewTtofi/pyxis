// "Pyxis" drawn from Commissioner (SIL OFL 1.1) at wght 600, FLAR 100, VOLM 0, as outlines. The dot of the i is
// replaced by a small needle (a lozenge on the mark's bearing). Paths use absolute M/L/Q/Z.
import fs from "node:fs";
import { f, pol, poly, LEAN } from "./geo.mjs";
const G = JSON.parse(fs.readFileSync(new URL("./glyphs.json", import.meta.url)));
const KERN = { Py: -44, yx: -6, xi: 4, is: -4, "Πυ": -16, "υξ": -6, "ξί": -6, "ίς": -6 }; // font units (2000/em), set by eye
const TRACK = 0;
export const wordmark = (text, cap, x0 = 0, base = 0) => {
  const s = cap / G.cap; let x = 0; const body = [], accent = [];
  const X = (v) => f(x0 + (x + v) * s), Y = (v) => f(base - v * s);
  [...text].forEach((ch, i) => {
    const g = G.glyphs[ch];
    g.contours.forEach((c, ci) => {
      const isMark = (ch === "i" || ch === "ί") && c.bbox[1] > G.xh;
      if (isMark && ch === "i") {
        const cx = x0 + (x + (c.bbox[0] + c.bbox[2]) / 2) * s, cy = base - ((c.bbox[1] + c.bbox[3]) / 2) * s + (c.bbox[2] - c.bbox[0]) * s * 0.06, d = (c.bbox[2] - c.bbox[0]) * s;
        accent.push(poly([pol(cx, cy, d * 0.68, LEAN), pol(cx, cy, d * 0.44, LEAN + 90), pol(cx, cy, d * 0.68, LEAN + 180), pol(cx, cy, d * 0.44, LEAN - 90)]));
        return;
      }
      let d = "", last = null;
      for (const [op, a] of c.ops) {
        if (op === "moveTo") { d += `M${X(a[0][0])} ${Y(a[0][1])}`; last = a[0]; }
        else if (op === "lineTo") { d += ` L${X(a[0][0])} ${Y(a[0][1])}`; last = a[0]; }
        else if (op === "qCurveTo") { for (let j = 0; j < a.length - 1; j++) { const c1 = a[j], end = j === a.length - 2 ? a[j + 1] : [(a[j][0] + a[j + 1][0]) / 2, (a[j][1] + a[j + 1][1]) / 2]; d += ` Q${X(c1[0])} ${Y(c1[1])} ${X(end[0])} ${Y(end[1])}`; last = end; } }
        else if (op === "curveTo") { d += ` C${a.map((p) => `${X(p[0])} ${Y(p[1])}`).join(" ")}`; }
        else if (op === "closePath") d += "Z";
      }
      (isMark ? accent : body).push(d);
    });
    x += g.adv + TRACK + (KERN[ch + ([...text][i + 1] ?? "")] ?? 0);
  });
  const adv = (x - TRACK) * s;
  return { body: body.join(" "), accent: accent.join(" "), width: adv, desc: 0.3 * cap };
};
