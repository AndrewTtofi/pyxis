"use client";

import { Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { formatMoney } from "@/lib/format";
import type { GrowthPlan } from "@/lib/growth-api";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

// Palette from the chart tokens: --chart-5 (muted) for today, verdigris-deep for the plan.
const TODAY = "#8aa3a6";
const WITH_PLAN = "#1b6a60";
const INK = "#0b2a30";
const AXIS = "#4b6166";

export function monthLabel(month: string, locale: string, style: "short" | "long" = "short") {
  return new Intl.DateTimeFormat(locale, style === "long" ? { month: "long", year: "numeric" } : { month: "short" }).format(
    new Date(`${month}-15T12:00:00`),
  );
}

/** Cash generated per month for the next 12 months, today vs with the plan (after repayments). */
export function GrowChart({ plan }: { plan: GrowthPlan }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  const rows = plan.months.map((m, i) => ({
    month: m,
    today: plan.baseline_month_cents[i] / 100,
    plan: plan.with_plan_month_cents[i] / 100,
  }));
  const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);

  return (
    <figure className="min-w-0">
      <ul className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink" aria-hidden>
        <li className="flex items-center gap-2">
          <span className="size-2.5 rounded-sm" style={{ background: TODAY }} />
          {t("financing.grow.today")}
        </li>
        <li className="flex items-center gap-2">
          <span className="size-2.5 rounded-sm" style={{ background: WITH_PLAN }} />
          {t("financing.grow.withPlan")}
        </li>
      </ul>
      <div className="h-64 w-full" aria-hidden data-testid="growth-chart">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart accessibilityLayer={false} data={rows} barGap={2} barCategoryGap="22%" margin={{ top: 4, right: 4, bottom: 0, left: 4 }}>
            <CartesianGrid vertical={false} stroke="#e4eae8" />
            <XAxis
              dataKey="month"
              tickLine={false}
              axisLine={false}
              tick={{ fill: AXIS, fontSize: 12 }}
              tickFormatter={(m: string) => monthLabel(m, locale)}
              interval="preserveStartEnd"
              minTickGap={4}
            />
            <YAxis width={64} tickLine={false} axisLine={false} tick={{ fill: AXIS, fontSize: 12 }} tickFormatter={(v: number) => money(v * 100)} />
            <ReferenceLine y={0} stroke={INK} strokeOpacity={0.35} />
            <Tooltip
              cursor={{ fill: "rgba(11,42,48,0.05)" }}
              content={({ active, payload }) => {
                const row = active ? (payload?.[0]?.payload as (typeof rows)[number] | undefined) : undefined;
                if (!row) return null;
                return (
                  <div className="rounded-md border border-border bg-card px-3 py-2 text-sm shadow-md">
                    <p className="font-medium text-ink">{monthLabel(row.month, locale, "long")}</p>
                    <p className="text-muted-foreground">
                      {t("financing.grow.today")}: {money(row.today * 100)}
                    </p>
                    <p className="text-verdigris-deep">
                      {t("financing.grow.withPlan")}: {money(row.plan * 100)}
                    </p>
                  </div>
                );
              }}
            />
            <Bar dataKey="today" fill={TODAY} radius={[3, 3, 0, 0]} isAnimationActive={false} />
            <Bar dataKey="plan" fill={WITH_PLAN} radius={[3, 3, 0, 0]} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <details className="mt-3 text-sm">
        <summary className="inline-flex min-h-11 cursor-pointer items-center rounded font-semibold text-verdigris-deep focus-visible:outline-2 focus-visible:outline-verdigris">
          {t("financing.grow.showTable")}
        </summary>
        <div className="mt-2 overflow-x-auto rounded focus-visible:outline-2 focus-visible:outline-verdigris" tabIndex={0} role="region" aria-label={t("financing.grow.tableCaption")}>
          <table className="w-full min-w-[30rem] text-left text-sm tabular-nums">
            <caption className="sr-only">{t("financing.grow.tableCaption")}</caption>
            <thead className="text-muted-foreground">
              <tr className="border-b border-border">
                <th scope="col" className="py-2 pr-3 font-medium">{t("financing.grow.month")}</th>
                <th scope="col" className="py-2 pr-3 text-right font-medium">{t("financing.grow.today")}</th>
                <th scope="col" className="py-2 pr-3 text-right font-medium">{t("financing.grow.repayment")}</th>
                <th scope="col" className="py-2 pr-3 text-right font-medium">{t("financing.grow.withPlan")}</th>
                <th scope="col" className="py-2 text-right font-medium">{t("financing.grow.difference")}</th>
              </tr>
            </thead>
            <tbody className="text-ink">
              {plan.months.map((m, i) => {
                const diff = plan.with_plan_month_cents[i] - plan.baseline_month_cents[i];
                return (
                  <tr key={m} className="border-b border-border/60">
                    <th scope="row" className="py-1.5 pr-3 font-normal">{monthLabel(m, locale, "long")}</th>
                    <td className={cn("py-1.5 pr-3 text-right", plan.baseline_month_cents[i] < 0 && "text-shortfall")}>{money(plan.baseline_month_cents[i])}</td>
                    <td className="py-1.5 pr-3 text-right">{plan.repayments_month_cents[i] ? money(-plan.repayments_month_cents[i]) : "–"}</td>
                    <td className={cn("py-1.5 pr-3 text-right", plan.with_plan_month_cents[i] < 0 && "text-shortfall")}>{money(plan.with_plan_month_cents[i])}</td>
                    <td className="py-1.5 text-right">{formatMoney(diff, locale, { sign: true })}</td>
                  </tr>
                );
              })}
            </tbody>
            <tfoot className="font-semibold text-ink">
              <tr>
                <th scope="row" className="py-2 pr-3">{t("financing.grow.total")}</th>
                <td className="py-2 pr-3 text-right">{money(sum(plan.baseline_month_cents))}</td>
                <td className="py-2 pr-3 text-right">{money(-sum(plan.repayments_month_cents))}</td>
                <td className="py-2 pr-3 text-right">{money(sum(plan.with_plan_month_cents))}</td>
                <td className="py-2 text-right">{formatMoney(sum(plan.with_plan_month_cents) - sum(plan.baseline_month_cents), locale, { sign: true })}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </details>
    </figure>
  );
}
