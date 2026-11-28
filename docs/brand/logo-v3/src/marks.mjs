// Pyxis logo v3: finalist geometry. Everything is computed here and emitted as absolute M/L/C/Q/Z paths.
// Marks live in a 64 x 64 box (the box brandSVGPath() expects on iOS); favicons in a 16 x 16 box.
import { f, pol, poly, circ, LEAN } from "./geo.mjs";
export const PAL = { ink: "#0b2a30", inkRaised: "#163c43", lime: "#f2f4f3", white: "#ffffff", copper: "#a95a26", copperLight: "#e39b67", copperDeep: "#8c4a1e", copperShade: "#763b16", copperMid: "#c9804c", copperBright: "#c0692d", sea: "#86d8c7", verd: "#2a8a7d", verdDeep: "#1b6a60" };
const pt = (p) => f(p[0]) + " " + f(p[1]);
const isect = (p, d, q, e) => { const den = d[0] * e[1] - d[1] * e[0]; const t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den; return [p[0] + d[0] * t, p[1] + d[1] * t]; };

// Needle: a lozenge on bearing LEAN. c = pivot, L = blade length, hw = half width, gap = bar left between the
// blades in the one-colour version. `holes` are wound anticlockwise so they cut a clockwise body under either fill rule.
export const needle = (c, L, hw, gap, lean = LEAN) => {
  const tip = pol(c[0], c[1], L, lean), tail = pol(c[0], c[1], L, lean + 180), e = pol(c[0], c[1], hw, lean + 90), w = pol(c[0], c[1], hw, lean - 90);
  const k = (L - gap) / L, c2 = pol(c[0], c[1], gap, lean + 180), e2 = pol(c2[0], c2[1], hw * k, lean + 90), w2 = pol(c2[0], c2[1], hw * k, lean - 90);
  return { N: poly([tip, e, w]), S: poly([tail, w, e]), NE: poly([tip, e, c]), SE: poly([tail, c, e]), holes: poly([tip, w, e]) + " " + poly([tail, e2, w2]) };
};
// Oxhide ingot: a rectangle whose four sides bow in (cubic, depth dx / dy) and whose corners are rounded lobes.
export const oxhide = (x0, y0, x1, y1, h, dx, dy, kx = 0.34, ky = 0.34, lobe = 0.62) => {
  const W = x1 - x0 - 2 * h, H = y1 - y0 - 2 * h, sx = x0 + x1, sy = y0 + y1;
  const T0 = [x0 + h, y0], T1 = [x1 - h, y0], R0 = [x1, y0 + h], R1 = [x1, y1 - h], B0 = [x1 - h, y1], B1 = [x0 + h, y1], L0 = [x0, y1 - h], L1 = [x0, y0 + h];
  const i = isect(T0, [-kx * W, -dy], L1, [-dx, -ky * H]);
  const cTL = [x0 + (i[0] - x0) * lobe, y0 + (i[1] - y0) * lobe], cTR = [sx - cTL[0], cTL[1]], cBR = [sx - cTL[0], sy - cTL[1]], cBL = [cTL[0], sy - cTL[1]];
  return `M${pt(T0)} C${pt([T0[0] + kx * W, y0 + dy])} ${pt([T1[0] - kx * W, y0 + dy])} ${pt(T1)} Q${pt(cTR)} ${pt(R0)} C${pt([x1 - dx, R0[1] + ky * H])} ${pt([x1 - dx, R1[1] - ky * H])} ${pt(R1)} Q${pt(cBR)} ${pt(B0)} C${pt([B0[0] - kx * W, y1 - dy])} ${pt([B1[0] + kx * W, y1 - dy])} ${pt(B1)} Q${pt(cBL)} ${pt(L0)} C${pt([x0 + dx, L0[1] - ky * H])} ${pt([x0 + dx, L1[1] + ky * H])} ${pt(L1)} Q${pt(cTL)} ${pt(T0)}Z`;
};
// Lodestar: a four-point star, long on the needle's axis, short across it. r = radius of the four inner corners.
export const lodestar = (c, L, Le, r, lean = LEAN) => {
  const N = pol(c[0], c[1], L, lean), S = pol(c[0], c[1], L, lean + 180), E = pol(c[0], c[1], Le, lean + 90), W = pol(c[0], c[1], Le, lean - 90);
  const d = [45, 135, 225, 315].map((b) => pol(c[0], c[1], r, lean + b));
  return { N: poly([W, d[3], N, d[0], E]), S: poly([E, d[1], S, d[2], W]), NW: poly([c, W, d[3], N]), NE: poly([c, N, d[0], E]), SE: poly([c, E, d[1], S]), SW: poly([c, S, d[2], W]), mono: poly([N, d[0], E, d[1], S, d[2], W, d[3]]) };
};

