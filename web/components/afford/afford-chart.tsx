"use client";

import { useId, useMemo, useState } from "react";
import { Line, LineChart, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { AffordResult } from "@/lib/afford-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const INK = "#0b2a30";
const CURRENT = "#7d93a8";
const SHORTFALL = "#c93a3a";
const CAROB = "#c98a1b";
const AXIS = "#4b6166";

type Row = { date: string; current: number; with: number; paid: number };

/** Before/after balance chart: the plan as it stands vs with the purchase, plus a table. */
export function AffordChart({ result }: { result: AffordResult }) {
  const { t, locale } = useI18n();
  const [table, setTable] = useState(false);
  const tableId = useId();

  const due = useMemo(() => {
    const m = new Map<string, number>();
    for (const p of result.payments) if (p.in_horizon) m.set(p.date, (m.get(p.date) ?? 0) + p.amount_cents);
    return m;
  }, [result.payments]);

  const rows: Row[] = useMemo(
    () =>
      result.points.map((p) => ({
        date: p.date,
        current: p.current_cents / 100,
        with: p.with_cents / 100,
        paid: (due.get(p.date) ?? 0) / 100,
      })),
    [result.points, due],
  );

  const all = rows.flatMap((r) => [r.current, r.with]);
  const lo = Math.min(...all, 0);
  const hi = Math.max(...all, result.floor_cents / 100);
  const { domain, ticks } = niceScale(lo, hi);
  const monthTicks = rows.filter((r) => r.date.endsWith("-01")).map((r) => r.date);
  const worst = rows.find((r) => r.date === result.worst.date);
  const money = (v: number) => formatMoney(v * 100, locale);

  return (
    <div className="rounded-lg border border-border bg-card px-2 pt-3 pb-3 sm:px-4">
      <ul className="flex flex-wrap items-center gap-x-5 gap-y-1 px-2 text-sm text-muted-foreground">
        <li className="flex items-center gap-2">
          <span aria-hidden className="w-5 border-t-2 border-dashed border-[#7d93a8]" />
          {t("afford.chart.current")}
        </li>
        <li className="flex items-center gap-2">
          <span aria-hidden className="h-0.5 w-5 bg-ink" />
          {t("afford.chart.with")}
        </li>
        <li className="flex items-center gap-2">
          <span aria-hidden className="size-2.5 rounded-full border-2 border-ink bg-card" />
          {t("afford.chart.payment")}
        </li>
        <li className="flex items-center gap-2">
          <span aria-hidden className="w-5 border-t border-dashed border-carob" />
          {t("afford.chart.floor")} ({formatMoney(result.floor_cents, locale)})
        </li>
      </ul>
      <div className="mt-2 h-[260px] w-full sm:h-[300px]" role="img" aria-label={t("afford.chart.label")}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 12, right: 12, bottom: 0, left: 0 }}>
            <XAxis
              dataKey="date"
              ticks={monthTicks}
              tickFormatter={(d: string) => new Intl.DateTimeFormat(locale, { month: "short" }).format(new Date(`${d}T12:00:00`))}
              tickLine={false}
              axisLine={false}
              tick={{ fill: AXIS, fontSize: 12 }}
            />
            <YAxis
              domain={domain}
              ticks={ticks}
              width={64}
              tickLine={false}
              axisLine={false}
              tick={{ fill: AXIS, fontSize: 12 }}
              tickFormatter={(v: number) => money(v)}
            />
            <ReferenceLine y={0} stroke={INK} strokeOpacity={0.35} />
            <ReferenceLine y={result.floor_cents / 100} stroke={CAROB} strokeDasharray="4 4" strokeOpacity={0.8} />
            <Line
              dataKey="current"
              type="monotone"
              stroke={CURRENT}
              strokeWidth={1.75}
              strokeDasharray="5 4"
              dot={false}
              isAnimationActive={false}
              name={t("afford.chart.current")}
            />
            <Line
              dataKey="with"
              type="monotone"
              stroke={INK}
              strokeWidth={2}
              isAnimationActive={false}
              name={t("afford.chart.with")}
              dot={(props: { cx?: number; cy?: number; payload?: Row; index?: number }) =>
                props.payload && props.payload.paid > 0 && props.cx !== undefined && props.cy !== undefined ? (
                  <circle key={`dot-${props.index}`} cx={props.cx} cy={props.cy} r={4} fill="#fff" stroke={INK} strokeWidth={2} />
                ) : (
                  <g key={`dot-${props.index}`} />
                )
              }
              activeDot={{ r: 4, stroke: "#fff", strokeWidth: 2, fill: INK }}
            />
            {worst && worst.with < 0 && (
              <ReferenceDot x={worst.date} y={worst.with} r={5} fill={SHORTFALL} stroke="#fff" strokeWidth={2} />
            )}
            <Tooltip
              cursor={{ stroke: INK, strokeOpacity: 0.3, strokeWidth: 1 }}
              content={({ active, payload }) => {
                const row = active ? (payload?.[0]?.payload as Row | undefined) : undefined;
                if (!row) return null;
                return (
                  <div className="rounded-md border border-border bg-card px-3 py-2 text-sm shadow-md">
                    <p className="font-medium text-ink">{formatDate(row.date, locale, "long")}</p>
                    <p className="text-muted-foreground">
                      {t("afford.chart.current")}: <span className="font-medium text-ink">{money(row.current)}</span>
                    </p>
                    <p className="text-muted-foreground">
                      {t("afford.chart.with")}:{" "}
                      <span className={cn("font-semibold", row.with < 0 ? "text-shortfall" : "text-ink")}>{money(row.with)}</span>
                    </p>
                    {row.paid > 0 && (
                      <p className="text-muted-foreground">
                        {t("afford.chart.payment")}: <span className="font-medium text-ink">{money(-row.paid)}</span>
                      </p>
                    )}
                  </div>
                );
              }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="flex justify-end px-2 pt-1">
        <button
          type="button"
          onClick={() => setTable((v) => !v)}
          aria-expanded={table}
          aria-controls={tableId}
          className="inline-flex min-h-11 items-center text-sm font-medium text-verdigris-deep underline-offset-2 hover:underline"
        >
          {table ? t("afford.chart.hideTable") : t("afford.chart.showTable")}
        </button>
      </div>
      {table && <BalanceTable id={tableId} result={result} due={due} />}
    </div>
  );
}

