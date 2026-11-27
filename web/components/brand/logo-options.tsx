import { useId } from "react";

import { cn } from "@/lib/utils";

/*
 * Logo E options, traced from real historical images (see docs/brand/logo-sources.md and
 * docs/brand/narrative.md, "Logo E options"). NOT wired into the app: the owner picks one first.
 * Each mark has the same props as `IngotMark` (className, tone, stars), so applying one is a rename
 * in `logo.tsx`. `stars={false}` drops the fine detail for sizes under 28px. CC BY-SA 4.0.
 * Geometry is generated from real star positions (Hipparcos) and traced outlines; keep the numbers.
 */

type MarkProps = { className?: string; tone?: "light" | "dark"; stars?: boolean };

function palette(tone: "light" | "dark") {
  return tone === "dark"
    ? { main: "var(--copper-light)", second: "var(--sea)", third: "var(--sea)", rose: "var(--limestone)" }
    : { main: "var(--copper)", second: "var(--ink)", third: "var(--verdigris-deep)", rose: "var(--ink)" };
}

function useMaskId(prefix: string) {
  return `${prefix}-${useId().replace(/:/g, "")}`;
}

// E1 · Lacaille's compass: the compass box of Lacaille's 1763 chart, with a needle that pivots on
// alpha Pyxidis and points along the real alpha-gamma line (15.7 degrees west of north).
const E1_BOX = "M14 5.5 H50 A8.5 8.5 0 0 1 58.5 14 V50 A8.5 8.5 0 0 1 50 58.5 H14 A8.5 8.5 0 0 1 5.5 50 V14 A8.5 8.5 0 0 1 14 5.5Z";
const E1_NORTH = "M24.68 35.26 L26.58 13.95 L39.32 31.14Z";
const E1_SOUTH = "M24.68 35.26 L37.42 52.45 L39.32 31.14Z";
const E1_GAMMA = "M25.33 9.52 L27.39 12.5 L31.01 12.7 L28.03 14.76 L27.83 18.38 L25.77 15.39 L22.15 15.19 L25.14 13.14Z";
const E1_CUTS = "M30.75 28.77 L32.76 31.84 L35.47 32.22 L33.36 33.96 L33.25 37.63 L31.24 34.56 L28.53 34.18 L30.64 32.44Z M33.63 37.59 L35.03 39.72 L36.62 40.07 L35.45 41.2 L35.37 43.75 L33.97 41.61 L32.38 41.26 L33.55 40.13Z";

export function LacailleMark({ className, tone = "light", stars = true }: MarkProps) {
  const p = palette(tone);
  const mask = useMaskId("pyxis-e1");
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={cn("shrink-0", className)}>
      <path d={E1_BOX} fill="none" stroke={p.main} strokeWidth={4.6} />
      {stars && (
        <defs>
          <mask id={mask} maskUnits="userSpaceOnUse" x="0" y="0" width="64" height="64">
            <rect width="64" height="64" fill="#fff" />
            <path d={E1_CUTS} fill="#000" />
          </mask>
        </defs>
      )}
      <g mask={stars ? `url(#${mask})` : undefined}>
        <path d={E1_SOUTH} fill={p.second} />
        <path d={E1_NORTH} fill={p.main} />
        {stars && <path d={E1_GAMMA} fill={p.main} />}
      </g>
    </svg>
  );
}

// E2 · Ingot compass: the Uluburun oxhide ingot (Cypriot copper, c. 1300 BC) traced at its true
// proportions, with the Catalan Atlas (1375) compass rose cut through it.
const E2_INGOT = "M32 20.38 C44.6 20.38 54.4 18.98 57.9 16.74 Q60.14 15.9 59.58 18.28 C54.4 21.36 52.44 26.4 52.44 32 C52.44 37.6 54.4 42.64 59.58 45.72 Q60.14 48.1 57.9 47.26 C54.4 45.02 44.6 43.62 32 43.62 C19.4 43.62 9.6 45.02 6.1 47.26 Q3.86 48.1 4.42 45.72 C9.6 42.64 11.56 37.6 11.56 32 C11.56 26.4 9.6 21.36 4.42 18.28 Q3.86 15.9 6.1 16.74 C9.6 18.98 19.4 20.38 32 20.38Z";
const E2_ROSE = "M32 22 L33.8 30.2 L40.4 32 L33.8 33.8 L32 40 L30.2 33.8 L23.6 32 L30.2 30.2Z";
const E2_DIAGONALS = "M32 32 L32 29.88 L36.53 27.47 L34.12 32Z M32 32 L34.12 32 L36.53 36.53 L32 34.12Z M32 32 L32 34.12 L27.47 36.53 L29.88 32Z M32 32 L29.88 32 L27.47 27.47 L32 29.88Z";

