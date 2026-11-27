"use client";

import { useMemo, useState, useSyncExternalStore } from "react";
import { ComposedChart, Line, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { WinWinStrip } from "@/components/growth/win-win-strip";
import { formatDate, formatMoney } from "@/lib/format";
import type { GrowthTrajectory } from "@/lib/growth-api";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

// Existing tokens: muted slate (as the 90-day "without the plan" line), ink, verdigris.
// Validated with the dataviz validator (CVD and normal-vision separation and contrast pass;
// the brand's muted tones sit outside its chroma band, so every line also has a direct label).
const AS_IS = "#7d93a8";
const PLAN = "#0b2a30";
const GROWTH = "#2b8a7e";
const SHORTFALL = "#c93a3a";
const AXIS = "#4b6166";
const INK = "#0b2a30";

type Row = { t: number; date: string; asIs: number; plan: number; growth: number };
type Key = "asIs" | "plan" | "growth";

const ts = (d: string) => new Date(`${d}T12:00:00`).getTime();

/** The 12-month view of the hero chart: three month-end balance lines and the win-win under it. */
export function GrowthPath({ data }: { data: GrowthTrajectory }) {
  const { t, locale } = useI18n();
  const [table, setTable] = useState(false);
  const wide = useSyncExternalStore(subscribeWide, isWide, () => false);
  const money = (c: number) => formatMoney(c, locale);
  const applied = !!data.application;
  // Before the agents' plan, "with the plan" is the same line as "as it is": don't draw it twice.
  const showPlan = data.plan_applied || data.bridge_applied;

  const rows: Row[] = useMemo(
    () =>
      data.points.map((p) => ({
        t: ts(p.date),
        date: p.date,
        asIs: p.as_is_cents / 100,
        plan: p.plan_cents / 100,
        growth: p.growth_cents / 100,
      })),
    [data.points],
  );
  const keys: Key[] = showPlan ? ["asIs", "plan", "growth"] : ["asIs", "growth"];
  const names: Record<Key, string> = {
    asIs: t("growth.path.asIs"),
    plan: t("growth.path.plan"),
    growth: applied ? t("growth.path.growth") : `${t("growth.path.growth")} (${t("growth.path.ifApply")})`,
  };
  const colors: Record<Key, string> = { asIs: AS_IS, plan: PLAN, growth: GROWTH };

  const values = rows.flatMap((r) => keys.map((k) => r[k]));
  const { domain, ticks } = niceScale(Math.min(...values, 0), Math.max(...values, 0));
  const last = rows[rows.length - 1];
  const monthTicks = rows.filter((r, i) => i > 0 && r.date.endsWith(lastDay(r.date))).map((r) => r.t);
  const xTicks = wide ? monthTicks : monthTicks.filter((_, i) => i % 2 === 1);

  // Direct end labels, nudged apart so they never overlap (in value units of the y-axis).
  const height = wide ? 400 : 340;
  const plotH = height - 28 - 30;
  const minGap = (18 / plotH) * (domain[1] - domain[0]);
  const ends = keys.map((k) => ({ k, v: last[k] })).sort((a, b) => b.v - a.v);
  for (let i = 1; i < ends.length; i++) if (ends[i - 1].v - ends[i].v < minGap) ends[i].v = ends[i - 1].v - minGap;
  const labelY = Object.fromEntries(ends.map((e) => [e.k, e.v])) as Record<Key, number>;
  const dip = rows.reduce((lo, r) => (r.asIs < lo.asIs ? r : lo), rows[0]);

  return (
    <div>
      <div className={cn("w-full", "h-[340px] sm:h-[400px]")} role="img" aria-label={t("growth.path.chartLabel")} data-testid="growth-path-chart">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart accessibilityLayer={false} data={rows} margin={{ top: 28, right: wide ? 84 : 70, bottom: 0, left: 0 }}>
            <XAxis
              dataKey="t"
              type="number"
              scale="time"
              domain={[rows[0].t, last.t]}
              ticks={xTicks}
              tickFormatter={(v: number) => new Intl.DateTimeFormat(locale, { month: "short" }).format(new Date(v))}
              tickLine={false}
              axisLine={false}
              tick={{ fill: AXIS, fontSize: 13 }}
            />
            <YAxis
              domain={domain}
              ticks={ticks}
              width={64}
              tickLine={false}
              axisLine={false}
              tick={{ fill: AXIS, fontSize: 12 }}
              tickFormatter={(v: number) => formatMoney(v * 100, locale)}
            />
            <ReferenceLine y={0} stroke={INK} strokeOpacity={0.35} />
            {keys.map((k) => (
              <Line
                key={k}
                dataKey={k}
                type="monotone"
                stroke={colors[k]}
                strokeWidth={k === "growth" ? 3 : 2}
                strokeDasharray={k === "growth" && !applied ? "7 5" : undefined}
                dot={false}
                activeDot={{ r: 5, stroke: "#fff", strokeWidth: 2, fill: colors[k] }}
                isAnimationActive={false}
                name={names[k]}
              />
            ))}
            {dip.asIs < 0 && (
              <ReferenceDot
                x={dip.t}
                y={dip.asIs}
                r={5}
                fill={SHORTFALL}
                stroke="#fff"
                strokeWidth={2}
                label={{ value: money(dip.asIs * 100), position: "right", fill: INK, fontSize: 12, fontWeight: 600, offset: 10 }}
              />
            )}
            {keys.map((k) => (
              <ReferenceDot
                key={`end-${k}`}
                x={last.t}
                y={labelY[k]}
                r={0}
                ifOverflow="visible"
                label={{
                  value: money(last[k] * 100),
                  position: "right",
                  offset: 8,
                  fill: INK,
                  fontSize: k === "growth" ? 14 : 12,
                  fontWeight: k === "growth" ? 700 : 600,
                }}
              />
            ))}
            <Tooltip
              cursor={{ stroke: INK, strokeOpacity: 0.3, strokeWidth: 1 }}
              content={({ active, payload }) => {
                const row = active ? (payload?.[0]?.payload as Row | undefined) : undefined;
                if (!row) return null;
                return (
                  <div className="max-w-72 rounded-md border border-border bg-card px-3 py-2 text-sm shadow-md">
                    <p className="font-medium text-ink">{formatDate(row.date, locale, "long")}</p>
                    {[...keys].reverse().map((k) => (
                      <p key={k} className="flex items-center justify-between gap-3 text-ink">
                        <span className="flex items-center gap-2">
                          <span aria-hidden className="h-0.5 w-3" style={{ background: colors[k] }} />
                          {names[k]}
                        </span>
                        <span className={cn("font-semibold tabular-nums", row[k] < 0 && "text-shortfall")}>{money(row[k] * 100)}</span>
                      </p>
                    ))}
                  </div>
                );
              }}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 px-2 pt-1 text-sm text-muted-foreground">
        <ul className="flex flex-wrap items-center gap-x-5 gap-y-1" data-testid="growth-path-legend">
          {[...keys].reverse().map((k) => (
            <li key={k} className={cn("flex items-center gap-2", k === "growth" && "font-semibold text-ink")}>
              <span
                aria-hidden
                className={cn("w-5", k === "growth" ? "border-t-[3px]" : "border-t-2", k === "growth" && !applied && "border-dashed")}
                style={{ borderColor: colors[k] }}
              />
              {names[k]}
            </li>
          ))}
        </ul>
        <button
          type="button"
          onClick={() => setTable((v) => !v)}
          className="inline-flex min-h-8 items-center font-medium text-verdigris-deep underline-offset-2 hover:underline"
          aria-expanded={table}
        >
          {table ? t("growth.path.hideTable") : t("growth.path.showTable")}
        </button>
      </div>
      {table && (
        <div
          tabIndex={0}
          aria-label={t("growth.path.chartLabel")}
          className="mt-3 max-h-80 overflow-auto border-t border-border px-1 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none sm:px-2"
        >
          <table className="w-full table-fixed text-left text-xs sm:text-sm">
            <thead className="sticky top-0 bg-card text-muted-foreground">
              <tr>
                <th className="py-2 pr-2 font-medium">{t("growth.path.colDate")}</th>
                {keys.map((k) => (
                  <th key={k} className="py-2 pr-2 text-right font-medium last:pr-0">
                    {names[k]}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.date} className="border-t border-border">
                  <td className="py-1.5 pr-2 whitespace-nowrap">{formatDate(r.date, locale)}</td>
                  {keys.map((k) => (
                    <td key={k} className={cn("py-1.5 pr-2 text-right whitespace-nowrap tabular-nums last:pr-0", r[k] < 0 && "text-shortfall")}>
                      {money(r[k] * 100)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="px-2 pt-2 text-xs text-muted-foreground">
        {t("growth.path.note", { date: formatDate(data.horizon_end, locale, "long") })}
      </p>
      <WinWinStrip data={data} />
    </div>
  );
}

function lastDay(d: string): string {
  const [y, m] = d.split("-").map(Number);
  return String(new Date(y, m, 0).getDate()).padStart(2, "0");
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
