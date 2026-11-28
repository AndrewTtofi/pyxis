import { cn } from "@/lib/utils";

import { CoinMark, WordmarkV3 } from "./logo-v3";

// Logo F1 · Copper compass (chosen 28 Nov 2026): a copper coin that is a compass, its needle on the bearing from
// β to γ Pyxidis (016.5°). Construction, colours, clear space and sizes: docs/brand/logo-v3/brief.md.
// The drawing lives in logo-v3.tsx; this file keeps the names the app has always imported. CC BY-SA 4.0.

/**
 * The Pyxis mark. `tone="dark"` on sea-ink (the coin turns copper-bright so it holds 3:1 on ink).
 * `stars` keeps its old name for compatibility: it is F1's `detail` (rim and pivot); pass false below 28px.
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
  return <CoinMark className={className} tone={tone} detail={stars} />;
}

/**
 * Mark + outlined wordmark (the needle on the i in copper). `tone="dark"` on sea-ink surfaces. `size` is the
 * mark's height in px (default 32); the wordmark is set to the same height, so the cap band is centred on the
 * coin, and the gap is 13/64 of it, as in the brief's lockup.
 */
export function Logo({ tone = "light", className, size = 32 }: { tone?: "light" | "dark"; className?: string; size?: number }) {
  return (
    <span className={cn("flex items-center", className)} style={{ gap: (size * 13) / 64 }}>
      <CoinMark tone={tone} detail={size >= 28} className="shrink-0" style={{ width: size, height: size }} />
      <WordmarkV3 tone={tone} className="w-auto shrink-0" style={{ height: size }} />
    </span>
  );
}
