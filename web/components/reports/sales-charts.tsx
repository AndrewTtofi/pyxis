"use client";

import { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ComposedChart, LabelList, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { DailySales, WeekdayAverage } from "@/lib/reports-api";
import { cn } from "@/lib/utils";

import {
  AXIS,
  ChartCard,
  compactMoney,
  GRID_OPACITY,
  INK,
  Legend,
  LineSwatch,
  niceTicks,
  pct,
  Swatch,
  TableFrame,
  td,
  th,
  VERDIGRIS,
  VERDIGRIS_DEEP,
  weekdayName,
} from "./shared";

const DAY_BAR = "#a9d3cd"; // light verdigris: the daily noise behind the average line

export function WeekdayChart({ weekdays }: { weekdays: WeekdayAverage[] }) {
  const { t, locale } = useI18n();
  const withData = weekdays.filter((d) => d.days > 0);
  const best = withData.reduce((a, b) => (b.average_cents > a.average_cents ? b : a), withData[0]);
  const worst = withData.reduce((a, b) => (b.average_cents < a.average_cents ? b : a), withData[0]);
  const overall = withData.reduce((s, d) => s + d.average_cents, 0) / (withData.length || 1);
  const rows = weekdays.map((d) => ({ ...d, e: d.average_cents / 100, best: d.weekday === best?.weekday }));
  const weeks = Math.min(...withData.map((d) => d.days));
  const dayTicks = niceTicks(0, Math.max(...rows.map((r) => r.e), 1));

  const takeaway =
    best && worst && worst.average_cents > 0
      ? t("reports.weekday.takeaway", {
          best: weekdayName(best.weekday, locale),
          amount: formatMoney(best.average_cents, locale),
          pct: pct(best.average_cents / worst.average_cents - 1, locale),
          worst: weekdayName(worst.weekday, locale),
        })
      : t("reports.weekday.empty");

  const table = (
    <TableFrame label={t("reports.weekday.tableLabel")}>
      <table className="w-full text-xs sm:text-sm">
        <caption className="sr-only">{t("reports.weekday.tableLabel")}</caption>
        <thead className="bg-muted/60 text-left text-muted-foreground">
          <tr>
            <th scope="col" className={th}>{t("reports.weekday.day")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.weekday.average")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.weekday.vsAverage")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {weekdays.map((d) => (
            <tr key={d.weekday}>
              <th scope="row" className={cn(td, "text-left font-medium text-ink")}>{weekdayName(d.weekday, locale)}</th>
              <td className={cn(td, "text-right text-ink")}>{formatMoney(d.average_cents, locale)}</td>
              <td className={cn(td, "text-right text-ink")}>
                {overall ? new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 0, signDisplay: "exceptZero" }).format(d.average_cents / overall - 1) : ""}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableFrame>
  );

  return (
    <ChartCard
      id="weekday"
      title={t("reports.weekday.title")}
      takeaway={takeaway}
      note={t("reports.weekday.note", { weeks })}
      legend={
        <Legend
          items={[
            { label: t("reports.weekday.legendDay"), swatch: <Swatch color={VERDIGRIS} /> },
            { label: t("reports.weekday.legendAverage"), swatch: <LineSwatch color={INK} dashed /> },
          ]}
        />
      }
      table={table}
    >
      <div className="h-[230px] w-full sm:h-[260px]" role="img" aria-label={t("reports.weekday.chartLabel")}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 24, right: 4, bottom: 0, left: 0 }} barCategoryGap="22%">
            <CartesianGrid vertical={false} stroke={INK} strokeOpacity={GRID_OPACITY} />
            <XAxis
              dataKey="weekday"
              tickLine={false}
              axisLine={false}
              interval={0}
              tick={{ fill: AXIS, fontSize: 12 }}
              tickFormatter={(w: number) => weekdayName(w, locale, "short")}
            />
            <YAxis width={52} tickLine={false} axisLine={false} tick={{ fill: AXIS, fontSize: 12 }} ticks={dayTicks} domain={[0, dayTicks.at(-1) ?? 0]} interval={0} tickFormatter={(v: number) => compactMoney(v, locale)} />
            <Bar dataKey="e" radius={[3, 3, 0, 0]} isAnimationActive={false} name={t("reports.weekday.legendDay")}>
              {rows.map((r) => (
                <Cell key={r.weekday} fill={r.best ? VERDIGRIS_DEEP : VERDIGRIS} />
              ))}
              <LabelList
                dataKey="e"
                position="top"
                content={(p) => {
                  const { x, y, width, value, index } = p as { x: number; y: number; width: number; value: number; index: number };
                  return (
                    <text x={x + width / 2} y={y - 6} textAnchor="middle" fontSize={11} fontWeight={rows[index]?.best ? 700 : 500} fill={INK}>
                      {formatMoney(value * 100, locale)}
                    </text>
                  );
                }}
              />
            </Bar>
            <ReferenceLine y={overall / 100} stroke={INK} strokeDasharray="4 3" strokeOpacity={0.7} />
            <Tooltip
              cursor={{ fill: INK, fillOpacity: 0.05 }}
              content={({ active, payload }) => {
                const r = active ? (payload?.[0]?.payload as (typeof rows)[number] | undefined) : undefined;
                if (!r) return null;
                return (
                  <div className="rounded-md border border-border bg-card px-3 py-2 text-sm shadow-md">
                    <p className="font-medium text-ink">{weekdayName(r.weekday, locale)}</p>
                    <p className="text-verdigris-deep">{t("reports.weekday.tip", { amount: formatMoney(r.average_cents, locale), days: r.days })}</p>
                  </div>
                );
              }}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export function DailyChart({ daily }: { daily: DailySales[] }) {
  const { t, locale } = useI18n();
  const rows = useMemo(
    () => daily.map((d) => ({ ...d, e: d.card_cents / 100, avg: d.average_7d_cents == null ? null : d.average_7d_cents / 100 })),
    [daily],
  );

  const trendTicks = niceTicks(0, Math.max(...rows.map((r) => r.e), 1));
  const mean = (xs: DailySales[]) => xs.reduce((s, d) => s + d.card_cents, 0) / (xs.length || 1);
  const recent = daily.slice(-28);
  const before = daily.slice(-56, -28);
  const change = before.length === 28 ? mean(recent) / mean(before) - 1 : null;
  const takeaway =
    change == null
      ? t("reports.daily.takeawayShort", { amount: formatMoney(mean(recent), locale) })
      : t(Math.abs(change) < 0.02 ? "reports.daily.takeawayFlat" : change > 0 ? "reports.daily.takeawayUp" : "reports.daily.takeawayDown", {
          amount: formatMoney(mean(recent), locale),
          pct: pct(Math.abs(change), locale),
        });

  // Weekly table (Monday to Sunday) keeps the text alternative short.
  const weeks = useMemo(() => {
    const out: { start: string; end: string; total: number; days: number }[] = [];
    for (const d of daily) {
      const dow = (new Date(`${d.date}T12:00:00`).getDay() + 6) % 7;
      if (dow === 0 || !out.length) out.push({ start: d.date, end: d.date, total: 0, days: 0 });
      const w = out[out.length - 1];
      w.end = d.date;
      w.total += d.card_cents;
      w.days += 1;
    }
    return out;
  }, [daily]);

  const first = daily[0]?.date;
  const last = daily.at(-1)?.date;

  const table = (
    <TableFrame label={t("reports.daily.tableLabel")}>
      <table className="w-full text-xs sm:text-sm">
        <caption className="sr-only">{t("reports.daily.tableLabel")}</caption>
        <thead className="bg-muted/60 text-left text-muted-foreground">
          <tr>
            <th scope="col" className={th}>{t("reports.daily.week")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.daily.total")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.daily.perDay")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {weeks.map((w) => (
            <tr key={w.start}>
              <th scope="row" className={cn(td, "text-left font-medium text-ink")}>
                {t("reports.range", { start: formatDate(w.start, locale), end: formatDate(w.end, locale) })}
              </th>
              <td className={cn(td, "text-right text-ink")}>{formatMoney(w.total, locale)}</td>
              <td className={cn(td, "text-right text-ink")}>{formatMoney(w.total / w.days, locale)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableFrame>
  );

  return (
    <ChartCard
      id="daily"
      title={t("reports.daily.title")}
      takeaway={takeaway}
      note={first && last ? t("reports.daily.note", { start: formatDate(first, locale), end: formatDate(last, locale) }) : undefined}
      legend={
        <Legend
          items={[
            { label: t("reports.daily.legendDay"), swatch: <Swatch color={DAY_BAR} /> },
            { label: t("reports.daily.legendAverage"), swatch: <LineSwatch color={INK} /> },
          ]}
        />
      }
      table={table}
    >
      <div className="h-[240px] w-full sm:h-[280px]" role="img" aria-label={t("reports.daily.chartLabel")}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barCategoryGap={1}>
            <CartesianGrid vertical={false} stroke={INK} strokeOpacity={GRID_OPACITY} />
            <XAxis
              dataKey="date"
              tickLine={false}
              axisLine={false}
              tick={{ fill: AXIS, fontSize: 12 }}
              tickFormatter={(d: string) => formatDate(d, locale)}
              minTickGap={28}
            />
            <YAxis width={52} tickLine={false} axisLine={false} tick={{ fill: AXIS, fontSize: 12 }} ticks={trendTicks} domain={[0, trendTicks.at(-1) ?? 0]} interval={0} tickFormatter={(v: number) => compactMoney(v, locale)} />
            <Bar dataKey="e" fill={DAY_BAR} radius={[2, 2, 0, 0]} isAnimationActive={false} name={t("reports.daily.legendDay")} />
            <Line dataKey="avg" type="monotone" stroke={INK} strokeWidth={2} dot={false} isAnimationActive={false} name={t("reports.daily.legendAverage")} />
            <Tooltip
              cursor={{ fill: INK, fillOpacity: 0.05 }}
              content={({ active, payload }) => {
                const r = active ? (payload?.[0]?.payload as (typeof rows)[number] | undefined) : undefined;
                if (!r) return null;
                return (
                  <div className="rounded-md border border-border bg-card px-3 py-2 text-sm shadow-md">
                    <p className="font-medium text-ink">
                      {new Intl.DateTimeFormat(locale, { weekday: "long", day: "numeric", month: "long" }).format(new Date(`${r.date}T12:00:00`))}
                    </p>
                    <p className="text-verdigris-deep">
                      {t("reports.daily.legendDay")}: {formatMoney(r.card_cents, locale)}
                    </p>
                    {r.average_7d_cents != null && (
                      <p className="text-ink">
                        {t("reports.daily.legendAverage")}: {formatMoney(r.average_7d_cents, locale)}
                      </p>
                    )}
                  </div>
                );
              }}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}
