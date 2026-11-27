"use client";

import { useState } from "react";

import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { PeriodKey, SpendingPeriod } from "@/lib/reports-api";
import { cn } from "@/lib/utils";

import { categoryLabel, ChartCard, Legend, monthName, OUT_DEEP, pct, Swatch, TableFrame, td, th } from "./shared";

// VAT passes through to the tax office and drawings are the owner's pay: shown, but marked.
const NOT_RUNNING = new Set(["vat", "drawings"]);

export function SpendingChart({ periods }: { periods: SpendingPeriod[] }) {
  const { t, locale } = useI18n();
  const [key, setKey] = useState<PeriodKey>("last_3_months");
  const period = periods.find((p) => p.key === key) ?? periods[0];
  if (!period) return null;

  const periodLabel = (p: SpendingPeriod) =>
    p.key === "last_month"
      ? t("reports.spending.lastMonth", { month: monthName(p.start.slice(0, 7), locale) })
      : p.key === "last_3_months"
        ? t("reports.spending.last3")
        : t("reports.spending.since", { month: monthName(p.start.slice(0, 7), locale) });
  const range = t("reports.range", { start: formatDate(period.start, locale), end: formatDate(period.end, locale) });

  const cats = period.categories;
  const max = cats[0]?.amount_cents ?? 1;
  const [first, second] = cats;
  const hasMarked = cats.some((c) => NOT_RUNNING.has(c.category));

  const takeaway = first
    ? [
        t("reports.spending.takeaway", {
          cat: categoryLabel(first.category, t),
          share: pct(first.share, locale),
          period: range,
        }),
        second
          ? t("reports.spending.takeawaySecond", {
              cat: categoryLabel(second.category, t),
              share: pct(first.share + second.share, locale),
            })
          : "",
      ].join(" ")
    : t("reports.spending.empty");

  const table = (
    <TableFrame label={t("reports.spending.tableLabel", { period: range })}>
      <table className="w-full text-xs sm:text-sm">
        <caption className="sr-only">{t("reports.spending.tableLabel", { period: range })}</caption>
        <thead className="bg-muted/60 text-left text-muted-foreground">
          <tr>
            <th scope="col" className={th}>{t("reports.spending.category")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.spending.amount")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.spending.share")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {cats.map((c) => (
            <tr key={c.category}>
              <th scope="row" className={cn(td, "text-left font-medium text-ink")}>
                {categoryLabel(c.category, t)}
              </th>
              <td className={cn(td, "text-right text-ink")}>{formatMoney(c.amount_cents, locale)}</td>
              <td className={cn(td, "text-right text-ink")}>{pct(c.share, locale)}</td>
            </tr>
          ))}
          <tr className="bg-muted/30">
            <th scope="row" className={cn(td, "text-left font-semibold text-ink")}>{t("reports.spending.total")}</th>
            <td className={cn(td, "text-right font-semibold text-ink")}>{formatMoney(period.total_out_cents, locale)}</td>
            <td className={cn(td, "text-right text-ink")}>{pct(1, locale)}</td>
          </tr>
        </tbody>
      </table>
    </TableFrame>
  );

  return (
    <ChartCard
      id="spending"
      title={t("reports.spending.title")}
      takeaway={takeaway}
      controls={
        <div role="group" aria-label={t("reports.spending.periodLabel")} className="flex flex-wrap gap-1.5">
          {periods.map((p) => (
            <button
              key={p.key}
              type="button"
              aria-pressed={p.key === key}
              onClick={() => setKey(p.key)}
              className={cn(
                "inline-flex min-h-11 items-center rounded-md border px-3 text-sm font-medium transition-colors",
                p.key === key ? "border-ink bg-ink text-white" : "border-border text-ink hover:bg-muted",
              )}
            >
              {periodLabel(p)}
            </button>
          ))}
        </div>
      }
      legend={
        hasMarked ? (
          <Legend
            items={[
              { label: t("reports.spending.legendCost"), swatch: <Swatch color={OUT_DEEP} /> },
              { label: t("reports.spending.legendNotCost"), swatch: <Swatch color={OUT_DEEP} hatched /> },
            ]}
          />
        ) : undefined
      }
      table={table}
    >
      <ul className="space-y-3" aria-label={t("reports.spending.tableLabel", { period: range })}>
        {cats.map((c) => {
          const marked = NOT_RUNNING.has(c.category);
          return (
            <li key={c.category} className="min-w-0">
              <div className="flex flex-wrap items-baseline justify-between gap-x-3 text-sm">
                <span className="min-w-0 font-medium text-ink">
                  {categoryLabel(c.category, t)}
                  {marked && <span className="sr-only"> ({t("reports.spending.legendNotCost")})</span>}
                </span>
                <span className="tabular-nums text-ink">
                  <span className="font-semibold">{formatMoney(c.amount_cents, locale)}</span>
                  <span className="ml-2 inline-block min-w-[2.75rem] text-right text-muted-foreground">{pct(c.share, locale)}</span>
                </span>
              </div>
              <div aria-hidden className="mt-1 h-2.5 w-full rounded-full bg-muted">
                <div
                  className="h-full rounded-full"
                  style={{
                    width: `${Math.max(1.5, (c.amount_cents / max) * 100)}%`,
                    background: marked ? `repeating-linear-gradient(135deg, ${OUT_DEEP} 0 2px, #fff 2px 4px)` : OUT_DEEP,
                    boxShadow: marked ? `inset 0 0 0 1px ${OUT_DEEP}` : undefined,
                  }}
                />
              </div>
            </li>
          );
        })}
      </ul>
      <p className="mt-4 border-t border-border pt-3 text-sm text-ink">
        {t("reports.spending.totalLine", { amount: formatMoney(period.total_out_cents, locale), period: range })}
      </p>
    </ChartCard>
  );
}
