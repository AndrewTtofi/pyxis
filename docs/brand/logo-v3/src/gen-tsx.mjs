import fs from "node:fs";
import { F1, F2, F3 } from "./marks.mjs";
import { lockup } from "./build.mjs";
import { f } from "./geo.mjs";
const l = lockup(F1, false); // wordmark in lockup coordinates; shift so it starts at x = 0
import { wordmark } from "./wordmark.mjs";
const wm = wordmark("Pyxis", 27, 0, 45.5);
const wrap = (name, d) => { const parts = d.match(/[MZ][^MZ]*/g).reduce((a, s) => { if (s === "Z") a[a.length - 1] += "Z"; else a.push(s.trim()); return a; }, []); const lines = []; let cur = ""; for (const p of parts) { if ((cur + " " + p).length > 104 && cur) { lines.push(cur); cur = p; } else cur = cur ? cur + " " + p : p; } if (cur) lines.push(cur); return lines.length === 1 ? `const ${name} = "${lines[0]}";` : `const ${name} =\n  ${lines.map((s, i) => `"${s}${i < lines.length - 1 ? " " : ""}"`).join(" +\n  ")};`; };
const src = `import { cn } from "@/lib/utils";

// Pyxis logo v3: three finalists, NOT wired into the app (the owner picks first; today's mark is logo.tsx).
// Geometry, construction and the iOS port: docs/brand/logo-v3/brief.md. Renders: docs/brand/logo-v3/finalists.png.
// All paths are absolute M/L/C/Q/Z in a 64 x 64 box, so brandSVGPath() on iOS can take them verbatim.
// Licence: CC BY-SA 4.0. Wordmark outlines: Commissioner (SIL OFL 1.1), wght 600, FLAR 100.

type MarkProps = {
  className?: string;
  /** "dark" on sea-ink surfaces. */
  tone?: "light" | "dark";
  /** Fine detail (rim, pivot, facets). Turn off below 28px. */
  detail?: boolean;
};
type LogoProps = { tone?: "light" | "dark"; className?: string };

const WHITE = "#ffffff";
const INK = "var(--ink)";
const INK_RAISED = "var(--ink-raised)";
const COPPER = "var(--copper)";
const COPPER_DEEP = "var(--copper-deep)";
const COPPER_LIGHT = "var(--copper-light)";
const COPPER_BRIGHT = "#c0692d"; // proposed token: the coin on sea-ink (3.8:1 on ink, white on it 4.0:1)
const COPPER_SHADE = "#763b16"; // proposed token: the coin's rim on light
const COPPER_MID = "#c9804c";
const FACET = "#f1e2d6";

// F1 · Copper compass: disc r 29; needle 48 x 18 on bearing 016.5 (beta to gamma Pyxidis).
${wrap("COIN", F1.body)}
${wrap("COIN_RIM", F1.rim)}
${wrap("COIN_NORTH", F1.N)}
${wrap("COIN_SOUTH", F1.S)}
${wrap("COIN_PIVOT", F1.dot)}

// F2 · Ingot north: oxhide ingot 56 x 45; needle 35 x 13.2 on the same bearing.
${wrap("INGOT", F2.body)}
${wrap("INGOT_NORTH", F2.N)}
${wrap("INGOT_SOUTH", F2.S)}
${wrap("INGOT_NORTH_FACET", F2.NE)}
${wrap("INGOT_SOUTH_FACET", F2.SE)}

// F3 · Lodestar: four-point star, 60 long on the bearing, 34 across, inner corners at r 7.6.
${wrap("STAR_NORTH", F3.N)}
${wrap("STAR_SOUTH", F3.S)}
${wrap("STAR_NW", F3.NW)}
${wrap("STAR_NE", F3.NE)}
${wrap("STAR_SW", F3.SW)}
${wrap("STAR_SE", F3.SE)}

// "Pyxis", outlined, in the lockup's own coordinates: 64 high like the marks, cap height 27, baseline 45.5.
const WORD_WIDTH = ${f(wm.width)};
${wrap("WORD", wm.body)}
${wrap("WORD_NEEDLE", wm.accent)}

function Svg({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={cn("shrink-0", className)}>
      {children}
    </svg>
  );
}

/** F1 · Copper compass: a copper coin that is a compass. Recommended. */
export function CoinMark({ className, tone = "light", detail = true }: MarkProps) {
  const dark = tone === "dark";
  const coin = dark ? COPPER_BRIGHT : COPPER;
  return (
    <Svg className={className}>
      <path d={COIN} fill={coin} />
      {detail && <path d={COIN_RIM} fill={dark ? COPPER_DEEP : COPPER_SHADE} />}
      <path d={COIN_NORTH} fill={WHITE} />
      <path d={COIN_SOUTH} fill={INK} />
      {detail && <path d={COIN_PIVOT} fill={coin} />}
    </Svg>
  );
}

/** F2 · Ingot north: the Cypriot copper ingot, compact, with the same needle. */
export function IngotNorthMark({ className, tone = "light", detail = true }: MarkProps) {
  return (
    <Svg className={className}>
      <path d={INGOT} fill={tone === "dark" ? COPPER_BRIGHT : COPPER} />
      <path d={INGOT_NORTH} fill={WHITE} />
      <path d={INGOT_SOUTH} fill={INK} />
      {detail && <path d={INGOT_NORTH_FACET} fill={FACET} />}
      {detail && <path d={INGOT_SOUTH_FACET} fill={INK_RAISED} />}
    </Svg>
  );
}

/** F3 · Lodestar: a star stretched into a compass needle, copper north and sea south. */
export function LodestarMark({ className, tone = "light", detail = true }: MarkProps) {
  const dark = tone === "dark";
  if (!detail) {
    return (
      <Svg className={className}>
        <path d={STAR_NORTH} fill={dark ? COPPER_LIGHT : COPPER} />
        <path d={STAR_SOUTH} fill={dark ? "#86d8c7" : INK} />
      </Svg>
    );
  }
  return (
    <Svg className={className}>
      <path d={STAR_NW} fill={dark ? COPPER_LIGHT : COPPER} />
      <path d={STAR_NE} fill={dark ? COPPER_MID : COPPER_DEEP} />
      <path d={STAR_SW} fill={dark ? "#86d8c7" : "#1b6a60"} />
      <path d={STAR_SE} fill={dark ? "#2a8a7d" : INK} />
    </Svg>
  );
}

/** The outlined wordmark; set its height to the mark's height and the two align (cap height 0.42 of the mark). */
export function WordmarkV3({ tone = "light", className }: LogoProps) {
  return (
    <svg viewBox={\`0 0 \${WORD_WIDTH} 64\`} role="img" aria-label="Pyxis" className={cn("shrink-0", className)}>
      <path d={WORD} fill={tone === "dark" ? WHITE : INK} />
      <path d={WORD_NEEDLE} fill={tone === "dark" ? COPPER_LIGHT : COPPER} />
    </svg>
  );
}

function lockup(Mark: (props: MarkProps) => React.ReactNode) {
  // Gap between mark and word: 13/64 of the mark's height (6.5px at 32px).
  return function Logo({ tone = "light", className }: LogoProps) {
    return (
      <span className={cn("flex items-center gap-[6.5px]", className)}>
        <Mark tone={tone} className="size-8" />
        <WordmarkV3 tone={tone} className="h-8 w-auto" />
      </span>
    );
  };
}

/** Mark + wordmark. \`tone="dark"\` on sea-ink surfaces. Same props as \`Logo\` in logo.tsx. */
export const CoinLogo = lockup(CoinMark);
export const IngotNorthLogo = lockup(IngotNorthMark);
export const LodestarLogo = lockup(LodestarMark);
`;
fs.writeFileSync(new URL("../../../../web/components/brand/logo-v3.tsx", import.meta.url), src);
console.log(src.split("\n").length, "lines");
