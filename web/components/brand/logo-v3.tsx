import { cn } from "@/lib/utils";

// Pyxis logo v3: the three finalists. F1 (CoinMark, CoinLogo) was chosen on 28 Nov 2026 and is wired into the app
// through logo.tsx (IngotMark, Logo); F2 and F3 stay here for reference and secondary graphics.
// Geometry, construction and the iOS port: docs/brand/logo-v3/brief.md. Renders: docs/brand/logo-v3/finalists.png.
// All paths are absolute M/L/C/Q/Z in a 64 x 64 box, so brandSVGPath() on iOS can take them verbatim.
// Licence: CC BY-SA 4.0. Wordmark outlines: Commissioner (SIL OFL 1.1), wght 600, FLAR 100.

type MarkProps = {
  className?: string;
  style?: React.CSSProperties;
  /** "dark" on sea-ink surfaces. */
  tone?: "light" | "dark";
  /** Fine detail (rim, pivot, facets). Turn off below 28px. */
  detail?: boolean;
};
type LogoProps = { tone?: "light" | "dark"; className?: string; style?: React.CSSProperties };

const WHITE = "#ffffff";
const INK = "var(--ink)";
const INK_RAISED = "var(--ink-raised)";
const COPPER = "var(--copper)";
const COPPER_DEEP = "var(--copper-deep)";
const COPPER_LIGHT = "var(--copper-light)";
const COPPER_BRIGHT = "var(--copper-bright)"; // the coin on sea-ink (3.8:1 on ink, white on it 4.0:1)
const COPPER_SHADE = "var(--copper-shade)"; // the coin's rim on light
const COPPER_MID = "#c9804c";
const FACET = "#f1e2d6";

// F1 · Copper compass: disc r 29; needle 48 x 18 on bearing 016.5 (beta to gamma Pyxidis).
const COIN =
  "M32 3 C48.02 3 61 15.98 61 32 C61 48.02 48.02 61 32 61 C15.98 61 3 48.02 3 32 C3 15.98 15.98 3 32 3Z";
const COIN_RIM =
  "M32 5 C46.91 5 59 17.09 59 32 C59 46.91 46.91 59 32 59 C17.09 59 5 46.91 5 32 C5 17.09 17.09 5 32 5 Z " +
  "M32 5.9 C17.59 5.9 5.9 17.59 5.9 32 C5.9 46.41 17.59 58.1 32 58.1 C46.41 58.1 58.1 46.41 58.1 32 C58.1 17.59 46.41 5.9 32 5.9Z";
const COIN_NORTH = "M38.82 8.99 L40.63 34.56 L23.37 29.44Z";
const COIN_SOUTH = "M25.18 55.01 L23.37 29.44 L40.63 34.56Z";
const COIN_PIVOT =
  "M32 30 C33.1 30 34 30.9 34 32 C34 33.1 33.1 34 32 34 C30.9 34 30 33.1 30 32 C30 30.9 30.9 30 32 30Z";

// F2 · Ingot north: oxhide ingot 56 x 45; needle 35 x 13.2 on the same bearing.
const INGOT =
  "M9 9.5 C24.64 15.1 39.36 15.1 55 9.5 Q62.28 7.57 60 14.5 C54.6 26.4 54.6 37.6 60 49.5 Q62.28 56.43 55 54.5 C39.36 48.9 24.64 48.9 9 54.5 Q1.72 56.43 4 49.5 C9.4 37.6 9.4 26.4 4 14.5 Q1.72 7.57 9 9.5Z";
const INGOT_NORTH = "M36.97 15.22 L38.33 33.87 L25.67 30.13Z";
const INGOT_SOUTH = "M27.03 48.78 L25.67 30.13 L38.33 33.87Z";
const INGOT_NORTH_FACET = "M36.97 15.22 L38.33 33.87 L32 32Z";
const INGOT_SOUTH_FACET = "M27.03 48.78 L32 32 L38.33 33.87Z";

// F3 · Lodestar: four-point star, 60 long on the bearing, 34 across, inner corners at r 7.6.
const STAR_NORTH =
  "M15.7 27.17 L28.37 25.32 L40.52 3.24 L38.68 28.37 L48.3 36.83Z";
