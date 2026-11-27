"use client";

import type { CashflowSummary } from "@/lib/cashflow-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export function CashflowSummaryView({ s }: { s: CashflowSummary }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  const short = s.gap_cents > 0;
  const whatIfDelta = s.lowest_balance_cents - s.lowest_without_what_ifs_cents;

  return (
    <section aria-label={t("cashflow.title")} className="min-w-0">
      <p className="max-w-3xl text-lg leading-relaxed text-ink sm:text-xl">
        {short
          ? t("cashflow.summary.short", {
              date: formatDate(s.first_negative_date ?? s.lowest_date, locale, "long").replace(/ \d{4}$/, ""),
              amount: money(s.gap_cents),
            })
          : t("cashflow.summary.ok", { amount: money(s.lowest_balance_cents), date: formatDate(s.lowest_date, locale) })}
      </p>
      {(s.what_if_count > 0 || s.at_risk_cents > 0) && (
        <div className="mt-2 max-w-3xl space-y-1 text-sm text-muted-foreground">
          {s.what_if_count > 0 && (
            <p>
              {whatIfDelta === 0
                ? t("cashflow.summary.whatIfFlat")
                : t(s.what_if_count === 1 ? "cashflow.summary.whatIfOne" : "cashflow.summary.whatIfMany", {
                    count: s.what_if_count,
                    amount: formatMoney(whatIfDelta, locale, { sign: true }),
                  })}
            </p>
          )}
          {s.at_risk_cents > 0 && <p>{t("cashflow.summary.atRisk", { amount: money(s.at_risk_cents) })}</p>}
        </div>
      )}

      <dl className="mt-6 grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-border bg-border sm:grid-cols-3 xl:grid-cols-5">
        <Stat label={t("cashflow.summary.today")} value={money(s.opening_balance_cents)} />
        <Stat label={t("cashflow.summary.in")} value={formatMoney(s.total_in_cents, locale, { sign: true })} tone="in" />
        <Stat label={t("cashflow.summary.out")} value={formatMoney(s.total_out_cents, locale, { sign: true })} />
        <Stat
          label={t("cashflow.summary.lowest", { date: formatDate(s.lowest_date, locale) })}
          value={money(s.lowest_balance_cents)}
          tone={s.lowest_balance_cents < 0 ? "short" : undefined}
        />
        <Stat
          label={t("cashflow.summary.closing", { date: formatDate(s.horizon_end, locale) })}
          value={money(s.closing_balance_cents)}
          tone={s.closing_balance_cents < 0 ? "short" : undefined}
          className="col-span-2 xl:col-span-1"
        />
      </dl>
    </section>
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
    <div className={cn("min-w-0 bg-card px-4 py-3", className)}>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd
        className={cn(
          "mt-1 text-xl font-semibold tabular-nums sm:text-2xl",
          tone === "short" ? "text-shortfall" : tone === "in" ? "text-verdigris-deep" : "text-ink",
        )}
      >
        {value}
      </dd>
    </div>
  );
}
