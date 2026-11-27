"use client";

import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { formatMoney } from "@/lib/format";
import { applyForGrowth, DEFAULT_GROWTH_INPUTS, LEVER_IDS, type GrowthTrajectory } from "@/lib/growth-api";
import { useI18n } from "@/lib/i18n";
import { DATA_CHANGED_EVENT } from "@/lib/use-api";

/** The climax after the bridge: the Bank of Cyprus growth package, one confirmed tap away. */
export function NowGrow({ data, chartId }: { data: GrowthTrajectory; chartId: string }) {
  const { t, locale } = useI18n();
  const [confirming, setConfirming] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState(false);
  const money = (c: number) => formatMoney(c, locale);
  const s = data.summary;
  const loan = data.loan;
  const app = data.application;

  const showChart = () => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    document.getElementById(chartId)?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  };

  const send = async () => {
    setSending(true);
    setError(false);
    try {
      await applyForGrowth({ ...DEFAULT_GROWTH_INPUTS, include: { oven: true, marketplace: true, suppliers: true } });
      setConfirming(false);
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
      // Let the chart redraw its growth line solid, then show it.
      window.setTimeout(showChart, 400);
    } catch {
      setError(true);
    }
    setSending(false);
  };

  const stats = [
    { value: `+${money(s.net_year_cents)}`, label: t("growth.card.net") },
    ...(s.payback_months ? [{ value: t("growth.card.paybackValue", { months: s.payback_months }), label: t("growth.card.payback") }] : []),
    ...(s.coverage ? [{ value: `${s.coverage.toLocaleString(locale)}×`, label: t("growth.card.cover") }] : []),
  ];

  return (
    <section
      aria-labelledby="now-grow-title"
      className="rounded-lg border-2 border-verdigris bg-card px-4 py-5 sm:px-8 sm:py-7"
      data-testid="now-grow"
    >
      <p className="text-sm font-semibold tracking-wide text-verdigris-deep uppercase">{t("growth.card.eyebrow")}</p>
      <h2 id="now-grow-title" className="mt-1 text-xl leading-snug font-bold text-ink sm:text-3xl">
        {t("growth.card.title")}
      </h2>
      <p className="mt-2 text-sm text-muted-foreground sm:text-base">{t("growth.card.lead")}</p>
      <ul className="mt-3 space-y-1.5 text-sm text-ink sm:text-base">
        {LEVER_IDS.filter((id) => data.levers.includes(id)).map((id) => (
          <li key={id} className="flex gap-2">
            <span aria-hidden className="font-bold text-verdigris-deep">
              +
            </span>
            <span className="min-w-0">
              {id === "oven"
                ? t("growth.card.oven", { amount: money(loan.amount_cents), months: loan.term_months, monthly: money(loan.monthly_cents) })
                : t(`growth.card.${id}`)}
            </span>
          </li>
        ))}
      </ul>

      <dl className="mt-4 grid grid-cols-3 gap-px overflow-hidden rounded-xl border border-border bg-border sm:mt-5">
        {stats.map((st) => (
          <div key={st.label} className="min-w-0 bg-verdigris/8 px-2.5 py-2 sm:px-4 sm:py-3">
            <dd className="text-base font-bold text-ink tabular-nums sm:text-3xl sm:text-verdigris-deep">{st.value}</dd>
            <dt className="text-xs break-words hyphens-auto text-ink sm:text-sm">{st.label}</dt>
          </div>
        ))}
      </dl>

      <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-3" aria-live="polite">
        {app ? (
          <div data-testid="now-grow-sent" className="min-w-0">
            <p className="text-lg font-semibold text-verdigris-deep">✓ {t("growth.card.sent")}</p>
            <p className="text-sm text-ink">{t("growth.card.sentBody")}</p>
            <p className="text-sm text-muted-foreground">{t("growth.card.ref", { ref: app.ref })}</p>
            <button
              type="button"
              onClick={showChart}
              className="mt-1 inline-flex min-h-11 items-center font-medium text-verdigris-deep underline-offset-2 hover:underline"
            >
              {t("growth.card.seeChart")} ↑
            </button>
          </div>
        ) : confirming ? (
          <div className="min-w-0 max-w-2xl rounded-md bg-muted/60 p-4">
            <p className="text-sm text-ink">{t("growth.card.confirm")}</p>
            <div className="mt-3 flex flex-wrap gap-3">
              <Button onClick={send} disabled={sending} className="h-11 px-5 text-base">
                {sending ? t("growth.card.sending") : t("growth.card.send")}
              </Button>
              <Button variant="outline" onClick={() => setConfirming(false)} disabled={sending} className="h-11 px-5 text-base">
                {t("growth.card.cancel")}
              </Button>
            </div>
            {error && (
              <p role="alert" className="mt-2 text-sm text-shortfall">
                {t("growth.card.error")}
              </p>
            )}
          </div>
        ) : (
          <Button size="lg" onClick={() => setConfirming(true)} className="h-12 px-6 text-base">
            {t("growth.card.apply")}
          </Button>
        )}
        <Link href="/financing#grow" className="inline-flex min-h-11 items-center font-medium text-verdigris-deep underline-offset-2 hover:underline">
          {t("growth.card.fullPlan")} →
        </Link>
      </div>
      <p className="mt-3 text-sm text-muted-foreground">{t("growth.card.indicative")}</p>
    </section>
  );
}
