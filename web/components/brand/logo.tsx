import { cn } from "@/lib/utils";

/** The Pyxis mark: a Bronze Age oxhide copper ingot (Cyprus is named for its copper). CC BY-SA 4.0. */
export function IngotMark({ className, tone = "light" }: { className?: string; tone?: "light" | "dark" }) {
  const fill = tone === "dark" ? "var(--copper-light)" : "var(--copper)";
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={cn("shrink-0", className)}>
      <path
        d="M7 14 Q32 23 57 14 Q50 32 57 50 Q32 41 7 50 Q14 32 7 14Z"
        fill={fill}
        stroke={fill}
        strokeWidth={5}
        strokeLinejoin="round"
      />
    </svg>
  );
}

/** Mark + wordmark. `tone="dark"` on sea-ink surfaces. */
export function Logo({ tone = "light", className }: { tone?: "light" | "dark"; className?: string }) {
  return (
    <span className={cn("flex items-center gap-2.5", className)}>
      <IngotMark tone={tone} className="size-7" />
      <span className={cn("text-xl font-[650] tracking-tight", tone === "dark" ? "text-white" : "text-ink")}>Pyxis</span>
    </span>
  );
}
