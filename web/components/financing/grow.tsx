"use client";

import Link from "next/link";
import { useEffect, useId, useState } from "react";

import { GrowChart } from "@/components/financing/grow-chart";
import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { formatRate } from "@/lib/financing-api";
import { formatDate, formatMoney } from "@/lib/format";
import {
  applyForGrowth,
  DEFAULT_GROWTH_INPUTS,
  GROWTH_APPLICATION_PATH,
  growthPath,
  type GrowthApplication,
  type GrowthInputs,
  type GrowthLever,
  type GrowthPlan,
  LEVER_IDS,
  type WinWinItem,
} from "@/lib/growth-api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const btnPrimary =
  "inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-ink px-4 text-sm font-semibold text-white transition-colors hover:bg-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50";
const btnSecondary =
  "inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-border bg-card px-4 text-sm font-semibold text-ink transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50";
const card = "min-w-0 rounded-xl bg-card p-4 ring-1 ring-foreground/10 sm:p-5";

/** Debounce a value so dragging the slider doesn't fire a request per pixel. */
function useDebounced<T>(value: T, ms: number) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const id = window.setTimeout(() => setV(value), ms);
    return () => window.clearTimeout(id);
  }, [value, ms]);
  return v;
}

/** "Grow out of it": a Bank of Cyprus equipment loan plus Jinius Marketplace and Tenders, with the
 * numbers worked out from the business's own history, and why it's good for both sides. */
export function Grow() {
  const { t } = useI18n();
  const [inputs, setInputs] = useState<GrowthInputs>(DEFAULT_GROWTH_INPUTS);
  const debounced = useDebounced(inputs, 350);
  const plan = useApi<GrowthPlan>(growthPath(debounced));
  const application = useApi<GrowthApplication | null>(GROWTH_APPLICATION_PATH);

  const refreshPlan = plan.refresh;
  const refreshApp = application.refresh;
  useEffect(() => {
    const onReset = () => {
      setInputs(DEFAULT_GROWTH_INPUTS);
      void refreshPlan();
      void refreshApp();
    };
    window.addEventListener("pyxis:reset", onReset);
    return () => window.removeEventListener("pyxis:reset", onReset);
  }, [refreshPlan, refreshApp]);

  const data = plan.data;
  // Arriving from the overview's "See the full plan" (/financing#grow): scroll here once it has loaded.
  const loaded = !!data;
  useEffect(() => {
    if (loaded && window.location.hash === "#grow") document.getElementById("grow")?.scrollIntoView({ block: "start" });
  }, [loaded]);
  return (
    <Section title={t("financing.grow.title")} subtitle={t("financing.grow.subtitle")}>
      <div id="grow" className="scroll-mt-40" />
      {plan.error && !data && <LoadError error={plan.error} onRetry={plan.refresh} />}
      {!data && !plan.error && (
        <div aria-live="polite" className="space-y-3">
          <p className="text-sm text-muted-foreground">{t("financing.grow.loading")}</p>
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-64 w-full" />
        </div>
      )}
      {data && (
        <div className={cn("flex min-w-0 flex-col gap-6 transition-opacity", plan.loading && "opacity-80")} aria-busy={plan.loading}>
          <Headline plan={data} />
          <Levers plan={data} inputs={inputs} onChange={setInputs} />
          <div className={card}>
            <h3 className="text-base font-semibold text-ink">{t("financing.grow.chartTitle")}</h3>
            <p className="mb-3 mt-0.5 text-sm text-muted-foreground">{t("financing.grow.chartSubtitle")}</p>
            <GrowChart plan={data} />
          </div>
          <WinWinPanel plan={data} />
          <LoanTerms plan={data} />
          <Apply inputs={inputs} application={application.data ?? null} onSent={() => void application.refresh()} />
          <Disclaimer plan={data} />
        </div>
      )}
    </Section>
  );
}

