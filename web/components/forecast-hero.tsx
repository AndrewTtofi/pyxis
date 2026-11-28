"use client";

import { useState } from "react";

import { CityForecastNote } from "@/components/city/city-prep";
import { ForecastChart } from "@/components/forecast-chart";
import { GrowthPath } from "@/components/growth/growth-path";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { MoreDetails } from "@/components/ui/decision";
import type { Forecast } from "@/lib/api";
import type { GrowthTrajectory } from "@/lib/growth-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export const HERO_CHART_ID = "forecast-chart";

export function ForecastHero({
  forecast,
  error,
  onRetry,
  path,
}: {
  forecast: Forecast | undefined;
  error: Error | undefined;
  onRetry: () => void;
  /** The 12-month path (as it is / with the plan / with the growth package), when available. */
  path?: GrowthTrajectory;
}) {
  const { t, locale } = useI18n();
  const [table, setTable] = useState(false);
  // The owner's pick wins; until then show 12 months once the bridge is in, so the story ends on growth.
  const [picked, setPicked] = useState<"days" | "months" | null>(null);
  const view = path ? (picked ?? (path.bridge_applied ? "months" : "days")) : "days";

  if (error && !forecast) return <LoadError error={error} onRetry={onRetry} />;
  if (!forecast) return <Skeleton className="h-[480px]" />;

  const s = forecast.summary;
  const city = forecast.signals ?? [];
  const short = s.gap_cents > 0;
  const planHelped = s.baseline_gap_cents > s.gap_cents;
  const buffer = s.buffer_cents ?? 0;
  const belowBuffer = s.first_below_buffer_date ?? null;
  const money = (c: number) => formatMoney(c, locale);
  const longDate = (d: string) => formatDate(d, locale, "long").replace(/ \d{4}$/, "");

  return (
    <section aria-labelledby="forecast-headline" className="pt-4 sm:pt-6">
      <h1
        id="forecast-headline"
        className={cn(
          "headline-flair max-w-4xl text-[1.75rem] leading-tight font-bold sm:text-5xl",
          short ? "text-ink" : "text-verdigris-deep",
        )}
      >
        {short ? (
          <>
            {t("forecast.short", { amount: "\u0000", date: longDate(s.lowest_date) })
              .split("\u0000")
              .flatMap((part, i) => (i === 0 ? [part] : [<span key={i} className="text-shortfall">{money(s.gap_cents)}</span>, part]))}
          </>
        ) : (
          t("forecast.ok")
        )}
      </h1>
      <p className="mt-2 max-w-3xl text-sm leading-relaxed text-muted-foreground sm:mt-3 sm:text-lg">
        {short && planHelped
          ? t("forecast.shortAfterPlan", { before: money(s.baseline_gap_cents) })
          : short
          ? t("forecast.shortSub", { date: longDate(s.first_negative_date ?? s.lowest_date) })
          : planHelped
            ? t("forecast.closedSub", { amount: money(s.baseline_gap_cents) })
            : t("forecast.okLow", { amount: money(s.lowest_balance_cents), date: longDate(s.lowest_date) })}
      </p>
      {short && path && <WhyLine why={path.why} />}
      {buffer > 0 && (
        <p
          data-testid="buffer-summary"
          className={cn(
            "mt-2 flex max-w-2xl items-start gap-2 text-sm font-medium sm:text-base",
            belowBuffer ? "text-carob-deep" : "text-verdigris-deep",
          )}
        >
          <span aria-hidden className="mt-2.5 w-4 shrink-0 border-t-2 border-dashed border-carob" />
          <span>
            {!belowBuffer
              ? t("alerts.buffer.above", { amount: money(buffer) })
              : belowBuffer === s.today
                ? t("alerts.buffer.belowToday", { amount: money(buffer) })
                : t("alerts.buffer.below", { amount: money(buffer), date: longDate(belowBuffer) })}
          </span>
        </p>
      )}

      <dl
        className={cn(
          "mt-4 grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-border bg-border",
          // No empty grey cell when a stat is hidden (e.g. nothing overdue any more).
          "[&>*:last-child:nth-child(odd)]:col-span-2 md:[&>*:last-child:nth-child(odd)]:col-span-1",
          2 + (s.at_risk_cents > 0 ? 1 : 0) + (s.vat ? 1 : 0) === 3 ? "md:grid-cols-3" : "md:grid-cols-4",
        )}
      >
        <Stat label={t("forecast.cashToday")} value={money(s.opening_balance_cents)} />
        <Stat
          label={t("forecast.lowest")}
          value={money(s.lowest_balance_cents)}
          tone={s.lowest_balance_cents < 0 ? "bad" : undefined}
        />
        {s.at_risk_cents > 0 && <Stat label={t("forecast.atRisk")} value={money(s.at_risk_cents)} tone="warn" />}
        {s.vat && <Stat label={t("forecast.vatDue", { date: formatDate(s.vat.due, locale) })} value={money(s.vat.amount_cents)} />}
      </dl>

      <div id={HERO_CHART_ID} className="mt-4 scroll-mt-24 rounded-2xl border border-border bg-card px-2 pt-3 pb-2 sm:px-5 sm:pt-4">
        {path && (
          <div role="group" aria-label={t("growth.view.label")} className="mb-2 flex px-2" data-testid="chart-view">
            <div className="inline-flex rounded-lg border border-border bg-muted/50 p-0.5">
              {(["days", "months"] as const).map((v) => (
                <button
                  key={v}
                  type="button"
                  aria-pressed={view === v}
                  onClick={() => setPicked(v)}
                  className={cn(
                    "min-h-11 rounded-md px-3 text-sm font-medium sm:px-4",
                    view === v ? "bg-card text-ink shadow-sm" : "text-muted-foreground hover:text-ink",
                  )}
                >
                  {t(v === "days" ? "growth.view.days" : "growth.view.months")}
                </button>
              ))}
            </div>
          </div>
        )}
        {view === "months" && path ? (
          <GrowthPath data={path} />
        ) : (
        <>
        <ForecastChart
          points={forecast.points}
          events={forecast.events}
          lowestDate={s.lowest_date}
          showBaseline={planHelped}
          bufferCents={buffer}
          city={city}
        />
        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 px-2 pt-1 text-sm text-muted-foreground">
          <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 sm:gap-x-5">
            <li className="flex items-center gap-2">
              <span aria-hidden className="h-0.5 w-5 bg-ink" />
              {t("forecast.balance")}
            </li>
            {city.length > 0 && (
              <li className="hidden items-center gap-2 sm:flex">
                <span aria-hidden className="h-3 w-5 rounded-sm bg-verdigris/15" />
                {t("cityLife.chart.legend")}
              </li>
            )}
            {s.lowest_balance_cents < 0 && (
              <li className="flex items-center gap-2">
                <span aria-hidden className="h-3 w-5 rounded-sm bg-shortfall/40" />
                {t("forecast.shortfall")}
              </li>
            )}
            {buffer > 0 && (
              <li className="flex items-center gap-2">
                <span aria-hidden className="w-5 border-t-2 border-dashed border-carob" />
                {t("alerts.buffer.legend")} ({money(buffer)})
              </li>
            )}
            {planHelped && (
              <li className="flex items-center gap-2">
                <span aria-hidden className="w-5 border-t-2 border-dashed border-[#7d93a8]" />
                {t("forecast.withoutPlan")}
              </li>
            )}
          </ul>
          <button
            type="button"
            onClick={() => setTable((v) => !v)}
            className="inline-flex min-h-11 items-center font-medium text-verdigris-deep underline-offset-2 hover:underline"
            aria-expanded={table}
          >
            {table ? t("forecast.hideTable") : t("forecast.showTable")}
          </button>
        </div>
        <CityForecastNote signals={city} />
        {table && <ForecastTable forecast={forecast} />}
        </>
        )}
      </div>
      <MoreDetails summary={t("forecast.howTitle")} className="mt-1">
        <p className="text-sm text-muted-foreground">{t("forecast.asOf", { date: formatDate(s.today, locale, "long") })}</p>
      </MoreDetails>
    </section>
  );
}

