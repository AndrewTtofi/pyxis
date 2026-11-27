"use client";

import type { CashflowSummary } from "@/lib/cashflow-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** The 90-day totals at the top of the Payments tab (cash today and the lowest point are in the hero above). */
export function CashflowTotals({ s }: { s: CashflowSummary }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  return (
    <dl className="grid grid-cols-3 gap-px overflow-hidden rounded-lg border border-border bg-border">
      <Stat label={t("cashflow.summary.in")} value={formatMoney(s.total_in_cents, locale, { sign: true })} tone="in" />
      <Stat label={t("cashflow.summary.out")} value={formatMoney(s.total_out_cents, locale, { sign: true })} />
      <Stat
        label={t("cashflow.summary.closing", { date: formatDate(s.horizon_end, locale) })}
        value={money(s.closing_balance_cents)}
        tone={s.closing_balance_cents < 0 ? "short" : undefined}
      />
    </dl>
  );
}

/** What the owner's what-ifs do to the lowest point (top of "Test a scenario"); nothing until there is one. */
export function WhatIfEffect({ s }: { s: CashflowSummary }) {
  const { t, locale } = useI18n();
  const delta = s.lowest_balance_cents - s.lowest_without_what_ifs_cents;
  if (s.what_if_count === 0) return null;
  const text =
    delta === 0
        ? t("cashflow.summary.whatIfFlat")
        : t(s.what_if_count === 1 ? "cashflow.summary.whatIfOne" : "cashflow.summary.whatIfMany", {
            count: s.what_if_count,
            amount: formatMoney(delta, locale, { sign: true }),
          });
  return (
    <p data-testid="whatif-effect" className="max-w-3xl rounded-lg bg-accent px-4 py-3 text-base font-medium text-ink">
      {text}
    </p>
  );
}

function Stat({
  label,
  value,
  tone,
  className,
}: {
  label: string;
  value: string;
  tone?: "in" | "short";
  className?: string;
}) {
  return (
    <div className={cn("min-w-0 bg-card px-3 py-2.5 sm:px-4 sm:py-3", className)}>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd
        className={cn(
          "mt-0.5 text-base font-semibold tabular-nums sm:text-2xl",
          tone === "short" ? "text-shortfall" : tone === "in" ? "text-verdigris-deep" : "text-ink",
        )}
      >
        {value}
      </dd>
    </div>
  );
}