const STAR_SOUTH =
  "M48.3 36.83 L35.63 38.68 L23.48 60.76 L25.32 35.63 L15.7 27.17Z";
const STAR_NW = "M32 32 L15.7 27.17 L28.37 25.32 L40.52 3.24Z";
const STAR_NE = "M32 32 L40.52 3.24 L38.68 28.37 L48.3 36.83Z";
const STAR_SW = "M32 32 L23.48 60.76 L25.32 35.63 L15.7 27.17Z";
const STAR_SE = "M32 32 L48.3 36.83 L35.63 38.68 L23.48 60.76Z";

// "Pyxis", outlined, in the lockup's own coordinates: 64 high like the marks, cap height 27, baseline 45.5.
const WORD_WIDTH = 93.08;
const WORD =
  "M2.63 45.5 Q2.85 43.29 2.94 41.24 Q3.04 39.18 3.04 36.66 L3.04 27.52 Q3.04 24.95 2.94 22.84 Q2.85 20.73 2.63 18.5 Q4.54 18.5 7.27 18.42 Q10 18.34 13.43 18.34 Q16.64 18.34 18.79 19.19 Q20.93 20.05 22.01 21.9 Q23.09 23.75 23.09 26.75 Q23.09 29.35 22.14 31.36 Q21.2 33.38 19.08 34.53 Q16.95 35.68 13.38 35.68 Q12.46 35.68 11.38 35.66 Q10.31 35.64 9.3 35.62 Q8.29 35.6 7.57 35.6 L7.57 31.4 L12.22 31.4 Q14.14 31.4 15.34 30.93 Q16.55 30.45 17.13 29.44 Q17.7 28.43 17.7 26.81 Q17.7 25.49 17.28 24.69 Q16.86 23.88 16.18 23.47 Q15.51 23.05 14.69 22.89 Q13.87 22.74 13.07 22.74 L5.7 22.74 L8.67 19.32 Q8.43 21.55 8.34 23.66 Q8.26 25.77 8.26 28.34 L8.26 36.66 Q8.26 39.18 8.34 41.24 Q8.43 43.29 8.67 45.5 " +
  "Z " +
  "M27.74 52.92 Q28.81 51.01 29.69 49.04 Q30.56 47.07 31.33 45.17 L31.12 46.14 Q30.59 44.2 29.91 42.22 Q29.23 40.24 28.53 38.35 L27.31 34.93 Q26.6 32.91 25.79 30.78 Q24.98 28.65 24.08 26.64 L29.74 26.49 Q30.24 28.67 30.8 30.76 Q31.36 32.84 31.98 35.02 L33.52 40.44 L33.94 40.44 L35.63 35.02 Q36.3 32.9 36.89 30.82 Q37.49 28.75 37.96 26.64 L43.55 26.64 Q42.88 28.17 42.29 29.59 Q41.71 31 41.04 32.7 Q40.36 34.4 39.45 36.77 L37.38 42.07 Q35.98 45.67 35.05 48.2 Q34.11 50.73 33.49 52.77 " +
  "Z " +
  "M44.62 45.5 Q45.54 44.2 46.2 43.24 Q46.85 42.27 47.4 41.41 Q47.94 40.55 48.54 39.57 L51.16 35.23 L51.18 36.36 L48.57 32.3 Q47.96 31.35 47.39 30.51 Q46.82 29.67 46.16 28.75 Q45.5 27.82 44.6 26.64 L50.54 26.49 Q51.09 27.68 51.6 28.68 Q52.11 29.68 52.73 30.8 L54.31 33.58 L54.68 33.58 L56.23 30.81 Q56.83 29.7 57.3 28.76 Q57.78 27.81 58.29 26.64 L64.22 26.64 Q63.3 27.87 62.67 28.76 Q62.03 29.64 61.49 30.44 Q60.94 31.23 60.3 32.2 L57.6 36.28 L57.35 35.2 L60.37 39.63 Q61.31 41.01 62.27 42.31 Q63.22 43.62 64.69 45.5 L58.41 45.5 Q57.89 44.42 57.39 43.5 Q56.9 42.58 56.25 41.48 L54.48 38.43 L54.14 38.43 L52.55 41.33 Q51.93 42.48 51.47 43.4 Q51.01 44.33 50.52 45.5 " +
  "Z " +
  "M67.69 45.5 Q67.88 43.45 67.98 41.53 Q68.07 39.62 68.07 37.28 L68.07 35.39 Q68.07 33.58 68.02 32.11 Q67.97 30.64 67.87 29.32 Q67.77 28 67.64 26.64 L73.32 26.5 Q73.18 27.87 73.08 29.21 Q72.99 30.56 72.94 32.05 Q72.88 33.54 72.88 35.39 L72.88 37.28 Q72.88 39.62 72.98 41.53 Q73.07 43.45 73.28 45.5 " +
  "Z " +
  "M84.19 45.97 Q82.69 45.97 81.43 45.74 Q80.17 45.52 79.15 45.23 Q78.13 44.94 77.35 44.74 L77.67 40.31 Q78.71 40.82 79.8 41.21 Q80.9 41.6 81.95 41.83 Q83 42.06 83.86 42.06 Q84.67 42.02 85.36 41.88 Q86.04 41.73 86.45 41.32 Q86.87 40.9 86.87 40.05 Q86.87 39.46 86.46 39.08 Q86.06 38.7 85.13 38.38 Q84.2 38.06 82.6 37.64 Q80.98 37.22 79.82 36.57 Q78.66 35.93 78.04 34.87 Q77.41 33.8 77.41 32.11 Q77.41 29.28 79.23 27.72 Q81.05 26.16 84.06 26.16 Q85.16 26.16 86.4 26.37 Q87.64 26.58 88.76 26.85 Q89.88 27.13 90.62 27.35 L90.31 31.74 Q89.15 31.17 88.11 30.81 Q87.07 30.45 86.27 30.28 Q85.46 30.1 84.98 30.1 Q84.36 30.14 83.75 30.32 Q83.15 30.5 82.75 30.9 Q82.35 31.29 82.35 31.97 Q82.35 32.52 82.62 32.92 Q82.88 33.32 83.63 33.67 Q84.38 34.02 85.82 34.41 Q87.8 34.97 89.12 35.58 Q90.44 36.19 91.1 37.18 Q91.76 38.17 91.76 39.88 Q91.76 41.69 90.98 43.06 Q90.2 44.43 88.53 45.2 Q86.86 45.97 84.19 45.97Z";
