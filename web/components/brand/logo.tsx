import { useId } from "react";

import { cn } from "@/lib/utils";

// Mark E2 · Ingot compass (chosen 28 Nov 2026). Traced from real artefacts: the Uluburun oxhide copper ingot
// (Cypriot copper, c. 1300 BC; photo Zunkir, CC BY-SA 4.0) at its true 1.8:1 proportions, with the compass rose
// of the Catalan Atlas (1375, public domain) cut through it. Sources: docs/brand/logo-sources.md.
const INGOT =
  "M32 20.38 C44.6 20.38 54.4 18.98 57.9 16.74 Q60.14 15.9 59.58 18.28 C54.4 21.36 52.44 26.4 52.44 32 " +
  "C52.44 37.6 54.4 42.64 59.58 45.72 Q60.14 48.1 57.9 47.26 C54.4 45.02 44.6 43.62 32 43.62 " +
  "C19.4 43.62 9.6 45.02 6.1 47.26 Q3.86 48.1 4.42 45.72 C9.6 42.64 11.56 37.6 11.56 32 " +
  "C11.56 26.4 9.6 21.36 4.42 18.28 Q3.86 15.9 6.1 16.74 C9.6 18.98 19.4 20.38 32 20.38Z";
const ROSE = "M32 22 L33.8 30.2 L40.4 32 L33.8 33.8 L32 40 L30.2 33.8 L23.6 32 L30.2 30.2Z";
const DIAGONALS =
  "M32 32 L32 29.88 L36.53 27.47 L34.12 32Z M32 32 L34.12 32 L36.53 36.53 L32 34.12Z " +
  "M32 32 L32 34.12 L27.47 36.53 L29.88 32Z M32 32 L29.88 32 L27.47 27.47 L32 29.88Z";

/**
 * The Pyxis mark: a Cypriot copper oxhide ingot with a compass rose cut through it, "the compass for your
 * money". `stars` keeps its old name for compatibility: false drops the fine diagonals below 28px. CC BY-SA 4.0.
 */
export function IngotMark({
  className,
  tone = "light",
  stars = true,
}: {
  className?: string;
  tone?: "light" | "dark";
  stars?: boolean;
}) {
  const fill = tone === "dark" ? "var(--copper-light)" : "var(--copper)";
  const mask = `pyxis-rose-${useId().replace(/:/g, "")}`;
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={cn("shrink-0", className)}>
      <defs>
        <mask id={mask} maskUnits="userSpaceOnUse" x="0" y="0" width="64" height="64">
          <rect width="64" height="64" fill="#fff" />
          <path d={stars ? `${ROSE} ${DIAGONALS}` : ROSE} fill="#000" />
        </mask>
      </defs>
      <path d={INGOT} fill={fill} stroke={fill} strokeWidth={2.4} strokeLinejoin="round" mask={`url(#${mask})`} />
    </svg>
  );
}

/** Mark + wordmark. `tone="dark"` on sea-ink surfaces. */
export function Logo({ tone = "light", className }: { tone?: "light" | "dark"; className?: string }) {
  return (
    <span className={cn("flex items-center gap-2.5", className)}>
      <IngotMark tone={tone} className="size-8" />
      <span className={cn("text-xl font-[650] tracking-tight", tone === "dark" ? "text-white" : "text-ink")}>Pyxis</span>
    </span>
  );
}