function BalanceTable({ id, result, due }: { id: string; result: AffordResult; due: Map<string, number> }) {
  const { t, locale } = useI18n();
  const pts = result.points;
  const keep = pts.filter((p, i) => due.has(p.date) || p.date === result.worst.date || i === pts.length - 1 || new Date(`${p.date}T12:00:00`).getDay() === 0);
  return (
    <div id={id} tabIndex={0} aria-label={t("afford.table.region")} className="mt-2 max-h-80 overflow-auto rounded-md border border-border focus-visible:outline-2 focus-visible:outline-verdigris">
      <table className="w-full text-sm">
        <caption className="sr-only">{t("afford.table.caption")}</caption>
        <thead className="sticky top-0 bg-muted text-left text-ink">
          <tr>
            <th scope="col" className="px-3 py-2 font-medium">
              {t("afford.table.date")}
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              {t("afford.chart.current")}
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              {t("afford.chart.with")}
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {keep.map((p) => (
            <tr key={p.date}>
              <th scope="row" className="px-3 py-1.5 text-left font-normal whitespace-nowrap text-ink">
                {formatDate(p.date, locale)}
                {due.has(p.date) && (
                  <span className="ml-2 text-xs text-muted-foreground">
                    {t("afford.chart.payment")} {formatMoney(-(due.get(p.date) ?? 0), locale)}
                  </span>
                )}
              </th>
              <td className="px-3 py-1.5 text-right tabular-nums text-ink">{formatMoney(p.current_cents, locale)}</td>
              <td className={cn("px-3 py-1.5 text-right font-medium tabular-nums", p.with_cents < 0 ? "text-shortfall" : "text-ink")}>
                {formatMoney(p.with_cents, locale)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function niceScale(min: number, max: number): { domain: [number, number]; ticks: number[] } {
  const raw = Math.max(max - min, 1) / 4;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? 10 * mag;
  const lo = Math.floor(min / step) * step;
  const hi = Math.ceil(max / step) * step;
  const ticks: number[] = [];
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(Math.round(v));
  return { domain: [lo, hi], ticks };
}
