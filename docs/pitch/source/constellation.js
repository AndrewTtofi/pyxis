// Pyxis constellation star chart (alpha, beta, gamma Pyxidis, real RA/Dec), in a compass ring. Transparent PNG.
const sharp = require("sharp");
const out = process.argv[2];
const W = 1400, H = 1400, cx = 700, cy = 700, R = 560;
// RA (hours) / Dec (degrees), J2000
const stars = {
  beta:  { ra: 8 + 40 / 60 + 6.1 / 3600, dec: -(35 + 18 / 60 + 30 / 3600), mag: 3.97, name: "β Pyx" },
  alpha: { ra: 8 + 43 / 60 + 35.5 / 3600, dec: -(33 + 11 / 60 + 11 / 3600), mag: 3.68, name: "α Pyx" },
  gamma: { ra: 8 + 50 / 60 + 31.9 / 3600, dec: -(27 + 42 / 60 + 36 / 3600), mag: 4.01, name: "γ Pyx" },
};
const mid = { ra: 8.75, dec: -31.5 };
const scale = 62; // px per degree
const proj = ({ ra, dec }) => {
  const dx = -(ra - mid.ra) * 15 * Math.cos((mid.dec * Math.PI) / 180); // east to the left, as on a sky chart
  const dy = -(dec - mid.dec);
  return [cx + dx * scale, cy + dy * scale];
};
const P = Object.fromEntries(Object.entries(stars).map(([k, v]) => [k, proj(v)]));
// faint field stars (fixed seed)
let seed = 7; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
const field = Array.from({ length: 120 }, () => {
  const a = rnd() * Math.PI * 2, r = Math.sqrt(rnd()) * (R - 30);
  return [cx + Math.cos(a) * r, cy + Math.sin(a) * r, 0.6 + rnd() * 1.8, 0.18 + rnd() * 0.45];
});
const ticks = Array.from({ length: 72 }, (_, i) => {
  const a = (i * 5 * Math.PI) / 180, long = i % 6 === 0;
  const r1 = R, r2 = R - (long ? 26 : 12);
  return `<line x1="${cx + Math.sin(a) * r1}" y1="${cy - Math.cos(a) * r1}" x2="${cx + Math.sin(a) * r2}" y2="${cy - Math.cos(a) * r2}" stroke="#86d8c7" stroke-opacity="${long ? 0.55 : 0.25}" stroke-width="${long ? 2.5 : 1.5}"/>`;
}).join("");
const labels = [["N", 0], ["E", 90], ["S", 180], ["W", 270]].map(([t, deg]) => {
  const a = (deg * Math.PI) / 180, r = R - 58;
  return `<text x="${cx + Math.sin(a) * r}" y="${cy - Math.cos(a) * r + 11}" font-family="Helvetica, Arial" font-size="30" font-weight="700" fill="#86d8c7" fill-opacity="0.6" text-anchor="middle">${t}</text>`;
}).join("");
const star = ([x, y], mag, color) => {
  const r = 7 + (4.2 - mag) * 10;
  return `<circle cx="${x}" cy="${y}" r="${r * 3.2}" fill="url(#glow-${color})"/><circle cx="${x}" cy="${y}" r="${r}" fill="${color === "c" ? "#e39b67" : "#e8fbf6"}"/>`;
};
// needle: beta -> gamma bearing, through the centre
const [bx, by] = P.beta, [gx, gy] = P.gamma;
const ang = Math.atan2(gx - bx, -(gy - by));
const nl = R - 90;
const tip = [cx + Math.sin(ang) * nl, cy - Math.cos(ang) * nl], tail = [cx - Math.sin(ang) * nl, cy + Math.cos(ang) * nl];
const side = (s) => [cx + Math.cos(ang) * 26 * s, cy + Math.sin(ang) * 26 * s];
const [l, r] = [side(1), side(-1)];
const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">
<defs>
  <radialGradient id="glow-w"><stop offset="0" stop-color="#bff3e8" stop-opacity="0.55"/><stop offset="1" stop-color="#bff3e8" stop-opacity="0"/></radialGradient>
  <radialGradient id="glow-c"><stop offset="0" stop-color="#e39b67" stop-opacity="0.6"/><stop offset="1" stop-color="#e39b67" stop-opacity="0"/></radialGradient>
  <radialGradient id="disc"><stop offset="0" stop-color="#163c43" stop-opacity="0.9"/><stop offset="1" stop-color="#0b2a30" stop-opacity="0"/></radialGradient>
</defs>
<circle cx="${cx}" cy="${cy}" r="${R}" fill="url(#disc)"/>
<circle cx="${cx}" cy="${cy}" r="${R}" fill="none" stroke="#86d8c7" stroke-opacity="0.35" stroke-width="2"/>
<circle cx="${cx}" cy="${cy}" r="${R - 70}" fill="none" stroke="#86d8c7" stroke-opacity="0.12" stroke-width="1.5" stroke-dasharray="4 10"/>
${ticks}${labels}
${field.map(([x, y, r, o]) => `<circle cx="${x}" cy="${y}" r="${r}" fill="#e8fbf6" fill-opacity="${o}"/>`).join("")}
<polygon points="${tip.join(",")} ${l.join(",")} ${tail.join(",")} ${r.join(",")}" fill="#a95a26" fill-opacity="0.22"/>
<line x1="${tail[0]}" y1="${tail[1]}" x2="${tip[0]}" y2="${tip[1]}" stroke="#e39b67" stroke-opacity="0.5" stroke-width="2" stroke-dasharray="2 9"/>
<polyline points="${P.beta.join(",")} ${P.alpha.join(",")} ${P.gamma.join(",")}" fill="none" stroke="#86d8c7" stroke-opacity="0.85" stroke-width="3"/>
${star(P.beta, stars.beta.mag, "w")}${star(P.alpha, stars.alpha.mag, "c")}${star(P.gamma, stars.gamma.mag, "w")}
${Object.entries(P).map(([k, [x, y]]) => `<text x="${x + 30}" y="${y + 8}" font-family="Helvetica, Arial" font-size="26" fill="#e8fbf6" fill-opacity="0.75">${stars[k].name}</text>`).join("")}
<text x="${cx}" y="${cy + R + 64}" font-family="Helvetica, Arial" font-size="28" letter-spacing="6" fill="#86d8c7" fill-opacity="0.7" text-anchor="middle">PYXIS · THE MARINER'S COMPASS</text>
</svg>`;
sharp(Buffer.from(svg)).png().toFile(out).then(() => console.log("wrote", out));