function WhyLine({ why }: { why: GrowthTrajectory["why"] }) {
  const { t, locale } = useI18n();
  const [open, setOpen] = useState(false);
  const month = new Intl.DateTimeFormat(locale, { month: "long" }).format(new Date(2026, why.busiest_month - 1, 15));
  const vars = {
    month: month.charAt(0).toUpperCase() + month.slice(1),
    uplift: why.busiest_month_uplift_pct,
    peak: Math.round(why.peak_share_pct),
  };
  return (
    <div className="mt-2 max-w-3xl">
      {/* On a phone the reason is clamped to two lines (the full text is still read out), with "Read more". */}
      <p data-testid="why-dip" className={cn("text-sm leading-relaxed text-ink sm:line-clamp-none sm:text-base", !open && "line-clamp-2")}>
        {why.big_bill_cents && why.big_bill_date && why.vat_cents && why.vat_date
          ? t("growth.why", {
              ...vars,
              bill: formatMoney(why.big_bill_cents, locale),
              billDate: formatDate(why.big_bill_date, locale),
              vat: formatMoney(why.vat_cents, locale),
              vatDate: formatDate(why.vat_date, locale),
            })
          : t("growth.whyNoBill", vars)}
      </p>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="inline-flex min-h-11 items-center text-sm font-medium text-verdigris-deep underline-offset-2 hover:underline sm:hidden"
      >
        {open ? t("cashflow.why.less") : t("cashflow.why.more")}
      </button>
    </div>
  );
}