const WORD_NEEDLE = "M71.64 16.73 L73.05 21.52 L69.26 24.77 L67.85 19.98Z";

function Svg({
  className,
  style,
  children,
}: {
  className?: string;
  style?: React.CSSProperties;
  children: React.ReactNode;
}) {
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={cn("shrink-0", className)} style={style}>
      {children}
    </svg>
  );
}

/** F1 · Copper compass: a copper coin that is a compass. The Pyxis mark (chosen 28 Nov 2026). */
export function CoinMark({
  className,
  style,
  tone = "light",
  detail = true,
}: MarkProps) {
  const dark = tone === "dark";
  const coin = dark ? COPPER_BRIGHT : COPPER;
  return (
    <Svg className={className} style={style}>
      <path d={COIN} fill={coin} />
      {detail && <path d={COIN_RIM} fill={dark ? COPPER_DEEP : COPPER_SHADE} />}
      <path d={COIN_NORTH} fill={WHITE} />
      <path d={COIN_SOUTH} fill={INK} />
      {detail && <path d={COIN_PIVOT} fill={coin} />}
    </Svg>
  );
}

/** F2 · Ingot north: the Cypriot copper ingot, compact, with the same needle. */
export function IngotNorthMark({
  className,
  tone = "light",
  detail = true,
}: MarkProps) {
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
export function LodestarMark({
  className,
  tone = "light",
  detail = true,
}: MarkProps) {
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
export function WordmarkV3({ tone = "light", className, style }: LogoProps) {
  return (
    <svg
      viewBox={`0 0 ${WORD_WIDTH} 64`}
      role="img"
      aria-label="Pyxis"
      className={cn("shrink-0", className)}
      style={style}
    >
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

/** Mark + wordmark. `tone="dark"` on sea-ink surfaces. Same props as `Logo` in logo.tsx. */
export const CoinLogo = lockup(CoinMark);
export const IngotNorthLogo = lockup(IngotNorthMark);
export const LodestarLogo = lockup(LodestarMark);
