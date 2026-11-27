"use client";

import { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { ReportMonth } from "@/lib/reports-api";
import { cn } from "@/lib/utils";

import {
  AXIS,
  ChartCard,
  compactMoney,
  GRID_OPACITY,
  INK,
  Legend,
  monthName,
  niceTicks,
  OUT,
  Swatch,
  TableFrame,
  td,
  th,
  VERDIGRIS,
  VERDIGRIS_DEEP,
} from "./shared";

const LOSS = "#a06d12"; // carob: a warning, not a cash shortfall (red is reserved for that)

type Row = {
  month: string;
  partial: boolean;
  inE: number;
  inExpE: number;
  outE: number;
  outExpE: number;
  netE: number; // full months: the result; current month: the expected result at month end
  m: ReportMonth;
};

function HatchDefs() {
  return (
    <defs>
      {[
        ["hatch-in", VERDIGRIS],
        ["hatch-out", OUT],
        ["hatch-net-pos", VERDIGRIS_DEEP],
        ["hatch-net-neg", LOSS],
      ].map(([id, c]) => (
        <pattern key={id} id={id} width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="5" height="5" fill="#fff" />
          <line x1="0" y1="0" x2="0" y2="5" stroke={c} strokeWidth="3" />
        </pattern>
      ))}
    </defs>
  );
}

export function MonthlyChart({ months }: { months: ReportMonth[] }) {
  const { t, locale } = useI18n();
  const money = (c: number, sign = false) => formatMoney(c, locale, { sign });
  const rows: Row[] = useMemo(
    () =>
      months.map((m) => ({
        month: m.month,
        partial: m.partial,
        inE: m.in_cents / 100,
        inExpE: m.expected_in_cents / 100,
        outE: -m.out_cents / 100,
        outExpE: -m.expected_out_cents / 100,
        netE: (m.net_cents + m.expected_in_cents + m.expected_out_cents) / 100,
        m,
      })),
    [months],
  );

  const full = months.filter((m) => !m.partial);
  const current = months.find((m) => m.partial);
  const positive = full.filter((m) => m.net_cents > 0).length;
  const worst = full.length ? full.reduce((a, b) => (b.net_cents < a.net_cents ? b : a)) : undefined;
  const best = full.length ? full.reduce((a, b) => (b.net_cents > a.net_cents ? b : a)) : undefined;

  const takeaway = [
    t("reports.monthly.takeaway", { positive, full: full.length }),
    worst && best && worst.net_cents < 0
      ? t("reports.monthly.takeawayRange", {
          best: monthName(best.month, locale),
          bestNet: money(best.net_cents, true),
          worst: monthName(worst.month, locale),
          worstNet: money(worst.net_cents, true),
        })
      : null,
  ]
    .filter(Boolean)
    .join(" ");

  const tick = (props: { x?: number | string; y?: number | string; payload?: { value: string } }) => {
    const row = rows.find((r) => r.month === props.payload?.value);
    return (
      <g transform={`translate(${props.x},${props.y})`}>
        <text textAnchor="middle" fill={AXIS} fontSize={12} dy={12}>
          {monthName(props.payload?.value ?? "2026-01", locale, "short")}
        </text>
        {row?.partial && (
          <text textAnchor="middle" fill={AXIS} fontSize={11} dy={26}>
            {t("reports.monthly.soFarTick")}
          </text>
        )}
      </g>
    );
  };

  const tooltip = ({ active, payload }: { active?: boolean; payload?: readonly { payload?: Row }[] }) => {
    const r = active ? payload?.[0]?.payload : undefined;
    if (!r) return null;
    const m = r.m;
    return (
      <div className="max-w-64 rounded-md border border-border bg-card px-3 py-2 text-sm shadow-md">
        <p className="font-medium text-ink">
          {monthName(m.month, locale)}
          {m.partial && ` ${t("reports.monthly.toDate", { date: formatDate(m.end, locale) })}`}
        </p>
        <p className="mt-1 text-verdigris-deep">
          {t("reports.monthly.in")}: {money(m.in_cents)}
        </p>
        <p className="text-ink">
          {t("reports.monthly.out")}: {money(-m.out_cents)}
        </p>
        <p className="font-semibold text-ink">
          {t("reports.monthly.result")}: {money(m.net_cents, true)}
        </p>
        {m.partial && (
          <p className="mt-1 border-t border-border pt-1 text-xs text-muted-foreground">
            {t("reports.monthly.expectedTip", {
              in: money(m.expected_in_cents),
              out: money(-m.expected_out_cents),
              net: money(r.netE * 100, true),
            })}
          </p>
        )}
      </div>
    );
  };

  const flowTicks = niceTicks(0, Math.max(...rows.map((r) => Math.max(r.inE + r.inExpE, r.outE + r.outExpE)), 1));
  const netTicks = niceTicks(Math.min(...rows.map((r) => r.netE)), Math.max(...rows.map((r) => r.netE)), 3);
  const yAxis = (ticks: number[]) => (
    <YAxis
      width={58}
      tickLine={false}
      axisLine={false}
      tick={{ fill: AXIS, fontSize: 12 }}
      ticks={ticks}
      domain={[ticks[0], ticks[ticks.length - 1]]}
      interval={0}
      tickFormatter={(v: number) => compactMoney(v, locale)}
    />
  );
  const xAxis = <XAxis dataKey="month" tickLine={false} axisLine={false} tick={tick} interval={0} height={34} />;

  const table = (
    <TableFrame label={t("reports.monthly.tableLabel")}>
      <table className="w-full table-fixed text-xs sm:text-sm">
        <caption className="sr-only">{t("reports.monthly.tableLabel")}</caption>
        <colgroup>
          <col className="w-[20%] sm:w-[34%]" />
          <col />
          <col />
          <col className="w-[29%] sm:w-[22%]" />
        </colgroup>
        <thead className="bg-muted/60 text-left text-muted-foreground">
          <tr>
            <th scope="col" className={th}>{t("reports.monthly.month")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.monthly.in")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.monthly.out")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.monthly.result")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {months.map((m) => (
            <MonthRows key={m.month} m={m} />
          ))}
        </tbody>
      </table>
    </TableFrame>
  );

  return (
    <ChartCard
      id="monthly"
      title={t("reports.monthly.title")}
      takeaway={takeaway}
      note={
        current &&
        t("reports.monthly.partialNote", {
          month: monthName(current.month, locale),
          date: formatDate(current.end, locale),
          soFar: money(current.net_cents, true),
          out: money(-current.expected_out_cents),
          net: money(current.net_cents + current.expected_in_cents + current.expected_out_cents, true),
        })
      }
      controls={
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => downloadCsv(months)}
            className="inline-flex min-h-8 items-center rounded-md border border-border px-3 text-sm font-medium text-ink hover:bg-muted"
          >
            {t("reports.monthly.csv")}
          </button>
        </div>
      }
      legend={
        <Legend
          items={[
            { label: t("reports.monthly.in"), swatch: <Swatch color={VERDIGRIS} /> },
            { label: t("reports.monthly.out"), swatch: <Swatch color={OUT} /> },
            ...(current ? [{ label: t("reports.monthly.legendExpected"), swatch: <Swatch color={OUT_LEGEND} hatched /> }] : []),
          ]}
        />
      }
      table={table}
    >
      <div className="h-[240px] w-full sm:h-[280px]" role="img" aria-label={t("reports.monthly.chartLabel")}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 8, right: 14, bottom: 0, left: 0 }} barCategoryGap="24%" barGap={2}>
            <HatchDefs />
            <CartesianGrid vertical={false} stroke={INK} strokeOpacity={GRID_OPACITY} />
            {xAxis}
            {yAxis(flowTicks)}
            <Bar dataKey="inE" stackId="in" fill={VERDIGRIS} isAnimationActive={false} name={t("reports.monthly.in")} />
            <Bar dataKey="inExpE" stackId="in" fill="url(#hatch-in)" stroke={VERDIGRIS} strokeWidth={1} radius={[3, 3, 0, 0]} isAnimationActive={false} />
            <Bar dataKey="outE" stackId="out" fill={OUT} isAnimationActive={false} name={t("reports.monthly.out")} />
            <Bar dataKey="outExpE" stackId="out" fill="url(#hatch-out)" stroke={OUT} strokeWidth={1} radius={[3, 3, 0, 0]} isAnimationActive={false} />
            <Tooltip cursor={{ fill: INK, fillOpacity: 0.05 }} content={tooltip} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <h3 className="mt-5 text-sm font-semibold text-ink">{t("reports.monthly.resultTitle")}</h3>
      <p className="text-sm text-muted-foreground">{t("reports.monthly.resultSubtitle")}</p>
      <div className="mt-2 h-[160px] w-full sm:h-[180px]" role="img" aria-label={t("reports.monthly.resultChartLabel")}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 22, right: 14, bottom: 18, left: 0 }} barCategoryGap="38%">
            <HatchDefs />
            <CartesianGrid vertical={false} stroke={INK} strokeOpacity={GRID_OPACITY} />
            {xAxis}
            {yAxis(netTicks)}
            <ReferenceLine y={0} stroke={INK} strokeOpacity={0.4} />
            <Bar dataKey="netE" isAnimationActive={false} name={t("reports.monthly.result")} radius={3}>
              {rows.map((r) => (
                <Cell
                  key={r.month}
                  fill={r.partial ? (r.netE >= 0 ? "url(#hatch-net-pos)" : "url(#hatch-net-neg)") : r.netE >= 0 ? VERDIGRIS_DEEP : LOSS}
                  stroke={r.netE >= 0 ? VERDIGRIS_DEEP : LOSS}
                  strokeWidth={r.partial ? 1 : 0}
                />
              ))}
              <LabelList
                dataKey="netE"
                position="top"
                content={(p) => {
                  const { x, y, width, height, value, index } = p as {
                    x: number;
                    y: number;
                    width: number;
                    height: number;
                    value: number;
                    index: number;
                  };
                  if (width < 34) return null; // too narrow for labels (phones): the axis, tooltip and table carry it
                  const neg = value < 0;
                  const partial = rows[index]?.partial;
                  return (
                    <text
                      x={x + width / 2}
                      y={neg ? Math.max(y, y + height) + 14 : Math.min(y, y + height) - 6}
                      textAnchor="middle"
                      fontSize={12}
                      fontWeight={600}
                      fill={INK}
                    >
                      {(partial ? "≈ " : "") + compactMoney(value, locale, true)}
                    </text>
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

const OUT_LEGEND = "#5f7488";

function MonthRows({ m }: { m: ReportMonth }) {
  const { t, locale } = useI18n();
  const money = (c: number, sign = false) => formatMoney(c, locale, { sign });
  const projected = m.net_cents + m.expected_in_cents + m.expected_out_cents;
  return (
    <>
      <tr>
        <th scope="row" className={cn(td, "text-left font-medium text-ink")}>
          <span className="sm:hidden">{monthName(m.month, locale, "short")}</span>
          <span className="hidden sm:inline">{monthName(m.month, locale)}</span>
          {m.partial && (
            <span className="block text-xs font-normal text-muted-foreground">
              {t("reports.monthly.toDate", { date: formatDate(m.end, locale) })}
            </span>
          )}
        </th>
        <td className={cn(td, "text-right text-verdigris-deep")}>{money(m.in_cents)}</td>
        <td className={cn(td, "text-right text-ink")}>{money(-m.out_cents)}</td>
        <td className={cn(td, "text-right font-semibold text-ink")}>{money(m.net_cents, true)}</td>
      </tr>
      {m.partial && (
        <>
        <tr aria-hidden className="bg-muted/30 sm:hidden">
          <td colSpan={4} className={cn(td, "pb-0 text-left text-muted-foreground")}>
            {t("reports.monthly.expectedRow")}
          </td>
        </tr>
        <tr className="bg-muted/30">
          <th scope="row" className={cn(td, "text-left font-normal text-muted-foreground")}>
            <span className="sr-only sm:not-sr-only">{t("reports.monthly.expectedRow")}</span>
          </th>
          <td className={cn(td, "text-right text-muted-foreground")}>{money(m.expected_in_cents, true)}</td>
          <td className={cn(td, "text-right text-muted-foreground")}>{money(m.expected_out_cents, true)}</td>
          <td className={cn(td, "text-right font-semibold text-ink")}>{money(projected, true)}</td>
        </tr>
        </>
      )}
    </>
  );
}

function downloadCsv(months: ReportMonth[]) {
  const e = (c: number) => (c / 100).toFixed(2);
  const lines = [
    "month,from,to,partial,money_in_eur,money_out_eur,result_eur,expected_in_rest_of_month_eur,expected_out_rest_of_month_eur",
    ...months.map((m) =>
      [m.month, m.start, m.end, m.partial, e(m.in_cents), e(m.out_cents), e(m.net_cents), e(m.expected_in_cents), e(m.expected_out_cents)].join(","),
    ),
  ];
  const url = URL.createObjectURL(new Blob([lines.join("\n") + "\n"], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `tameio-monthly-${months[0]?.month ?? ""}-to-${months.at(-1)?.month ?? ""}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}
