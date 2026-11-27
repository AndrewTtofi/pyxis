"use client";

import { Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { formatDate, formatMoney } from "@/lib/format";
import type { AssistantCard } from "@/lib/assistant-api";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const TONE: Record<string, string> = {
  bad: "text-shortfall",
  good: "text-verdigris-deep",
  warn: "text-carob-deep",
};

const VERDICT: Record<string, { box: string; key: "assistant.verdict.yes" | "assistant.verdict.tight" | "assistant.verdict.no" }> = {
  yes: { box: "border-verdigris/40 bg-accent", key: "assistant.verdict.yes" },
  tight: { box: "border-carob/40 bg-carob-soft", key: "assistant.verdict.tight" },
  no: { box: "border-shortfall/30 bg-shortfall-soft", key: "assistant.verdict.no" },
};

function MiniForecast({
  points,
  labels,
}: {
  points: { date: string; balance_cents: number; with_change_cents?: number | null }[];
  labels?: [string, string];
}) {
  const { t, locale } = useI18n();
  // Two named lines (e.g. "Pay cash" / "Borrow") when the card says so; else the plan and the change.
  const baseLabel = labels?.[0] ?? t("assistant.chart");
  const changeLabel = labels?.[1] ?? t("assistant.withChange");
  const hasChange = points.some((p) => p.with_change_cents != null);
  const rows = points.map((p) => ({ date: p.date, base: p.balance_cents / 100, change: p.with_change_cents != null ? p.with_change_cents / 100 : null }));
  const low = points.reduce((m, p) => Math.min(m, p.balance_cents, p.with_change_cents ?? Infinity), Infinity);
  return (
    <figure className="rounded-xl border border-border p-3">
      <figcaption className="mb-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
        <span className="flex items-center gap-1.5">
          <span aria-hidden className="h-0.5 w-4 bg-ink" />
          {baseLabel}
        </span>
        {hasChange && (
          <span className="flex items-center gap-1.5">
            <span aria-hidden className="w-4 border-t-2 border-dashed border-carob" />
            {changeLabel}
          </span>
        )}
        <span className="ml-auto">{t("assistant.lowest", { amount: formatMoney(low, locale) })}</span>
      </figcaption>
      <div className="h-32" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart accessibilityLayer={false} data={rows} margin={{ top: 6, right: 4, bottom: 0, left: 0 }}>
            <XAxis dataKey="date" hide />
            <YAxis hide domain={["dataMin", "dataMax"]} />
            <ReferenceLine y={0} stroke="#c93a3a" strokeOpacity={0.5} />
            <Tooltip
              labelFormatter={(d) => formatDate(String(d), locale)}
              formatter={(v, n) => [formatMoney(Number(v) * 100, locale), n === "base" ? baseLabel : changeLabel]}
              contentStyle={{ borderRadius: 10, borderColor: "#d5dedc", fontSize: 12 }}
            />
            <Line type="monotone" dataKey="base" stroke="#0b2a30" strokeWidth={2} dot={false} />
            {hasChange && <Line type="monotone" dataKey="change" stroke="#c98a1b" strokeWidth={2} strokeDasharray="4 3" dot={false} />}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
}

export function AssistantCards({ cards }: { cards: AssistantCard[] }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  if (!cards?.length) return null;
  const metrics = cards.filter((c) => c.type === "metric");
  return (
    <div className="flex flex-col gap-2">
      {metrics.length > 0 && (
        <dl className="grid grid-cols-2 gap-2">
          {metrics.map((m, i) => (
            <div key={i} className="min-w-0 rounded-xl border border-border px-3 py-2">
              <dt className="text-xs text-muted-foreground">
                {m.label}
                {m.date ? `, ${formatDate(m.date, locale)}` : ""}
              </dt>
              <dd className={cn("text-lg font-semibold tabular-nums text-ink", m.tone && TONE[m.tone])}>{money(m.value_cents)}</dd>
            </div>
          ))}
        </dl>
      )}
      {cards.map((c, i) => {
        if (c.type === "forecast") return <MiniForecast key={i} points={c.points} labels={c.labels} />;
        if (c.type === "list")
          return (
            <div key={i} className="rounded-xl border border-border px-3 py-2">
              <p className="text-xs font-semibold text-ink">{c.title}</p>
              <ul className="mt-1 divide-y divide-border">
                {c.items.map((it, j) => (
                  <li key={j} className="flex items-baseline justify-between gap-3 py-1.5">
                    <span className="min-w-0 text-sm text-ink">
                      {it.label}
                      {it.detail && <span className="block text-xs text-muted-foreground">{it.detail}</span>}
                    </span>
                    {it.amount_cents != null && <span className="shrink-0 text-sm font-semibold tabular-nums text-ink">{money(it.amount_cents)}</span>}
                  </li>
                ))}
              </ul>
            </div>
          );
        if (c.type === "afford") {
          const v = VERDICT[c.verdict] ?? VERDICT.no;
          return (
            <div key={i} className={cn("rounded-xl border px-3 py-2.5", v.box)}>
              <p className="text-sm font-semibold text-ink">{t(v.key)}</p>
              <p className="text-xs text-ink/75">
                {c.label}, {money(c.amount_cents)}. {t("assistant.lowest", { amount: money(c.lowest_cents) })}
              </p>
              {c.alternatives.length > 0 && (
                <ul className="mt-2 flex flex-col gap-1">
                  {c.alternatives.map((a, j) => (
                    <li key={j} className="flex items-center justify-between gap-2 text-xs text-ink">
                      <span>{a.label}</span>
                      <span className="font-semibold">{t(VERDICT[a.verdict]?.key ?? "assistant.verdict.no")}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          );
        }
        return null;
      })}
    </div>
  );
}
