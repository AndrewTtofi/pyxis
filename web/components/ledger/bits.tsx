"use client";

import { Check, Clock, X } from "lucide-react";
import Link from "next/link";

import type { ProposalRef } from "@/lib/ledger-api";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { cn } from "@/lib/utils";

/** Accessible dark carob for text on light backgrounds (carob itself is too light for text). */
export const CAROB_TEXT = "text-carob-deep";

export type Tone = "late" | "done" | "neutral";

/** Status as icon + colour + word (✕ late, ✓ done, a clock for "not yet"), never colour alone. */
export function StatusPill({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  const Icon = tone === "late" ? X : tone === "done" ? Check : Clock;
  return (
    <span
      className={cn(
        "inline-flex max-w-full items-center gap-1.5 rounded-full px-2.5 py-0.5 text-sm font-semibold break-words",
        tone === "late" && `bg-carob-soft ${CAROB_TEXT}`,
        tone === "done" && "bg-accent text-verdigris-deep",
        tone === "neutral" && "bg-secondary text-ink",
      )}
    >
      <Icon aria-hidden className="size-4 shrink-0" strokeWidth={2.4} />
      <span className="min-w-0">{children}</span>
    </span>
  );
}

/** Picks the ".one" or ".other" form of a counted message. */
export function usePlural() {
  const { t } = useI18n();
  return (base: string, count: number, vars: Record<string, string | number> = {}) =>
    t(`${base}.${count === 1 ? "one" : "other"}` as keyof Messages, { count, ...vars });
}

/** A pending agent proposal for this item, with a link to approve it in the plan. */
export function Suggestion({ proposal }: { proposal: ProposalRef }) {
  const { t } = useI18n();
  return (
    <p className="mt-1.5 text-sm text-ink">
      <span>{t(`ledger.suggest.${proposal.kind}` as keyof Messages)}</span>{" "}
      <Link
        href="/cashflow#plan"
        className="inline-flex min-h-11 items-center font-medium text-verdigris-deep underline underline-offset-2 hover:text-verdigris"
      >
        {t("ledger.review")}
      </Link>
    </p>
  );
}