export function IngotCompassMark({ className, tone = "light", stars = true }: MarkProps) {
  const p = palette(tone);
  const mask = useMaskId("pyxis-e2");
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={cn("shrink-0", className)}>
      <defs>
        <mask id={mask} maskUnits="userSpaceOnUse" x="0" y="0" width="64" height="64">
          <rect width="64" height="64" fill="#fff" />
          <path d={stars ? `${E2_ROSE} ${E2_DIAGONALS}` : E2_ROSE} fill="#000" />
        </mask>
      </defs>
      <path
        d={E2_INGOT}
        fill={p.main}
        stroke={p.main}
        strokeWidth={2.4}
        strokeLinejoin="round"
        mask={`url(#${mask})`}
      />
    </svg>
  );
}

// E3 · Compass rose of stars: the Catalan Atlas rose whose north point is beta, alpha and gamma
// Pyxidis, in their true order and brightness.
const E3_STARS = "M32 3.5 L33.16 6.24 L35.9 7.4 L33.16 8.56 L32 11.3 L30.84 8.56 L28.1 7.4 L30.84 6.24Z M32 10 L33.31 13.09 L36.4 14.4 L33.31 15.71 L32 18.8 L30.69 15.71 L27.6 14.4 L30.69 13.09Z M32 18.1 L33.01 20.49 L35.4 21.5 L33.01 22.51 L32 24.9 L30.99 22.51 L28.6 21.5 L30.99 20.49Z";
const E3_CARDINALS = "M32 35 L36.1 30.9 L57 35 L36.1 39.1Z M32 35 L36.1 39.1 L32 60 L27.9 39.1Z M32 35 L27.9 39.1 L7 35 L27.9 30.9Z";
const E3_DIAGONALS = "M32 35 L32 30.6 L42.25 24.75 L36.4 35Z M32 35 L36.4 35 L42.25 45.25 L32 39.4Z M32 35 L32 39.4 L21.75 45.25 L27.6 35Z M32 35 L27.6 35 L21.75 24.75 L32 30.6Z";

export function StarRoseMark({ className, tone = "light", stars = true }: MarkProps) {
  const p = palette(tone);
  const mask = useMaskId("pyxis-e3");
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={cn("shrink-0", className)}>
      <defs>
        <mask id={mask} maskUnits="userSpaceOnUse" x="0" y="0" width="64" height="64">
          <rect width="64" height="64" fill="#fff" />
          <path d={E3_STARS} fill="#000" stroke="#000" strokeWidth={2.6} strokeLinejoin="round" />
        </mask>
      </defs>
      <g mask={`url(#${mask})`}>
        {stars && (
          <>
            <circle cx={32} cy={35} r={13.5} fill="none" stroke={p.third} strokeWidth={1.6} />
            <path d={E3_DIAGONALS} fill={p.third} />
          </>
        )}
        <path d={E3_CARDINALS} fill={p.rose} />
      </g>
      <path d={E3_STARS} fill={p.main} />
    </svg>
  );
}

export const LOGO_OPTIONS = {
  e1: { name: "E1 · Lacaille's compass", Mark: LacailleMark },
  e2: { name: "E2 · Ingot compass", Mark: IngotCompassMark },
  e3: { name: "E3 · Compass rose of stars", Mark: StarRoseMark },
} as const;

export type LogoOptionId = keyof typeof LOGO_OPTIONS;

/** Mark + wordmark for one option, same layout as `Logo` in logo.tsx. `tone="dark"` on sea-ink surfaces. */
export function LogoOption({
  option,
  tone = "light",
  className,
}: {
  option: LogoOptionId;
  tone?: "light" | "dark";
  className?: string;
}) {
  const { Mark } = LOGO_OPTIONS[option];
  return (
    <span className={cn("flex items-center gap-2.5", className)}>
      <Mark tone={tone} className="size-8" />
      <span className={cn("text-xl font-[650] tracking-tight", tone === "dark" ? "text-white" : "text-ink")}>Pyxis</span>
    </span>
  );
}
