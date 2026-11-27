"use client";

import Link from "next/link";

import type { ProposalRef } from "@/lib/ledger-api";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { cn } from "@/lib/utils";

/** Accessible dark carob for text on light backgrounds (carob itself is too light for text). */
export const CAROB_TEXT = "text-carob-deep";

export type Tone = "late" | "done" | "neutral";

export function StatusPill({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  return (
    <span
      className={cn(
        "inline-block max-w-full rounded-md px-2 py-0.5 text-xs leading-5 font-semibold break-words",
        tone === "late" && `bg-carob-soft ${CAROB_TEXT}`,
        tone === "done" && "bg-accent text-verdigris-deep",
        tone === "neutral" && "bg-secondary text-ink/80",
      )}
    >
      {children}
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
        className="inline-flex min-h-8 items-center font-medium text-verdigris-deep underline underline-offset-2 hover:text-verdigris"
      >
        {t("ledger.review")}
      </Link>
    </p>
  );
}
