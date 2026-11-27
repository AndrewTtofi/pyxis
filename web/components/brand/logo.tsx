import { useId } from "react";

import { cn } from "@/lib/utils";

const INGOT = "M7 14 Q32 23 57 14 Q50 32 57 50 Q32 41 7 50 Q14 32 7 14Z";
// β, α and γ Pyxidis cut out of the ingot in a rising line: the compass needle (mark D1).
const STARS =
  "M19.50 33.30 L20.82 37.18 L24.70 38.50 L20.82 39.82 L19.50 43.70 L18.18 39.82 L14.30 38.50 L18.18 37.18Z " +
  "M32.00 23.60 L33.88 29.12 L39.40 31.00 L33.88 32.88 L32.00 38.40 L30.12 32.88 L24.60 31.00 L30.12 29.12Z " +
  "M44.50 18.50 L45.77 22.23 L49.50 23.50 L45.77 24.77 L44.50 28.50 L43.23 24.77 L39.50 23.50 L43.23 22.23Z";

/**
 * The Pyxis mark (D1): a Bronze Age oxhide copper ingot (Cyprus is named for its copper) with the three
 * brightest stars of the constellation Pyxis, the mariner's compass, cut out as a needle. Below 28px the
 * stars are dropped (`stars={false}`) so the mark stays crisp. CC BY-SA 4.0.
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
  const mask = `pyxis-stars-${useId().replace(/:/g, "")}`;
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={cn("shrink-0", className)}>
      {stars && (
        <defs>
          <mask id={mask} maskUnits="userSpaceOnUse" x="0" y="0" width="64" height="64">
            <rect width="64" height="64" fill="#fff" />
            <path d={STARS} fill="#000" />
          </mask>
        </defs>
      )}
      <path
        d={INGOT}
        fill={fill}
        stroke={fill}
        strokeWidth={5}
        strokeLinejoin="round"
        mask={stars ? `url(#${mask})` : undefined}
      />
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