function Stat({ label, value, tone }: { label: string; value: string; tone?: "bad" | "warn" }) {
  return (
    <div className="min-w-0 bg-card px-3 py-2 sm:px-5 sm:py-3">
      <dt className="text-xs text-muted-foreground sm:text-sm">{label}</dt>
      <dd
        className={cn(
          "mt-0.5 text-lg font-semibold tabular-nums sm:text-2xl",
          tone === "bad" ? "text-shortfall" : tone === "warn" ? "text-[#8a5a00]" : "text-ink",
        )}
      >
        {value}
      </dd>
    </div>
  );
}

function ForecastTable({ forecast }: { forecast: Forecast }) {
  const { t, locale } = useI18n();
  const balanceOn = new Map(forecast.points.map((p) => [p.date, p.balance_cents]));
  return (
    <div
      tabIndex={0}
      aria-label={t("forecast.chartLabel")}
      className="mt-3 max-h-80 overflow-auto border-t border-border px-1 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none sm:px-2"
    >
      <table className="w-full table-fixed text-left text-xs sm:text-sm">
        <colgroup>
          <col className="w-14 sm:w-20" />
          <col />
          <col className="w-[4.75rem] sm:w-24" />
          <col className="w-[4.75rem] sm:w-24" />
        </colgroup>
        <thead className="sticky top-0 bg-card text-muted-foreground">
          <tr>
            <th className="py-2 pr-2 font-medium sm:pr-3">{t("forecast.colDate")}</th>
            <th className="py-2 pr-2 font-medium sm:pr-3">{t("forecast.colWhat")}</th>
            <th className="py-2 pr-2 text-right font-medium sm:pr-3">€</th>
            <th className="py-2 text-right font-medium">{t("forecast.colBalance")}</th>
          </tr>
        </thead>
        <tbody>
          {forecast.events.map((e, i) => {
            const bal = balanceOn.get(e.date) ?? 0;
            return (
              <tr key={i} className="border-t border-border">
                <td className="py-1.5 pr-2 whitespace-nowrap sm:pr-3">{formatDate(e.date, locale)}</td>
                <td className="py-1.5 pr-2 break-words sm:pr-3">{e.label}</td>
                <td className="py-1.5 pr-2 text-right whitespace-nowrap sm:pr-3">{formatMoney(e.amount_cents, locale, { sign: true })}</td>
                <td className={cn("py-1.5 text-right whitespace-nowrap", bal < 0 && "text-shortfall")}>
                  {formatMoney(bal, locale)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
