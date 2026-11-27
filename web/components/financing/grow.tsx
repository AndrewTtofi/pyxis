"use client";

import { MapPin } from "lucide-react";
import Link from "next/link";
import { useEffect, useId, useState } from "react";

import { LenderPackLink } from "@/components/financing/lender-pack-link";
import { GrowChart } from "@/components/financing/grow-chart";
import { JiniusShopButton } from "@/components/jinius/shop-draft";
import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { MoreDetails } from "@/components/ui/decision";
import { MobileDisclosure } from "@/components/ui/mobile-disclosure";
import { formatRate } from "@/lib/financing-api";
import { formatDate, formatMoney } from "@/lib/format";
import {
  applyForGrowth,
  DEFAULT_GROWTH_INPUTS,
  GROWTH_APPLICATION_PATH,
  growthPath,
  type CounterLocation,
  type GrowthApplication,
  type GrowthInputs,
  type GrowthLever,
  type GrowthPlan,
  LEVER_IDS,
  type WinWinItem,
} from "@/lib/growth-api";
import { useI18n } from "@/lib/i18n";
import { loansHref } from "@/lib/loans-api";
import { DATA_CHANGED_EVENT, useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";
import { FundingNudge } from "@/components/funding/funding-nudge";

const btnPrimary =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-ink px-4 text-sm font-semibold text-white transition-colors hover:bg-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50";
const btnSecondary =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-border bg-card px-4 text-sm font-semibold text-ink transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50";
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
 * numbers worked out from the business's own history, and why it's good for both sides.
 * `compact` is the Grow tab on /cashflow: the headline, the levers, the loan and the one-tap application, without
 * the chart (the hero's 12-month view shows it) or the win-win (on the Plan tab), and a link to the full plan. */
export function Grow({ compact = false }: { compact?: boolean }) {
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
    if (!compact && loaded && window.location.hash === "#grow") document.getElementById("grow")?.scrollIntoView({ block: "start" });
  }, [loaded, compact]);
  // Applying here also moves the hero's growth line on /cashflow (dashed "if you apply" to solid).
  const onSent = () => {
    void application.refresh();
    if (compact) window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
  };
  return (
    <Section title={t("financing.grow.title")}>
      {!compact && <div id="grow" className="scroll-mt-40" />}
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
          <Headline plan={data} compact={compact} />
          <Levers plan={data} inputs={inputs} onChange={setInputs} compact={compact} />
          <LoanTerms plan={data} compact={compact} />
          <Apply inputs={inputs} application={application.data ?? null} onSent={onSent} />
          {!compact && (
            <MoreDetails summary={t("financing.grow.chartMore")}>
              <div className={card}>
                <h3 className="text-base font-semibold text-ink">{t("financing.grow.chartTitle")}</h3>
                <p className="mb-3 mt-0.5 text-sm text-muted-foreground">{t("financing.grow.chartSubtitle")}</p>
                <GrowChart plan={data} />
              </div>
            </MoreDetails>
          )}
          {!compact && (
            <MoreDetails summary={t("financing.grow.winwinMore")}>
              <WinWinPanel plan={data} />
            </MoreDetails>
          )}
          {compact && (
            <Link
              href="/financing#grow"
              className="inline-flex min-h-11 items-center self-start rounded font-semibold text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-verdigris"
            >
              {t("growth.card.fullPlan")} →
            </Link>
          )}
          <Disclaimer plan={data} compact={compact} />
        </div>
      )}
    </Section>
  );
}