function Headline({ plan }: { plan: GrowthPlan }) {
  const { t, lang, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  const s = plan.summary;
  const kpis: { label: string; value: string; tone?: "good" | "bad" }[] = [
    { label: t("financing.grow.kpi.gain"), value: money(s.gain_year_cents) },
    { label: t("financing.grow.kpi.repay"), value: s.repayments_year_cents ? money(-s.repayments_year_cents) : t("financing.grow.kpi.noLoan") },
    { label: t("financing.grow.kpi.net"), value: formatMoney(s.net_year_cents, locale, { sign: true }), tone: s.net_year_cents >= 0 ? "good" : "bad" },
    {
      label: t("financing.grow.kpi.coverage"),
      value: s.coverage != null ? t("financing.grow.kpi.coverageValue", { x: s.coverage.toLocaleString(locale, { maximumFractionDigits: 1 }) }) : "–",
    },
    { label: t("financing.grow.kpi.payback"), value: s.payback_months != null ? t("financing.grow.kpi.months", { count: s.payback_months }) : "–" },
  ];
  const b = plan.baseline;
  return (
    <div className="min-w-0 rounded-2xl bg-ink p-5 text-white sm:p-6">
      <p className="text-xl font-semibold leading-snug break-words sm:text-2xl" data-testid="growth-headline">
        {lang === "el" ? plan.headline_el : plan.headline}
      </p>
      <dl className="mt-5 grid grid-cols-2 gap-x-4 gap-y-4 sm:grid-cols-3 lg:grid-cols-5">
        {kpis.map((k) => (
          <div key={k.label} className="min-w-0">
            <dt className="text-sm break-words text-white/80">{k.label}</dt>
            <dd className={cn("mt-0.5 text-lg font-semibold tabular-nums", k.tone === "good" && "text-sea", k.tone === "bad" && "text-[#ffb4b4]")}>{k.value}</dd>
          </div>
        ))}
      </dl>
      <details className="mt-4 text-sm text-white/90">
        <summary className="inline-flex min-h-8 cursor-pointer items-center rounded font-semibold text-white underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-sea">
          {t("financing.grow.how")}
        </summary>
        <p className="mt-2 max-w-3xl">
          {t("financing.grow.howText", {
            net: money(b.avg_net_month_cents),
            sales: money(b.avg_sales_month_cents),
            thirteenth: money(b.thirteenth_salary_cents),
            margin: Math.round(b.margin_pct),
          })}
        </p>
      </details>
    </div>
  );
}

function Levers({ plan, inputs, onChange }: { plan: GrowthPlan; inputs: GrowthInputs; onChange: (i: GrowthInputs) => void }) {
  const { t } = useI18n();
  const byId = Object.fromEntries(plan.levers.map((l) => [l.id, l])) as Record<string, GrowthLever>;
  return (
    <div className="min-w-0">
      <h3 className="mb-3 text-base font-semibold text-ink">{t("financing.grow.levers")}</h3>
      <ul className="grid min-w-0 gap-4 lg:grid-cols-3">
        {LEVER_IDS.filter((id) => byId[id]).map((id) => (
          <LeverCard key={id} lever={byId[id]} inputs={inputs} onChange={onChange} peakShare={plan.baseline.peak_share_pct} />
        ))}
      </ul>
    </div>
  );
}

function LeverCard({ lever, inputs, onChange, peakShare }: { lever: GrowthLever; inputs: GrowthInputs; onChange: (i: GrowthInputs) => void; peakShare: number }) {
  const { t, lang, locale } = useI18n();
  const uid = useId();
  const on = inputs.include[lever.id];
  const money = (c: number) => formatMoney(c, locale);
  const el = lang === "el";
  const [euros, setEuros] = useState(String(Math.round(inputs.marketplaceMonthCents / 100)));
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- follow a reset from outside
    setEuros(String(Math.round(inputs.marketplaceMonthCents / 100)));
  }, [inputs.marketplaceMonthCents]);

  return (
    <li className={cn(card, "flex flex-col", on && "ring-verdigris/40")} data-testid={`lever-${lever.id}`}>
      <div className="flex items-start justify-between gap-3">
        <h4 className="min-w-0 text-base font-semibold break-words text-ink">{el ? lever.title_el : lever.title}</h4>
      </div>
      <p className="mt-1 self-start rounded-md bg-carob-soft px-2 py-1 text-xs font-medium break-words text-carob-deep">{el ? lever.product_el : lever.product}</p>
      <label className="mt-3 inline-flex min-h-10 cursor-pointer items-center gap-2 self-start text-sm font-medium text-ink">
        <input
          type="checkbox"
          className="size-5 accent-[#1b6a60]"
          checked={on}
          onChange={(e) => onChange({ ...inputs, include: { ...inputs.include, [lever.id]: e.target.checked } })}
        />
        {t("financing.grow.include")}
      </label>
      <p className="mt-2 text-sm break-words text-ink">{el ? lever.detail_el : lever.detail}</p>

      {lever.id === "oven" && (
        <div className="mt-3">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <label htmlFor={`${uid}-uplift`} className="text-sm font-medium text-ink">
              {t("financing.grow.uplift")}
            </label>
            <output htmlFor={`${uid}-uplift`} className="text-sm font-semibold tabular-nums text-ink">
              {t("financing.grow.upliftValue", { pct: inputs.ovenUpliftPct })}
            </output>
          </div>
          <input
            id={`${uid}-uplift`}
            type="range"
            min={0}
            max={20}
            step={1}
            value={inputs.ovenUpliftPct}
            disabled={!on}
            onChange={(e) => onChange({ ...inputs, ovenUpliftPct: Number(e.target.value) })}
            className="mt-1 w-full accent-[#1b6a60]"
            aria-describedby={`${uid}-uplift-hint`}
          />
          <p id={`${uid}-uplift-hint`} className="mt-1 text-xs text-muted-foreground">
            {t("financing.grow.upliftHint", { share: Math.round(peakShare) })}
          </p>
        </div>
      )}

      {lever.id === "marketplace" && (
        <div className="mt-3">
          <label htmlFor={`${uid}-mkt`} className="text-sm font-medium text-ink">
            {t("financing.grow.marketplace")}
          </label>
          <input
            id={`${uid}-mkt`}
            type="number"
            inputMode="numeric"
            min={0}
            max={10000}
            step={50}
            value={euros}
            disabled={!on}
            onChange={(e) => {
              setEuros(e.target.value);
              const n = Number(e.target.value);
              if (Number.isFinite(n) && n >= 0 && n <= 10000) onChange({ ...inputs, marketplaceMonthCents: Math.round(n) * 100 });
            }}
            className="mt-1 min-h-10 w-full max-w-40 rounded-xl border border-input bg-card px-3 text-sm text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris"
            aria-describedby={`${uid}-mkt-hint`}
          />
          <p id={`${uid}-mkt-hint`} className="mt-1 text-xs text-muted-foreground">
            {t("financing.grow.marketplaceHint")}
          </p>
        </div>
      )}

      {lever.id === "suppliers" && (
        <Link href="/offers" className="mt-3 inline-flex min-h-8 items-center gap-1 self-start rounded text-sm font-semibold text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-verdigris">
          {t("financing.grow.seeOffers")}
        </Link>
      )}

      <div className="mt-auto pt-4">
        {on ? (
          <p className="text-base font-semibold text-verdigris-deep tabular-nums">
            {lever.source === "unavailable" ? t("financing.grow.unavailable") : t("financing.grow.gain", { amount: money(lever.gain_year_cents) })}
          </p>
        ) : (
          <p className="text-sm font-medium text-muted-foreground">{t("financing.grow.notIncluded")}</p>
        )}
        {lever.investment_cents > 0 && <p className="text-sm text-muted-foreground">{t("financing.grow.investment", { amount: money(lever.investment_cents) })}</p>}
      </div>
    </li>
  );
}

