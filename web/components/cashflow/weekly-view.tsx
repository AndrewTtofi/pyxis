"use client";

import { useMemo, useState } from "react";
import { Bar, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { CashWeek } from "@/lib/cashflow-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const INK = "#0b2a30";
const VERDIGRIS = "#2b8a7e";
const OUT = "#9aabbc";
const SHORTFALL = "#c93a3a";
const AXIS = "#4b6166";

type Row = CashWeek & { inE: number; outE: number; closingE: number };

export function WeeklyView({ weeks }: { weeks: CashWeek[] }) {
  const { t, locale } = useI18n();
  const [table, setTable] = useState(false);
  const rows: Row[] = useMemo(
    () => weeks.map((w) => ({ ...w, inE: w.in_cents / 100, outE: w.out_cents / 100, closingE: w.closing_cents / 100 })),
    [weeks],
  );
  const compact = (v: number) =>
    new Intl.NumberFormat(locale, { style: "currency", currency: "EUR", notation: "compact", maximumFractionDigits: 0 }).format(v);

  return (
    <div className="min-w-0 space-y-4">
      <div className="rounded-lg border border-border bg-card px-2 pt-3 pb-2 sm:px-4">
        <ul className="flex flex-wrap gap-x-5 gap-y-1 px-2 pb-2 text-sm text-muted-foreground" aria-hidden="true">
          <li className="flex items-center gap-2">
            <span className="inline-block size-3 rounded-sm" style={{ background: VERDIGRIS }} />
            {t("cashflow.weeks.legendIn")}
          </li>
          <li className="flex items-center gap-2">
            <span className="inline-block size-3 rounded-sm" style={{ background: OUT }} />
            {t("cashflow.weeks.legendOut")}
          </li>
          <li className="flex items-center gap-2">
            <span className="inline-block h-0.5 w-4 rounded" style={{ background: INK }} />
            {t("cashflow.weeks.legendBalance")}
          </li>
        </ul>
        <div className="h-[220px] w-full sm:h-[240px]" role="img" aria-label={t("cashflow.weeks.chartLabel")}>
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barCategoryGap="22%" stackOffset="sign">
              <CartesianGrid vertical={false} stroke={INK} strokeOpacity={0.07} />
              <XAxis
                dataKey="start"
                tickFormatter={(d: string) => formatDate(d, locale)}
                tickLine={false}
                axisLine={false}
                tick={{ fill: AXIS, fontSize: 12 }}
                minTickGap={12}
              />
              <YAxis
                width={56}
                tickLine={false}
                axisLine={false}
                tick={{ fill: AXIS, fontSize: 12 }}
                tickFormatter={compact}
              />
              <ReferenceLine y={0} stroke={INK} strokeOpacity={0.35} />
              <Bar dataKey="inE" stackId="flow" fill={VERDIGRIS} radius={[3, 3, 0, 0]} isAnimationActive={false} name={t("cashflow.weeks.legendIn")} />
              <Bar dataKey="outE" stackId="flow" fill={OUT} radius={[0, 0, 3, 3]} isAnimationActive={false} name={t("cashflow.weeks.legendOut")} />
              <Line
                dataKey="closingE"
                type="monotone"
                stroke={INK}
                strokeWidth={2}
                isAnimationActive={false}
                name={t("cashflow.weeks.legendBalance")}
                dot={(props: { cx?: number; cy?: number; index?: number }) => {
                  const r = rows[props.index ?? 0];
                  return (
                    <circle
                      key={props.index}
                      cx={props.cx}
                      cy={props.cy}
                      r={r?.short ? 5 : 3}
                      fill={r?.short ? SHORTFALL : INK}
                      stroke="#fff"
                      strokeWidth={1.5}
                    />
                  );
                }}
              />
              <Tooltip
                cursor={{ fill: INK, fillOpacity: 0.05 }}
                content={({ active, payload }) => {
                  const r = active ? (payload?.[0]?.payload as Row | undefined) : undefined;
                  if (!r) return null;
                  return (
                    <div className="rounded-md border border-border bg-card px-3 py-2 text-sm shadow-md">
                      <p className="font-medium text-ink">
                        {t("cashflow.weeks.range", { start: formatDate(r.start, locale), end: formatDate(r.end, locale) })}
                      </p>
                      <p className="mt-1 text-verdigris-deep">
                        {t("cashflow.weeks.in")}: {formatMoney(r.in_cents, locale, { sign: true })}
                      </p>
                      <p className="text-ink">
                        {t("cashflow.weeks.out")}: {formatMoney(r.out_cents, locale, { sign: true })}
                      </p>
                      <p className={cn("font-semibold", r.closing_cents < 0 ? "text-shortfall" : "text-ink")}>
                        {t("cashflow.weeks.closing")}: {formatMoney(r.closing_cents, locale)}
                      </p>
                      {r.short && (
                        <p className="text-xs text-shortfall">
                          {t("cashflow.weeks.dips", { amount: formatMoney(r.lowest_cents, locale), date: formatDate(r.lowest_date, locale) })}
                        </p>
                      )}
                    </div>
                  );
                }}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <div className="flex justify-end px-2 pt-1">
          <button
            type="button"
            onClick={() => setTable((v) => !v)}
            className="inline-flex min-h-11 items-center text-sm font-medium text-verdigris-deep underline-offset-2 hover:underline"
            aria-expanded={table}
          >
            {table ? t("cashflow.weeks.hideTable") : t("cashflow.weeks.showTable")}
          </button>
        </div>
      </div>

      {table && (
        <div className="overflow-hidden rounded-lg border border-border bg-card">
          <table className="w-full table-fixed text-xs sm:text-sm">
            <caption className="sr-only">{t("cashflow.weeks.caption")}</caption>
            <colgroup>
              <col className="w-[28%] sm:w-[34%]" />
              <col />
              <col />
              <col className="w-[30%] sm:w-[26%]" />
            </colgroup>
            <thead className="bg-muted/60 text-left text-xs text-muted-foreground sm:text-sm">
              <tr>
                <th scope="col" className="px-1.5 py-2 font-medium sm:px-4">{t("cashflow.weeks.week")}</th>
                <th scope="col" className="px-1.5 py-2 text-right font-medium sm:px-4">{t("cashflow.weeks.in")}</th>
                <th scope="col" className="px-1.5 py-2 text-right font-medium sm:px-4">{t("cashflow.weeks.out")}</th>
                <th scope="col" className="px-1.5 py-2 text-right font-medium sm:px-4">{t("cashflow.weeks.closing")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {weeks.map((w) => (
                <tr key={w.start} className={w.short ? "shadow-[inset_3px_0_0_var(--shortfall)]" : undefined}>
                  <th scope="row" className="px-1.5 py-2 text-left align-top font-medium text-ink sm:px-4">
                    <span className="sm:hidden">{formatDate(w.start, locale)}</span>
                    <span className="hidden sm:inline">
                      {t("cashflow.weeks.range", { start: formatDate(w.start, locale), end: formatDate(w.end, locale) })}
                    </span>
                    {w.short && (
                      <span className="mt-0.5 block text-xs font-normal text-ink">
                        {t("cashflow.weeks.dips", { amount: formatMoney(w.lowest_cents, locale), date: formatDate(w.lowest_date, locale) })}
                      </span>
                    )}
                  </th>
                  <td className="px-1.5 py-2 text-right align-top tabular-nums text-verdigris-deep sm:px-4">
                    {formatMoney(w.in_cents, locale)}
                  </td>
                  <td className="px-1.5 py-2 text-right align-top tabular-nums text-ink sm:px-4">
                    {formatMoney(Math.abs(w.out_cents), locale)}
                  </td>
                  <td
                    className={cn(
                      "px-1.5 py-2 text-right align-top font-semibold tabular-nums sm:px-4",
                      w.closing_cents < 0 ? "text-shortfall" : "text-ink",
                    )}
                  >
                    {formatMoney(w.closing_cents, locale)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