function Headline({ plan, compact = false }: { plan: GrowthPlan; compact?: boolean }) {
  const { t, lang, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  const s = plan.summary;
  const kpis: { label: string; value: string; tone?: "good" | "bad" }[] = [
    { label: t("financing.grow.kpi.gain"), value: money(s.gain_year_cents) },
    { label: t("financing.grow.kpi.repay"), value: s.repayments_year_cents ? money(-s.repayments_year_cents) : t("financing.grow.kpi.noLoan") },
    { label: t("financing.grow.kpi.net"), value: formatMoney(s.net_year_cents, locale, { sign: true }), tone: s.net_year_cents >= 0 ? "good" : "bad" },
    { label: t("financing.grow.kpi.payback"), value: s.payback_months != null ? t("financing.grow.kpi.months", { count: s.payback_months }) : "–" },
  ];
  const b = plan.baseline;
  return (
    <div className={cn("min-w-0 rounded-2xl bg-ink text-white sm:p-6", compact ? "p-4" : "p-5")}>
      <p className={cn("font-semibold leading-snug break-words sm:text-2xl", compact ? "text-lg" : "text-xl")} data-testid="growth-headline">
        {lang === "el" ? plan.headline_el : plan.headline}
      </p>
      <details className="mt-4 text-sm text-white/90">
        <summary className="inline-flex min-h-11 cursor-pointer items-center rounded font-semibold text-white underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-sea">
          {t("financing.grow.how")}
        </summary>
        <dl className={cn("grid grid-cols-2 gap-x-4 sm:grid-cols-4", "mt-3 gap-y-3")}>
        {kpis.map((k) => (
          <div key={k.label} className="min-w-0">
            <dt className="text-sm break-words text-white/80">{k.label}</dt>
            <dd className={cn("mt-0.5 text-lg font-semibold tabular-nums", k.tone === "good" && "text-sea", k.tone === "bad" && "text-[#ffb4b4]")}>{k.value}</dd>
          </div>
        ))}
      </dl>
        <p className="mt-3 max-w-3xl">
          {t("financing.grow.howText", {
            net: money(b.avg_net_month_cents),
            sales: money(b.avg_sales_month_cents),
            thirteenth: money(b.thirteenth_salary_cents),
            margin: Math.round(b.margin_pct),
          })}
        </p>
        {s.coverage != null && (
          <p className="mt-2 max-w-3xl">
            {t("financing.grow.coverageText", { x: s.coverage.toLocaleString(locale, { maximumFractionDigits: 1 }) })}
          </p>
        )}
      </details>
    </div>
  );
}

function Levers({
  plan,
  inputs,
  onChange,
  compact,
}: {
  plan: GrowthPlan;
  inputs: GrowthInputs;
  onChange: (i: GrowthInputs) => void;
  compact: boolean;
}) {
  const { t } = useI18n();
  const byId = Object.fromEntries(plan.levers.map((l) => [l.id, l])) as Record<string, GrowthLever>;
  return (
    <div className="min-w-0">
      <h3 className="mb-3 text-base font-semibold text-ink">{t("financing.grow.levers")}</h3>
      <ul className="grid min-w-0 gap-4 lg:grid-cols-3">
        {LEVER_IDS.filter((id) => byId[id]).map((id) => (
          <LeverCard key={id} lever={byId[id]} inputs={inputs} onChange={onChange} peakShare={plan.baseline.peak_share_pct} compact={compact} />
        ))}
      </ul>
      {/* The optional second counter and the shop draft live on the full plan (/financing#grow). */}
      {!compact && (
        <MoreDetails summary={t("financing.grow.counter.more")} className="mt-4">
          <CounterCard plan={plan} inputs={inputs} onChange={onChange} />
        </MoreDetails>
      )}
    </div>
  );
}

/** Optional fourth lever: a second counter at a high-footfall spot, from Nicosia city data. */
function CounterCard({ plan, inputs, onChange }: { plan: GrowthPlan; inputs: GrowthInputs; onChange: (i: GrowthInputs) => void }) {
  const { t, lang, locale } = useI18n();
  const uid = useId();
  const lever = [...plan.levers, ...(plan.optional_levers ?? [])].find((l) => l.id === "counter");
  const locations: CounterLocation[] = plan.counter_locations ?? [];
  if (!lever || !locations.length) return null;
  const el = lang === "el";
  const on = inputs.counter;
  const money = (c: number) => formatMoney(c, locale);
  // Follow the owner's pick at once (the plan refetches after a short debounce).
  const selected = locations.find((l) => l.id === inputs.counterLocation) ?? locations.find((l) => l.selected) ?? locations[0];
  return (
    <div className={cn(card, on && "ring-verdigris/40")} data-testid="lever-counter">
      <div className="flex flex-wrap items-center gap-2">
        <h4 className="min-w-0 text-base font-semibold break-words text-ink">{el ? lever.title_el : lever.title}</h4>
        <span className="inline-flex items-center gap-1 rounded-full bg-accent px-2 py-0.5 text-xs font-semibold text-verdigris-deep">
          <MapPin aria-hidden className="size-3.5" strokeWidth={1.8} />
          {t("financing.grow.counter.badge")}
        </span>
        <span className="rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground">{t("financing.grow.counter.optional")}</span>
      </div>
      <p className="mt-1 self-start rounded-md bg-carob-soft px-2 py-1 text-xs font-medium break-words text-carob-deep">{el ? lever.product_el : lever.product}</p>
      <label className="mt-3 inline-flex min-h-11 cursor-pointer items-center gap-2 text-sm font-medium text-ink">
        <input type="checkbox" className="size-5 accent-[#1b6a60]" checked={on} onChange={(e) => onChange({ ...inputs, counter: e.target.checked })} />
        {t("financing.grow.include")}
      </label>
      <fieldset className="mt-2 min-w-0">
        <legend className="text-sm font-medium text-ink">{t("financing.grow.counter.where")}</legend>
        <div className="mt-2 grid min-w-0 gap-2 md:grid-cols-3">
          {locations.map((loc) => (
            <label
              key={loc.id}
              className={cn(
                "flex min-w-0 cursor-pointer gap-2 rounded-xl border p-3 text-sm",
                loc.id === selected.id ? "border-verdigris bg-accent" : "border-border bg-card hover:bg-muted",
              )}
            >
              <input
                type="radio"
                name={`${uid}-loc`}
                className="mt-0.5 size-4 shrink-0 accent-[#1b6a60]"
                checked={loc.id === selected.id}
                onChange={() => onChange({ ...inputs, counterLocation: loc.id })}
              />
              <span className="min-w-0">
                <span className="block font-semibold break-words text-ink">{el ? loc.name_el : loc.name}</span>
                <span className="block text-muted-foreground">{el ? loc.when_el : loc.when}</span>
                <span className="block font-semibold text-verdigris-deep tabular-nums">
                  {t("financing.grow.counter.locGain", { amount: money(loc.gain_year_cents) })}
                </span>
                <span className="block text-muted-foreground tabular-nums">{t("financing.grow.counter.fitout", { amount: money(loc.fitout_cents) })}</span>
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      <MobileDisclosure summary={t("financing.grow.details")} className="mt-3">
        <p className="text-sm break-words text-ink">{el ? lever.detail_el : lever.detail}</p>
      </MobileDisclosure>
      {selected.url && (
        <p className="mt-1 text-xs text-muted-foreground">
          {t("financing.grow.counter.source", { place: selected.place, licence: plan.city_source?.licence ?? "CC BY 4.0" })}{" "}
          <a href={selected.url} target="_blank" rel="noreferrer" className="font-medium text-verdigris-deep underline underline-offset-2">
            nicosia.org.cy
          </a>
        </p>
      )}
      <div className="pt-3">
        {on ? (
          <p className="text-base font-semibold text-verdigris-deep tabular-nums">{t("financing.grow.gain", { amount: money(lever.gain_year_cents) })}</p>
        ) : (
          <p className="text-sm font-medium text-muted-foreground">{t("financing.grow.counter.off")}</p>
        )}
        <p className="text-sm text-muted-foreground">{t("financing.grow.investment", { amount: money(lever.investment_cents) })}</p>
      </div>
    </div>
  );
}

function LeverCard({
  lever,
  inputs,
  onChange,
  peakShare,
  compact = false,
}: {
  lever: GrowthLever;
  inputs: GrowthInputs;
  onChange: (i: GrowthInputs) => void;
  peakShare: number;
  compact?: boolean;
}) {
  const { t, lang, locale } = useI18n();
  const uid = useId();
  const on = lever.id === "counter" ? inputs.counter : inputs.include[lever.id];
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
      <label className="mt-2 inline-flex min-h-11 cursor-pointer items-center gap-2 self-start text-sm font-medium text-ink">
        <input
          type="checkbox"
          className="size-5 accent-[#1b6a60]"
          checked={on}
          onChange={(e) => onChange({ ...inputs, include: { ...inputs.include, [lever.id]: e.target.checked } })}
        />
        {t("financing.grow.include")}
      </label>
      <MoreDetails summary={t("financing.grow.details")} className="mt-1">
      <p className="self-start rounded-md bg-carob-soft px-2 py-1 text-sm font-medium break-words text-carob-deep">{el ? lever.product_el : lever.product}</p>
      <p className="mt-2 text-sm break-words text-ink">{el ? lever.detail_el : lever.detail}</p>
      {lever.id === "oven" && <FundingNudge context="growth" compact className="mt-2" />}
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
            className="mt-1 min-h-11 w-full max-w-40 rounded-xl border border-input bg-card px-3 text-sm text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris"
            aria-describedby={`${uid}-mkt-hint`}
          />
          <p id={`${uid}-mkt-hint`} className="mt-1 text-xs text-muted-foreground">
            {t("financing.grow.marketplaceHint")}
          </p>
        </div>
      )}
      </MoreDetails>
      {lever.id === "marketplace" && !compact && <JiniusShopButton className="mt-3" />}

      {lever.id === "suppliers" && (
        <Link href="/offers" className="mt-3 inline-flex min-h-11 items-center gap-1 self-start rounded text-sm font-semibold text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-verdigris">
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
      <MobileDisclosure summary={t("financing.grow.details")} className="mb-3">
        <p className="text-sm text-muted-foreground">{t("financing.grow.winwinSubtitle")}</p>
      </MobileDisclosure>
      <div className="grid min-w-0 gap-4 md:grid-cols-2" data-testid="win-win">
        <WinWinColumn title={t("financing.grow.forBusiness")} items={plan.win_win.business} />
        <WinWinColumn title={t("financing.grow.forBank")} items={plan.win_win.bank} />
      </div>
    </div>
  );
}

function LoanTerms({ plan }: { plan: GrowthPlan; compact?: boolean }) {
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
    [t("financing.grow.loan.term"), t("financing.months", { count: l.term_months })],
    [t("financing.grow.loan.monthly"), money(l.monthly_cents)],
  ];
  // Interest rate, total interest and the first repayment sit behind "Details".
  const more: [string, string][] = [
    [t("financing.grow.loan.rate"), t("financing.aprValue", { apr: formatRate(l.apr, locale) })],
    [t("financing.grow.loan.interest"), money(l.total_interest_cents)],
    [t("financing.grow.loan.first"), l.first_repayment_date ? formatDate(l.first_repayment_date, locale, "long") : "–"],
  ];
  return (
    <div className={card}>
      <h3 className="text-base font-semibold text-ink">{t("financing.grow.loan")}</h3>
      <p className="mt-0.5 text-sm text-muted-foreground">{lang === "el" ? l.product_el : l.product}</p>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3">
        {rows.map(([k, v]) => (
          <div key={k} className="min-w-0">
            <dt className="text-sm break-words text-muted-foreground">{k}</dt>
            <dd className="text-base font-semibold tabular-nums text-ink">{v}</dd>
          </div>
        ))}
      </dl>
      <MoreDetails summary={t("ui.details")} className="mt-2">
        <dl className="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3">
          {more.map(([k, v]) => (
            <div key={k} className="min-w-0">
              <dt className="text-sm break-words text-muted-foreground">{k}</dt>
              <dd className="text-base font-semibold tabular-nums text-ink">{v}</dd>
            </div>
          ))}
        </dl>
      </MoreDetails>
      {plan.levers.some((lv) => lv.id === "oven" && lv.included) && (
        <Link href={loansHref("business", { purpose: t("loans.entry.oven"), amount_cents: l.amount_cents })} className={cn(btnSecondary, "mt-4")}>
          {t("loans.entry.preapprove")}
        </Link>
      )}
    </div>
  );
}

function Apply({ inputs, application, onSent }: { inputs: GrowthInputs; application: GrowthApplication | null; onSent: () => void }) {
  const { t, lang } = useI18n();
  const [step, setStep] = useState<"idle" | "confirm" | "sending">("idle");
  const [error, setError] = useState<Error>();
  const any = LEVER_IDS.some((id) => inputs.include[id]) || inputs.counter;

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
          <LenderPackLink />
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

function Disclaimer({ plan, compact = false }: { plan: GrowthPlan; compact?: boolean }) {
  const { t, lang } = useI18n();
  const text = lang === "el" ? plan.disclaimer_el : plan.disclaimer;
  if (compact) return <p className="text-xs text-muted-foreground">{text}</p>;
  return (
    <MoreDetails summary={t("financing.grow.disclaimerTitle")}>
      <p className="text-sm text-muted-foreground">{text}</p>
    </MoreDetails>
  );
}
