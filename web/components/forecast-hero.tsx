"use client";

import { useState } from "react";

import { ForecastChart } from "@/components/forecast-chart";
import { LoadError } from "@/components/load-error";
import { SignalStrip } from "@/components/signal-strip";
import { Skeleton } from "@/components/section";
import type { Forecast } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export function ForecastHero({
  forecast,
  error,
  onRetry,
}: {
  forecast: Forecast | undefined;
  error: Error | undefined;
  onRetry: () => void;
}) {
  const { t, locale } = useI18n();
  const [table, setTable] = useState(false);

  if (error && !forecast) return <LoadError error={error} onRetry={onRetry} />;
  if (!forecast) return <Skeleton className="h-[480px]" />;

  const s = forecast.summary;
  const short = s.gap_cents > 0;
  const planHelped = s.baseline_gap_cents > s.gap_cents;
  const buffer = s.buffer_cents ?? 0;
  const belowBuffer = s.first_below_buffer_date ?? null;
  const money = (c: number) => formatMoney(c, locale);
  const longDate = (d: string) => formatDate(d, locale, "long").replace(/ \d{4}$/, "");

  return (
    <section aria-labelledby="forecast-headline" className="pt-8">
      <h1
        id="forecast-headline"
        className={cn(
          "headline-flair max-w-4xl text-3xl leading-tight font-bold sm:text-5xl",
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
      <p className="mt-3 max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
        {short && planHelped
          ? t("forecast.shortAfterPlan", { before: money(s.baseline_gap_cents) })
          : short
          ? t("forecast.shortSub", { date: longDate(s.first_negative_date ?? s.lowest_date) })
          : planHelped
            ? t("forecast.closedSub", { amount: money(s.baseline_gap_cents) })
            : t("forecast.okLow", { amount: money(s.lowest_balance_cents), date: longDate(s.lowest_date) })}
      </p>
      {buffer > 0 && (
        <p
          data-testid="buffer-summary"
          className={cn(
            "mt-3 flex max-w-2xl items-start gap-2 text-base font-medium",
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

      <dl className="mt-6 flex flex-wrap gap-x-10 gap-y-3">
        <Stat label={t("forecast.cashToday")} value={money(s.opening_balance_cents)} />
        <Stat
          label={t("forecast.lowest")}
          value={money(s.lowest_balance_cents)}
          tone={s.lowest_balance_cents < 0 ? "bad" : undefined}
        />
        {s.at_risk_cents > 0 && <Stat label={t("forecast.atRisk")} value={money(s.at_risk_cents)} tone="warn" />}
        {s.vat && <Stat label={t("forecast.vatDue", { date: formatDate(s.vat.due, locale) })} value={money(s.vat.amount_cents)} />}
      </dl>

      <div className="mt-6 rounded-lg border border-border bg-card px-2 pt-2 pb-3 sm:px-4">
        <ForecastChart
          points={forecast.points}
          events={forecast.events}
          lowestDate={s.lowest_date}
          showBaseline={planHelped}
          bufferCents={buffer}
        />
        <div className="flex flex-wrap items-center justify-between gap-3 px-2 pt-1 text-sm text-muted-foreground">
          <ul className="flex flex-wrap items-center gap-x-5 gap-y-1">
            <li className="flex items-center gap-2">
              <span aria-hidden className="h-0.5 w-5 bg-ink" />
              {t("forecast.balance")}
            </li>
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
            className="inline-flex min-h-8 items-center font-medium text-verdigris-deep underline-offset-2 hover:underline"
            aria-expanded={table}
          >
            {table ? t("forecast.hideTable") : t("forecast.showTable")}
          </button>
        </div>
        {table && <ForecastTable forecast={forecast} />}
      </div>
      <SignalStrip signals={forecast.signals ?? []} />
      <p className="mt-4 text-xs text-muted-foreground">{t("forecast.asOf", { date: formatDate(s.today, locale, "long") })}</p>
    </section>
  );
}

function Stat({ label, value, tone }: { label: string; value: string; tone?: "bad" | "warn" }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd
        className={cn(
          "text-2xl font-semibold",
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
