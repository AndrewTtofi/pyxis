// Shared geometry helpers. All output uses absolute M, L, C, Q, Z only.
export const f = (n) => { const s = (Math.round(n * 100) / 100).toFixed(2).replace(/\.?0+$/, ""); return s === "-0" ? "0" : s; };
export const rad = (d) => (d * Math.PI) / 180;
export const rot = ([x, y], deg, cx = 32, cy = 32) => { const a = rad(deg), c = Math.cos(a), s = Math.sin(a); return [cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c]; };
export const pol = (cx, cy, r, bearing) => [cx + r * Math.sin(rad(bearing)), cy - r * Math.cos(rad(bearing))]; // bearing: 0 = north, clockwise
export const poly = (pts) => "M" + pts.map((p) => f(p[0]) + " " + f(p[1])).join(" L") + "Z";
export const K = 0.5522847498;
export const circ = (cx, cy, r, cw = true) => {
  const k = K * r; const p = (x, y) => f(x) + " " + f(y);
  return cw
    ? `M${p(cx, cy - r)} C${p(cx + k, cy - r)} ${p(cx + r, cy - k)} ${p(cx + r, cy)} C${p(cx + r, cy + k)} ${p(cx + k, cy + r)} ${p(cx, cy + r)} C${p(cx - k, cy + r)} ${p(cx - r, cy + k)} ${p(cx - r, cy)} C${p(cx - r, cy - k)} ${p(cx - k, cy - r)} ${p(cx, cy - r)}Z`
    : `M${p(cx, cy - r)} C${p(cx - k, cy - r)} ${p(cx - r, cy - k)} ${p(cx - r, cy)} C${p(cx - r, cy + k)} ${p(cx - k, cy + r)} ${p(cx, cy + r)} C${p(cx + k, cy + r)} ${p(cx + r, cy + k)} ${p(cx + r, cy)} C${p(cx + r, cy - k)} ${p(cx + k, cy - r)} ${p(cx, cy - r)}Z`;
};
export const star = (cx, cy, R, r, n = 4, rotDeg = 0, long = null) => {
  const pts = [];
  for (let i = 0; i < n * 2; i++) { const b = rotDeg + (i * 180) / n; let rr = i % 2 ? r : R; if (i === 0 && long) rr = long; pts.push(pol(cx, cy, rr, b)); }
  return poly(pts);
};
// Oxhide: rectangle w x h centred, sides bowed in by sag (sx on left/right, sy on top/bottom)
export const oxhide = (cx, cy, w, h, sx, sy, deg = 0) => {
  const a = [cx - w / 2, cy - h / 2], b = [cx + w / 2, cy - h / 2], c = [cx + w / 2, cy + h / 2], d = [cx - w / 2, cy + h / 2];
  const R = (p) => rot(p, deg, cx, cy); const p = (q) => { const r = R(q); return f(r[0]) + " " + f(r[1]); };
  return `M${p(a)} Q${p([cx, cy - h / 2 + 2 * sy])} ${p(b)} Q${p([cx + w / 2 - 2 * sx, cy])} ${p(c)} Q${p([cx, cy + h / 2 - 2 * sy])} ${p(d)} Q${p([cx - w / 2 + 2 * sx, cy])} ${p(a)}Z`;
};
export const LEAN = 16.5; // compass bearing of the beta->gamma Pyxidis line (position angle, east of north)
export const ALPHA = 0.28; // alpha sits 28% of the way from beta (tail) to gamma (tip)
