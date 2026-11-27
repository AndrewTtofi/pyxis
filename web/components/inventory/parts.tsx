"use client";

import { ChevronDown, CircleCheck, Clock, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";

import { useI18n } from "@/lib/i18n";
import type { Level } from "@/lib/inventory-api";
import { cn } from "@/lib/utils";

const LEVEL: Record<Level, { icon: typeof CircleCheck; cls: string }> = {
  ok: { icon: CircleCheck, cls: "bg-accent text-verdigris-deep" },
  soon: { icon: Clock, cls: "bg-copper-soft text-copper-deep" },
  now: { icon: TriangleAlert, cls: "bg-shortfall text-white" },
};

/** OK / Soon / Now: an icon, a colour and a word, never colour alone. */
export function StatusBadge({ level, className }: { level: Level; className?: string }) {
  const { t } = useI18n();
  const { icon: Icon, cls } = LEVEL[level];
  return (
    <span className={cn("inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1 text-sm font-bold", cls, className)}>
      <Icon aria-hidden className="size-4" strokeWidth={2.2} />
      {t(`inv.level.${level}`)}
    </span>
  );
}

/** Technical details behind a native disclosure, with a large tap target. */
export function Details({ summary, children, className }: { summary: string; children: ReactNode; className?: string }) {
  return (
    <details className={cn("group min-w-0", className)}>
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-lg text-sm font-semibold text-verdigris-deep focus-visible:outline-2 focus-visible:outline-verdigris [&::-webkit-details-marker]:hidden">
        <ChevronDown aria-hidden className="size-4 shrink-0 transition-transform group-open:rotate-180" />
        {summary}
      </summary>
      <div className="pt-2">{children}</div>
    </details>
  );
}

/** A label/value pair inside the details. */
export function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="text-sm font-medium break-words text-ink">{children}</dd>
    </div>
  );
}

export const bigBtn = {
  primary:
    "inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-ink px-5 text-base font-semibold text-white transition-colors hover:bg-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50",
  secondary:
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-border bg-card px-4 text-sm font-semibold text-ink transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50",
};
