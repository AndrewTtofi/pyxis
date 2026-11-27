"use client";

import { useMemo } from "react";
import { Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { PathPoint } from "@/lib/financing-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";

const INK = "#0b2a30";
const VERDIGRIS = "#1f6b62";
const SHORTFALL = "#c93a3a";

/** The forecast with and without the loan, from a few weeks before the payout to the horizon. */
export function EffectChart({ path, payoutDate }: { path: PathPoint[]; payoutDate: string }) {
  const { t, locale } = useI18n();
  const rows = useMemo(() => {
    // Start about three weeks before the payout so the difference is readable.
    const startIdx = Math.max(0, path.findIndex((p) => p.date >= payoutDate) - 21);
    return path.slice(startIdx).map((p) => ({ date: p.date, without: p.without_cents / 100, with: p.with_cents / 100 }));
  }, [path, payoutDate]);
  const ticks = rows.filter((r, i) => i % 7 === 0).map((r) => r.date);
  const fmt = (v: number) => formatMoney(v * 100, locale);

  return (
    <figure className="min-w-0">
      <div className="h-56 w-full" role="img" aria-label={t("financing.effect.chartLabel")}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <XAxis
              dataKey="date"
              ticks={ticks}
              tickFormatter={(d: string) => formatDate(d, locale)}
              tickLine={false}
              axisLine={false}
              tick={{ fill: "#4b6166", fontSize: 12 }}
              minTickGap={16}
            />
            <YAxis width={64} tickLine={false} axisLine={false} tick={{ fill: "#4b6166", fontSize: 12 }} tickFormatter={fmt} />
            <ReferenceLine y={0} stroke={INK} strokeOpacity={0.35} />
            <Line
              dataKey="without"
              name={t("financing.effect.without")}
              type="monotone"
              stroke={SHORTFALL}
              strokeWidth={2}
              strokeDasharray="5 4"
              dot={false}
              isAnimationActive={false}
            />
            <Line dataKey="with" name={t("financing.effect.with")} type="monotone" stroke={VERDIGRIS} strokeWidth={2.5} dot={false} isAnimationActive={false} />
            <Tooltip
              cursor={{ stroke: INK, strokeOpacity: 0.3 }}
              content={({ active, payload }) => {
                const row = active ? (payload?.[0]?.payload as (typeof rows)[number] | undefined) : undefined;
                if (!row) return null;
                return (
                  <div className="rounded-md border border-border bg-card px-3 py-2 text-sm shadow-md">
                    <p className="font-medium text-ink">{formatDate(row.date, locale, "long")}</p>
                    <p className="text-verdigris-deep">
                      {t("financing.effect.with")}: {fmt(row.with)}
                    </p>
                    <p className={row.without < 0 ? "text-shortfall" : "text-muted-foreground"}>
                      {t("financing.effect.without")}: {fmt(row.without)}
                    </p>
                  </div>
                );
              }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink">
        <span className="inline-flex items-center gap-2">
          <svg width="22" height="6" aria-hidden="true">
            <line x1="0" y1="3" x2="22" y2="3" stroke={VERDIGRIS} strokeWidth="2.5" />
          </svg>
          {t("financing.effect.with")}
        </span>
        <span className="inline-flex items-center gap-2">
          <svg width="22" height="6" aria-hidden="true">
            <line x1="0" y1="3" x2="22" y2="3" stroke={SHORTFALL} strokeWidth="2" strokeDasharray="5 4" />
          </svg>
          {t("financing.effect.without")}
        </span>
      </figcaption>
    </figure>
  );
}
