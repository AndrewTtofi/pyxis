"use client";

import { AlertTriangle, Check, Clock, Minus, X } from "lucide-react";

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

// Icon + colour + word, never colour alone.
const STATUS_ICON: Record<ProposalStatus, typeof Check> = {
  proposed: AlertTriangle,
  approved: Clock,
  executed: Check,
  rejected: Minus,
  failed: X,
};

export function StatusBadge({ status, label }: { status: ProposalStatus; label?: string }) {
  const { t } = useI18n();
  const Icon = STATUS_ICON[status];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-sm font-semibold",
        STATUS_TONE[status],
      )}
    >
      <Icon aria-hidden className="size-4 shrink-0" strokeWidth={2.4} />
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
        "inline-flex min-h-11 items-center text-left text-base font-semibold text-verdigris-deep underline-offset-2 hover:underline",
        "rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris",
        className,
      )}
      {...props}
    />
  );
}
