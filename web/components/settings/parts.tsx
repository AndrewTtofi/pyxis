import { cn } from "@/lib/utils";

/** White card used by every Settings section. */
export function Panel({ className, children }: { className?: string; children: React.ReactNode }) {
  return <div className={cn("min-w-0 rounded-xl border border-border bg-card p-4 sm:p-6", className)}>{children}</div>;
}

export type Tone = "positive" | "neutral" | "warning";

/** Small status label. Never red: red is reserved for being short of cash. */
export function StatusPill({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex max-w-full items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-medium",
        tone === "positive" && "bg-accent text-verdigris-deep",
        tone === "warning" && "bg-carob-soft text-carob-deep",
        tone === "neutral" && "bg-muted text-muted-foreground",
      )}
    >
      <span
        aria-hidden
        className={cn(
          "size-1.5 shrink-0 rounded-full",
          tone === "positive" && "bg-verdigris",
          tone === "warning" && "bg-carob",
          tone === "neutral" && "bg-muted-foreground/60",
        )}
      />
      {children}
    </span>
  );
}

export function CheckIcon({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" aria-hidden className={cn("size-4 shrink-0", className)} fill="none">
      <path d="M3.5 8.5l3 3 6-7" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function CrossIcon({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" aria-hidden className={cn("size-4 shrink-0", className)} fill="none">
      <path d="M4.5 4.5l7 7m0-7l-7 7" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

export const linkButton =
  "inline-flex min-h-11 items-center justify-center rounded-md px-3.5 text-sm font-medium transition-colors " +
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-60";