function WinWinColumn({ title, items }: { title: string; items: WinWinItem[] }) {
  const { lang, locale } = useI18n();
  return (
    <div className={card}>
      <h4 className="text-base font-semibold text-ink">{title}</h4>
      <ul className="mt-3 divide-y divide-border">
        {items.map((it) => (
          <li key={it.label} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 py-2">
            <span className="min-w-0 flex-1 basis-48 text-sm break-words text-ink">{lang === "el" ? it.label_el : it.label}</span>
            <span className="text-sm font-semibold tabular-nums text-ink">{formatMoney(it.value_cents, locale)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function WinWinPanel({ plan }: { plan: GrowthPlan }) {
  const { t } = useI18n();
  return (
    <div className="min-w-0">
      <h3 className="text-base font-semibold text-ink">{t("financing.grow.winwin")}</h3>
      <p className="mb-3 text-sm text-muted-foreground">{t("financing.grow.winwinSubtitle")}</p>
      <div className="grid min-w-0 gap-4 md:grid-cols-2" data-testid="win-win">
        <WinWinColumn title={t("financing.grow.forBusiness")} items={plan.win_win.business} />
        <WinWinColumn title={t("financing.grow.forBank")} items={plan.win_win.bank} />
      </div>
    </div>
  );
}

function LoanTerms({ plan }: { plan: GrowthPlan }) {
  const { t, lang, locale } = useI18n();
  const l = plan.loan;
  const money = (c: number) => formatMoney(c, locale);
  if (!l.amount_cents) {
    return (
      <div className={card}>
        <h3 className="text-base font-semibold text-ink">{t("financing.grow.loan")}</h3>
        <p className="mt-1 text-sm text-muted-foreground">{t("financing.grow.loanNone")}</p>
      </div>
    );
  }
  const rows: [string, string][] = [
    [t("financing.grow.loan.amount"), money(l.amount_cents)],
    [t("financing.grow.loan.rate"), t("financing.aprValue", { apr: formatRate(l.apr, locale) })],
    [t("financing.grow.loan.term"), t("financing.months", { count: l.term_months })],
    [t("financing.grow.loan.monthly"), money(l.monthly_cents)],
    [t("financing.grow.loan.interest"), money(l.total_interest_cents)],
    [t("financing.grow.loan.first"), l.first_repayment_date ? formatDate(l.first_repayment_date, locale, "long") : "–"],
  ];
  return (
    <div className={card}>
      <h3 className="text-base font-semibold text-ink">{t("financing.grow.loan")}</h3>
      <p className="mt-0.5 text-sm text-muted-foreground">{lang === "el" ? l.product_el : l.product}</p>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3 lg:grid-cols-6">
        {rows.map(([k, v]) => (
          <div key={k} className="min-w-0">
            <dt className="text-sm break-words text-muted-foreground">{k}</dt>
            <dd className="text-base font-semibold tabular-nums text-ink">{v}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function Apply({ inputs, application, onSent }: { inputs: GrowthInputs; application: GrowthApplication | null; onSent: () => void }) {
  const { t, lang } = useI18n();
  const [step, setStep] = useState<"idle" | "confirm" | "sending">("idle");
  const [error, setError] = useState<Error>();
  const any = LEVER_IDS.some((id) => inputs.include[id]);

  async function send() {
    setStep("sending");
    setError(undefined);
    try {
      await applyForGrowth(inputs);
      onSent();
      setStep("idle");
    } catch (e) {
      setError(e as Error);
      setStep("confirm");
    }
  }

  return (
    <div className="min-w-0 rounded-xl border border-verdigris/40 bg-accent p-4 sm:p-5" aria-live="polite">
      {application && step === "idle" && (
        <div className="mb-3" data-testid="growth-sent">
          <p className="text-base font-semibold text-verdigris-deep">{t("financing.grow.sent")}</p>
          <p className="mt-0.5 text-sm text-ink">{lang === "el" ? application.message_el : application.message}</p>
          <p className="mt-0.5 text-sm text-muted-foreground">{t("financing.grow.sentRef", { ref: application.ref })}</p>
        </div>
      )}
      {step === "idle" && (
        <>
          <button type="button" className={application ? btnSecondary : btnPrimary} disabled={!any} onClick={() => setStep("confirm")}>
            {application ? t("financing.grow.applyAgain") : t("financing.grow.apply")}
          </button>
          {!any && <p className="mt-2 text-sm text-muted-foreground">{t("financing.grow.pickOne")}</p>}
        </>
      )}
      {step !== "idle" && (
        <div role="group" aria-label={t("financing.grow.apply")}>
          <p className="text-sm text-ink">{t("financing.grow.confirm")}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button type="button" className={btnPrimary} disabled={step === "sending"} onClick={() => void send()}>
              {step === "sending" ? t("financing.grow.sending") : t("financing.grow.confirmYes")}
            </button>
            <button type="button" className={btnSecondary} disabled={step === "sending"} onClick={() => setStep("idle")}>
              {t("financing.grow.confirmNo")}
            </button>
          </div>
          {error && (
            <div className="mt-3">
              <LoadError error={error} onRetry={() => void send()} />
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function Disclaimer({ plan }: { plan: GrowthPlan }) {
  const { lang } = useI18n();
  return <p className="text-sm text-muted-foreground">{lang === "el" ? plan.disclaimer_el : plan.disclaimer}</p>;
}