const C = [32, 32];
const n1 = needle(C, 24, 9, 2.6), n2 = needle(C, 17.5, 6.6, 2.2);
const b1 = circ(32, 32, 29), b2 = oxhide(4, 9.5, 60, 54.5, 5, 5.4, 5.6);
export const F1 = { key: "f1", name: "Copper compass", short: "the coin", body: b1, N: n1.N, S: n1.S, rim: circ(32, 32, 27) + " " + circ(32, 32, 26.1, false), dot: circ(32, 32, 2), mono: b1 + " " + n1.holes, bbox: [3, 3, 61, 61] };
export const F2 = { key: "f2", name: "Ingot north", short: "the ingot", body: b2, N: n2.N, S: n2.S, NE: n2.NE, SE: n2.SE, mono: b2 + " " + n2.holes, bbox: [3.2, 8.7, 60.8, 55.3] };
const s3 = lodestar(C, 30, 17, 7.6);
export const F3 = { key: "f3", name: "Lodestar", short: "the star", ...s3, bbox: [15.7, 3.2, 48.3, 60.8] };
// 16 px favicons, drawn on the pixel grid (heavier needles, no fine detail).
const k1 = needle([8, 8], 6.7, 2.9, 0.9), k2 = needle([8, 8], 4.9, 2.4, 0.8), k3 = lodestar([8, 8], 8, 5.2, 2.7);
F1.fav = { body: circ(8, 8, 8), N: k1.N, S: k1.S };
F2.fav = { body: oxhide(0.2, 2.2, 15.8, 13.8, 1.3, 1.3, 1.4), N: k2.N, S: k2.S };
F3.fav = { N: k3.N, S: k3.S };
export const ALL = [F1, F2, F3];

// Paint layers per version: [d, fill]. ver: light | dark | mono | mono-rev | copper.
export const layers = (F, ver, detail = true) => {
  const P = PAL, dark = ver === "dark";
  if (ver === "mono" || ver === "mono-rev" || ver === "copper") return [[F.mono, ver === "mono" ? P.ink : ver === "mono-rev" ? P.white : P.copper]];
  if (F.key === "f3") return detail ? [[F.NW, dark ? P.copperLight : P.copper], [F.NE, dark ? P.copperMid : P.copperDeep], [F.SW, dark ? P.sea : P.verdDeep], [F.SE, dark ? P.verd : P.ink]] : [[F.N, dark ? P.copperLight : P.copper], [F.S, dark ? P.sea : P.ink]];
  const body = dark ? P.copperBright : P.copper, out = [[F.body, body]];
  if (detail && F.rim) out.push([F.rim, dark ? P.copperDeep : P.copperShade]);
  out.push([F.N, P.white], [F.S, P.ink]);
  if (detail && F.dot) out.push([F.dot, body]);
  if (detail && F.NE) out.push([F.NE, "#f1e2d6"], [F.SE, P.inkRaised]);
  return out;
};
export const favLayers = (F) => F.key === "f3" ? [[F.fav.N, PAL.copper], [F.fav.S, PAL.verd]] : [[F.fav.body, PAL.copper], [F.fav.N, PAL.white], [F.fav.S, PAL.ink]];
export const paint = (ls) => ls.map(([d, c]) => `<path d="${d}" fill="${c}"/>`).join("");
export const inner = (F, ver, detail) => paint(layers(F, ver, detail));
