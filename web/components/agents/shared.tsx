"use client";

import type { ProposalStatus } from "@/lib/agents-api";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const STATUS_TONE: Record<ProposalStatus, string> = {
  proposed: "bg-carob-soft text-ink",
  approved: "bg-secondary text-ink",
  executed: "bg-accent text-verdigris-deep",
  rejected: "bg-secondary text-muted-foreground",
  failed: "bg-shortfall-soft text-ink",
};

const STATUS_DOT: Record<ProposalStatus, string> = {
  proposed: "bg-carob",
  approved: "bg-ink/50",
  executed: "bg-verdigris",
  rejected: "bg-muted-foreground/60",
  failed: "bg-shortfall",
};

export function StatusBadge({ status, label }: { status: ProposalStatus; label?: string }) {
  const { t } = useI18n();
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-semibold",
        STATUS_TONE[status],
      )}
    >
      <span aria-hidden className={cn("size-1.5 shrink-0 rounded-full", STATUS_DOT[status])} />
      {label ?? t(`agents.status.${status}`)}
    </span>
  );
}

/** A text-style button with a 32px hit area (matches the plan panel's toggles). */
export function TextButton({
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      className={cn(
        "inline-flex min-h-8 items-center text-left text-sm font-medium text-verdigris-deep underline-offset-2 hover:underline",
        "rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris",
        className,
      )}
      {...props}
    />
  );
}
