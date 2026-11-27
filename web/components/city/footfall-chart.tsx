"use client";

import { Bar, BarChart, CartesianGrid, Cell, LabelList, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { AXIS, ChartCard, GRID_OPACITY, INK, Legend, LineSwatch, Swatch, TableFrame, td, th, VERDIGRIS } from "@/components/reports/shared";
import type { CityEvent, CityOverview, CityWeek } from "@/lib/city-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const QUIET = "#c98a1b"; // carob: a quieter week is a warning, not a shortfall (red is reserved for that)
const NORMAL = "#8aa3a6";

type Row = { start: string; range: [number, number]; index: number; markers: string; week: CityWeek };

/** Event numbers (1-based, in list order) whose first day falls in this week. */
function markersFor(week: CityWeek, events: CityEvent[]): string {
  return events
    .map((e, i) => (e.in_forecast && e.start >= week.start && e.start <= week.end ? String(i + 1) : ""))
    .filter(Boolean)
    .join(" ");
}

export function FootfallChart({ data }: { data: CityOverview }) {
  const { t, locale } = useI18n();
  const money = (c: number, sign = false) => formatMoney(c, locale, { sign });
  const rows: Row[] = data.weeks.map((w) => ({
    start: w.start,
    index: w.footfall_index,
    range: [Math.min(100, w.footfall_index), Math.max(100, w.footfall_index)],
    markers: markersFor(w, data.events),
    week: w,
  }));
  const busiest = data.weeks.reduce((a, b) => (b.footfall_index > a.footfall_index ? b : a));
  const quietest = data.weeks.reduce((a, b) => (b.footfall_index < a.footfall_index ? b : a));
  const lo = Math.min(90, Math.floor(quietest.footfall_index / 10) * 10);
  const hi = Math.max(110, Math.ceil(busiest.footfall_index / 10) * 10);
  const ticks = Array.from({ length: (hi - lo) / 10 + 1 }, (_, i) => lo + i * 10);
  const pct = (index: number) => `${index >= 100 ? "+" : "−"}${Math.abs(index - 100)}%`;

  const tooltip = ({ active, payload }: { active?: boolean; payload?: readonly { payload?: Row }[] }) => {
    const r = active ? payload?.[0]?.payload : undefined;
    if (!r) return null;
    return (
      <div className="max-w-64 rounded-md border border-border bg-card px-3 py-2 text-sm shadow-md">
        <p className="font-medium text-ink">
          {formatDate(r.week.start, locale)} – {formatDate(r.week.end, locale)}
        </p>
        <p className="mt-1 text-ink">{t("city.chart.tipFootfall", { index: r.index })}</p>
        <p className="text-ink">{t("city.chart.tipSales", { amount: money(r.week.expected_sales_cents) })}</p>
        {r.week.effect_cents !== 0 && (
          <p className={r.week.effect_cents > 0 ? "text-verdigris-deep" : "text-carob-deep"}>
            {t("city.chart.tipEffect", { amount: money(r.week.effect_cents, true) })}
          </p>
        )}
      </div>
    );
  };

  const table = (
    <TableFrame label={t("city.chart.tableLabel")}>
      <table className="w-full min-w-[30rem] text-xs sm:text-sm">
        <caption className="sr-only">{t("city.chart.tableLabel")}</caption>
        <thead className="bg-muted/60 text-left text-muted-foreground">
          <tr>
            <th scope="col" className={th}>{t("city.chart.week")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("city.chart.footfall")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("city.chart.expected")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("city.chart.normal")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("city.chart.effect")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {data.weeks.map((w) => (
            <tr key={w.start}>
              <th scope="row" className={cn(td, "text-left font-medium text-ink")}>{formatDate(w.start, locale)}</th>
              <td className={cn(td, "text-right")}>{w.footfall_index}</td>
              <td className={cn(td, "text-right text-ink")}>{money(w.expected_sales_cents)}</td>
              <td className={cn(td, "text-right text-muted-foreground")}>{money(w.normal_sales_cents)}</td>
              <td className={cn(td, "text-right font-semibold", w.effect_cents > 0 ? "text-verdigris-deep" : w.effect_cents < 0 ? "text-carob-deep" : "text-ink")}>
                {money(w.effect_cents, true)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableFrame>
  );

  return (
    <ChartCard
      id="footfall"
      title={t("city.chart.title")}
      takeaway={t("city.chart.takeaway", {
        week: formatDate(busiest.start, locale),
        index: busiest.footfall_index,
        pct: pct(busiest.footfall_index),
        quiet: formatDate(quietest.start, locale),
        quietIndex: quietest.footfall_index,
      })}
      legend={
        <Legend
          items={[
            { label: t("city.chart.legendUp"), swatch: <Swatch color={VERDIGRIS} /> },
            { label: t("city.chart.legendDown"), swatch: <Swatch color={QUIET} /> },
            { label: t("city.chart.legendNormal"), swatch: <LineSwatch color={INK} dashed /> },
            {
              label: t("city.chart.legendEvent"),
              swatch: <span className="grid size-4 place-items-center rounded-full bg-ink text-[10px] font-semibold text-white">1</span>,
            },
          ]}
        />
      }
      table={table}
    >
      <div className="h-[240px] w-full sm:h-[280px]" role="img" aria-label={t("city.chart.label")}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart accessibilityLayer={false} data={rows} margin={{ top: 26, right: 8, bottom: 0, left: 0 }} barCategoryGap="22%">
            <CartesianGrid vertical={false} stroke={INK} strokeOpacity={GRID_OPACITY} />
            <XAxis
              dataKey="start"
              tickLine={false}
              axisLine={false}
              tick={{ fill: AXIS, fontSize: 12 }}
              tickFormatter={(v: string) => formatDate(v, locale)}
              interval="preserveStartEnd"
              minTickGap={12}
            />
            <YAxis width={36} tickLine={false} axisLine={false} tick={{ fill: AXIS, fontSize: 12 }} ticks={ticks} domain={[lo, hi]} interval={0} />
            <ReferenceLine y={100} stroke={INK} strokeOpacity={0.55} strokeDasharray="4 3" />
            <Bar dataKey="range" isAnimationActive={false} radius={3} name={t("city.chart.footfall")}>
              {rows.map((r) => (
                <Cell key={r.start} fill={r.index > 100 ? VERDIGRIS : r.index < 100 ? QUIET : NORMAL} />
              ))}
              <LabelList
                dataKey="markers"
                content={(p) => {
                  const { x, y, width, value } = p as { x: number; y: number; width: number; value: string };
                  if (!value) return null;
                  const nums = value.split(" ");
                  return (
                    <g>
                      {nums.map((n, i) => {
                        const cx = x + width / 2 + (i - (nums.length - 1) / 2) * 16;
                        return (
                          <g key={n}>
                            <circle cx={cx} cy={y - 12} r={7.5} fill={INK} />
                            <text x={cx} y={y - 8.5} textAnchor="middle" fontSize={10} fontWeight={600} fill="#fff">
                              {n}
                            </text>
                          </g>
                        );
                      })}
                    </g>
                  );
                }}
              />
            </Bar>
            <Tooltip cursor={{ fill: INK, fillOpacity: 0.05 }} content={tooltip} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}
