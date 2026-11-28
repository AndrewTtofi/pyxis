"use client";

import { useId, useMemo, useSyncExternalStore } from "react";
import {
  Area,
  ComposedChart,
  Line,
  ReferenceArea,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { ForecastEvent, ForecastPoint, Signal } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";

const INK = "#0b2a30";
const SHORTFALL = "#c93a3a";
const BASELINE = "#7d93a8";
// Carob marks the owner's safety buffer (never red: red means below zero).
const CAROB = "#c98a1b";
const CAROB_DEEP = "#7a520c";
const VERDIGRIS = "#1b6a60";
const NO_CITY: Signal[] = [];

type Row = { date: string; balance: number; baseline: number; events: ForecastEvent[]; city: Signal[] };

export function ForecastChart({
  points,
  events,
  lowestDate,
  showBaseline,
  bufferCents = 0,
  city = NO_CITY,
}: {
  points: ForecastPoint[];
  events: ForecastEvent[];
  lowestDate: string;
  showBaseline: boolean;
  /** The owner's cash safety buffer; drawn as a dashed carob line when above zero. */
  bufferCents?: number;
  /** Smart Nicosia events already in the forecast: a faint band over their dates (busier or quieter). */
  city?: Signal[];
}) {
  const { t, lang, locale } = useI18n();
  const gid = useId().replace(/:/g, "");

  const rows: Row[] = useMemo(() => {
    const byDay = new Map<string, ForecastEvent[]>();
    for (const e of events) byDay.set(e.date, [...(byDay.get(e.date) ?? []), e]);
    return points.map((p) => ({
      date: p.date,
      balance: p.balance_cents / 100,
      baseline: p.baseline_cents / 100,
      events: (byDay.get(p.date) ?? []).sort((a, b) => Math.abs(b.amount_cents) - Math.abs(a.amount_cents)),
      city: city.filter((s) => s.start <= p.date && p.date <= s.end),
    }));
  }, [points, events, city]);
  // Bands need dates on the axis: clamp each city event to the chart's first and last day.
  const first = rows[0]?.date;
  const last = rows.at(-1)?.date;
  const bands =
    first && last
      ? city
          .filter((s) => s.end >= first && s.start <= last)
          .map((s) => ({ ...s, x1: s.start < first ? first : s.start, x2: s.end > last ? last : s.end }))
      : [];

  const buffer = bufferCents > 0 ? bufferCents / 100 : null;
  // The in-chart buffer label would collide with the line on phones; the legend names it there.
  const wide = useSyncExternalStore(subscribeWide, isWide, () => false);
  const values = rows.flatMap((r) => (showBaseline ? [r.balance, r.baseline] : [r.balance]));
  if (buffer !== null) values.push(buffer);
  const { domain, ticks } = niceScale(Math.min(...values, 0), Math.max(...values, 0));
  // SVG gradients use the shape's own bounding box (data range incl. the 0 baseline), not the axis domain.
  const balances = rows.map((r) => r.balance);
  const bMax = Math.max(...balances, 0);
  const bMin = Math.min(...balances, 0);
  const zeroFill = bMax === bMin ? 1 : bMax / (bMax - bMin);
  const lMax = Math.max(...balances);
  const lMin = Math.min(...balances);
  const zeroLine = lMax === lMin ? (lMax >= 0 ? 1 : 0) : Math.min(1, Math.max(0, lMax / (lMax - lMin)));
  const lowest = rows.find((r) => r.date === lowestDate);
  const monthTicks = rows.filter((r) => r.date.endsWith("-01")).map((r) => r.date);

  return (
    <div className="h-[230px] w-full sm:h-[300px]" role="img" aria-label={t("forecast.chartLabel")}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={rows} margin={{ top: 28, right: 12, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id={`fill-${gid}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset={0} stopColor={INK} stopOpacity={0.14} />
              <stop offset={zeroFill} stopColor={INK} stopOpacity={0.04} />
              <stop offset={zeroFill} stopColor={SHORTFALL} stopOpacity={0.3} />
              <stop offset={1} stopColor={SHORTFALL} stopOpacity={0.45} />
            </linearGradient>
            <linearGradient id={`stroke-${gid}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset={zeroLine} stopColor={INK} />
              <stop offset={zeroLine} stopColor={SHORTFALL} />
            </linearGradient>
          </defs>
          <XAxis
            dataKey="date"
            ticks={monthTicks}
            tickFormatter={(d: string) => new Intl.DateTimeFormat(locale, { month: "short" }).format(new Date(`${d}T12:00:00`))}
            tickLine={false}
            axisLine={false}
            tick={{ fill: "#4b6166", fontSize: 13 }}
            minTickGap={24}
          />
          <YAxis
            domain={domain}
            ticks={ticks}
            width={64}
            tickLine={false}
            axisLine={false}
            tick={{ fill: "#4b6166", fontSize: 12 }}
            tickFormatter={(v: number) => formatMoney(v * 100, locale)}
          />
          {bands.map((b) => (
            <ReferenceArea
              key={b.id}
              x1={b.x1}
              x2={b.x2}
              fill={b.uplift >= 0 ? VERDIGRIS : CAROB}
              fillOpacity={b.uplift >= 0 ? 0.07 : 0.12}
              strokeOpacity={0}
              ifOverflow="hidden"
            />
          ))}
          <ReferenceLine y={0} stroke={INK} strokeOpacity={0.35} />
          {buffer !== null && (
            <ReferenceLine
              y={buffer}
              stroke={CAROB}
              strokeWidth={1.5}
              strokeDasharray="6 4"
              ifOverflow="extendDomain"
              label={!wide ? undefined : {
                value: t("alerts.buffer.chartLabel", { amount: formatMoney(bufferCents, locale) }),
                position: "insideTopRight",
                fill: CAROB_DEEP,
                fontSize: 12,
                fontWeight: 600,
              }}
            />
          )}
          {showBaseline && (
            <Line
              dataKey="baseline"
              type="monotone"
              stroke={BASELINE}
              strokeWidth={2}
              strokeDasharray="5 4"
              dot={false}
              isAnimationActive={false}
              name={t("forecast.withoutPlan")}
            />
          )}
          <Area
            dataKey="balance"
            type="monotone"
            stroke={`url(#stroke-${gid})`}
            strokeWidth={2.5}
            fill={`url(#fill-${gid})`}
            baseValue={0}
            isAnimationActive={false}
            name={t("forecast.balance")}
            activeDot={{ r: 5, stroke: "#fff", strokeWidth: 2, fill: INK }}
          />
          {lowest && lowest.balance < 0 && (
            <ReferenceDot
              x={lowest.date}
              y={lowest.balance}
              r={6}
              fill={SHORTFALL}
              stroke="#fff"
              strokeWidth={2}
              label={{
                value: t("forecast.lowestLabel", { amount: formatMoney(lowest.balance * 100, locale), date: formatDate(lowest.date, locale) }),
                position: "left",
                fill: INK,
                fontSize: 13,
                fontWeight: 600,
                offset: 12,
              }}
            />
          )}
          <Tooltip
            cursor={{ stroke: INK, strokeOpacity: 0.3, strokeWidth: 1 }}
            content={({ active, payload }) => {
              const row = active ? (payload?.[0]?.payload as Row | undefined) : undefined;
              if (!row) return null;
              return (
                <div className="max-w-72 rounded-md border border-border bg-card px-3 py-2 text-sm shadow-md">
                  <p className="font-medium text-ink">{formatDate(row.date, locale, "long")}</p>
                  <p className={row.balance < 0 ? "font-semibold text-shortfall" : "font-semibold text-ink"}>
                    {formatMoney(row.balance * 100, locale)}
                  </p>
                  {buffer !== null && row.balance >= 0 && row.balance < buffer && (
                    <p className="text-xs font-medium text-carob-deep">{t("alerts.buffer.tooltip")}</p>
                  )}
                  {showBaseline && row.baseline !== row.balance && (
                    <p className="text-xs text-muted-foreground">
                      {t("forecast.withoutPlan")}: {formatMoney(row.baseline * 100, locale)}
                    </p>
                  )}
                  {row.city.map((s) => (
                    <p key={s.id} className={s.uplift >= 0 ? "text-xs font-medium text-verdigris-deep" : "text-xs font-medium text-carob-deep"}>
                      {t("cityLife.chart.tooltip", {
                        name: lang === "el" ? s.name_el : s.name,
                        pct: `${s.uplift > 0 ? "+" : "−"}${Math.round(Math.abs(s.uplift) * 100)}%`,
                      })}
                    </p>
                  ))}
                  {row.events.slice(0, 4).map((e, i) => (
                    <p key={i} className="mt-1 flex justify-between gap-3 text-xs text-ink">
                      <span className="truncate">{e.label}</span>
                      <span className="shrink-0 font-medium">{formatMoney(e.amount_cents, locale, { sign: true })}</span>
                    </p>
                  ))}
                </div>
              );
            }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

const WIDE = "(min-width: 640px)";
function subscribeWide(onChange: () => void) {
  const mq = window.matchMedia(WIDE);
  mq.addEventListener("change", onChange);
  return () => mq.removeEventListener("change", onChange);
}
function isWide() {
  return window.matchMedia(WIDE).matches;
}

/** Round axis bounds to a "nice" step (1/2/2.5/5 x 10^n) with about five ticks, always including 0. */
function niceScale(min: number, max: number): { domain: [number, number]; ticks: number[] } {
  const span = Math.max(max - min, 1);
  const raw = span / 5;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? 10 * mag;
  const lo = Math.floor(min / step) * step;
  const hi = Math.ceil(max / step) * step;
  const ticks: number[] = [];
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(Math.round(v));
  return { domain: [lo, hi], ticks };
}
