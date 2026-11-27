"use client";

import { Building2, Check, ChevronDown, CircleAlert, Users, Wallet } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useId, useMemo, useState } from "react";
import { Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { GuidedPlan } from "@/components/guided/guided-plan";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { Button, buttonVariants } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
import {
  compareQuery,
  fundingApi,
  type Comparison,
  type FundingOption,
  type GuidedPlan as Plan,
  type HirePlan,
  type PurchaseQuery,
} from "@/lib/funding-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { DATA_CHANGED_EVENT, useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const CASH = "#c98a1b";
const LOAN = "#1b6a60";
const AXIS = "#4b6166";

type View = "compare" | "hire" | "check-in";

/** /funding: one decision per view. Cash or loan (default), Can I hire?, and the check-in after the plan. */
export function FundingView() {
  const { t } = useI18n();
  const params = useSearchParams();
  const router = useRouter();
  const view = (params.get("view") as View) || "compare";
  const query: PurchaseQuery = params.get("purchase") === "custom"
    ? { purchase: "custom", label: params.get("label") ?? undefined, amount: Number(params.get("amount")) || undefined, date: params.get("date") ?? undefined }
    : { purchase: "oven" };
  const setView = (v: View) => {
    const p = new URLSearchParams(params.toString());
    if (v === "compare") p.delete("view");
    else p.set("view", v);
    router.replace(`/funding${p.toString() ? `?${p}` : ""}`, { scroll: false });
  };
  const tabs: [View, string][] = [
    ["compare", t("funding.tab.compare")],
    ["hire", t("funding.tab.hire")],
    ["check-in", t("funding.tab.checkin")],
  ];

  return (
    <div className="min-w-0 space-y-5">
      <div role="tablist" aria-label={t("funding.tabs")} className="flex flex-wrap gap-2">
        {tabs.map(([id, label]) => (
          <button
            key={id}
            role="tab"
            id={`funding-tab-${id}`}
            aria-selected={view === id}
            aria-controls="funding-panel"
            onClick={() => setView(id)}
            className={cn(
              "min-h-11 rounded-full border px-4 text-base font-medium",
              view === id ? "border-ink bg-ink text-white" : "border-border bg-card text-ink hover:bg-muted",
            )}
          >
            {label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id="funding-panel" aria-labelledby={`funding-tab-${view}`} className="min-w-0">
        {view === "hire" ? <HireView /> : view === "check-in" ? <CheckIn /> : <CompareView query={query} />}
      </div>
    </div>
  );
}

function CompareView({ query }: { query: PurchaseQuery }) {
  const { t, lang, locale } = useI18n();
  const { data: c, error, refresh } = useApi<Comparison>(compareQuery(query));
  const [plan, setPlan] = useState<Plan | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);
  const L = (en: string, el: string) => (lang === "el" ? el : en);
  const money = (cents: number) => formatMoney(cents, locale);

  if (error) return <LoadError error={error} onRetry={refresh} />;
  if (!c) return <Skeleton className="h-96" />;

  async function accept() {
    setBusy(true);
    setFailed(null);
    try {
      const out = await fundingApi.accept(query);
      setPlan(out.plan);
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
    } catch (e) {
      setFailed(e instanceof ApiError ? e.detail : String(e));
    } finally {
      setBusy(false);
    }
  }

  const loan = c.recommendation === "loan";
  const what = c.purchase.key === "oven" ? t("funding.oven") : L(c.purchase.label, c.purchase.label_el);
  return (
    <div className="min-w-0 space-y-5" data-testid="funding-compare">
      <p className="text-base text-muted-foreground">
        {t("funding.purchase", { what, amount: money(c.purchase.amount_cents), date: formatDate(c.purchase.date, locale, "long") })}
      </p>

      {/* The one decision: Pyxis's advice, plain words, one main button. */}
      <section aria-labelledby="funding-advice" className={cn("rounded-xl border-2 p-4 sm:p-6", loan ? "border-verdigris bg-accent/40" : "border-carob bg-carob-soft")}>
        <p className="text-sm font-semibold tracking-wide text-ink uppercase">{t("funding.pyxis")}</p>
        <h2 id="funding-advice" className="mt-1 text-xl leading-snug font-semibold text-ink sm:text-2xl" data-testid="funding-headline">
          {L(c.headline, c.headline_el)}
        </h2>
        <p className="mt-2 text-base leading-relaxed text-ink">{L(c.reason, c.reason_el)}</p>
        <dl className="mt-3 space-y-1 text-sm text-ink">
          <div className="flex flex-wrap gap-x-2">
            <dt className="font-semibold">{t("funding.for.you")}:</dt>
            <dd>{L(c.for_you, c.for_you_el)}</dd>
          </div>
          <div className="flex flex-wrap gap-x-2">
            <dt className="font-semibold">{t("funding.for.bank")}:</dt>
            <dd>{L(c.for_bank, c.for_bank_el)}</dd>
          </div>
        </dl>
        {!plan && (
          <div className="mt-4 flex flex-wrap gap-3">
            {loan ? (
              <>
                <Button className="h-auto min-h-12 px-6 py-2 text-lg whitespace-normal max-w-full shrink" onClick={accept} disabled={busy} data-testid="funding-accept">
                  {busy ? t("funding.accepting") : t("funding.accept")}
                </Button>
                <Link href={c.pre_approve_href} className={cn(buttonVariants({ variant: "outline" }), "h-auto min-h-12 px-6 py-2 text-lg whitespace-normal max-w-full shrink")}>
                  {t("funding.preapprove")}
                </Link>
              </>
            ) : (
              <Link
                href={c.purchase.key === "oven" ? "/inventory" : "/afford"}
                className={cn(buttonVariants(), "h-auto min-h-12 px-6 py-2 text-lg whitespace-normal max-w-full shrink")}
              >
                {t("funding.payCash")}
              </Link>
            )}
          </div>
        )}
        {failed && (
          <p role="alert" className="mt-3 text-base font-medium text-shortfall">
            {failed}
          </p>
        )}
      </section>

      {plan && (
        <div className="space-y-2">
          <p className="text-base font-semibold text-verdigris-deep" role="status">
            {t("funding.planReady")}
          </p>
          <GuidedPlan plan={plan} onChange={setPlan} />
          <Link href="/plans" className="inline-block min-h-10 text-base text-ink underline underline-offset-4">
            {t("funding.openPlan")}
          </Link>
        </div>
      )}

      {/* Side by side on desktop, stacked on phones. */}
      <div className="grid gap-4 md:grid-cols-2">
        <OptionCard option={c.cash} c={c} picked={!loan} icon={<Wallet aria-hidden className="size-6" />} />
        <OptionCard option={c.loan} c={c} picked={loan} icon={<Building2 aria-hidden className="size-6" />} />
      </div>

      <details className="group rounded-lg border border-border bg-card p-4">
        <summary className="flex min-h-10 cursor-pointer list-none items-center gap-2 text-base font-semibold text-ink [&::-webkit-details-marker]:hidden">
          <ChevronDown aria-hidden className="size-5 transition-transform group-open:rotate-180" />
          {t("funding.details")}
        </summary>
        <div className="mt-3 space-y-5">
          <CashChart c={c} />
          <div>
            <h3 className="text-base font-semibold text-ink">{t("funding.uses.title")}</h3>
            <ul className="mt-2 space-y-2">
              {c.uses.map((u) => (
                <li key={u.id} className={cn("rounded-md border p-3", u.best ? "border-verdigris" : "border-border")}>
                  <p className="flex flex-wrap items-baseline justify-between gap-2 text-base font-semibold text-ink">
                    <span>{L(u.title, u.title_el)}</span>
                    {u.value_cents > 0 && <span className="text-verdigris-deep">+{money(u.value_cents)}</span>}
                  </p>
                  <p className="mt-0.5 text-sm text-ink">{L(u.detail, u.detail_el)}</p>
                </li>
              ))}
            </ul>
          </div>
          <dl className="grid gap-x-6 gap-y-2 text-sm text-ink sm:grid-cols-2">
            <div>
              <dt className="text-muted-foreground">{L(c.loan_terms.product, c.loan_terms.product_el)}</dt>
              <dd className="font-semibold">{t("funding.monthlyValue", { amount: money(c.loan_terms.monthly_cents), months: c.loan_terms.term_months })}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">{t("funding.interest")}</dt>
              <dd className="font-semibold">{money(c.loan_terms.total_interest_cents)}</dd>
            </div>
            {c.loan_terms.grade && (
              <div>
                <dt className="text-muted-foreground">{t("funding.grade", { grade: c.loan_terms.grade })}</dt>
                <dd className="font-semibold">{c.loan_terms.submittable ? "✓" : "✕"}</dd>
              </div>
            )}
          </dl>
          <p className="text-sm text-muted-foreground">{L(c.disclaimer, c.disclaimer_el)}</p>
        </div>
      </details>
    </div>
  );
}

function OptionCard({ option, c, picked, icon }: { option: FundingOption; c: Comparison; picked: boolean; icon: React.ReactNode }) {
  const { t, lang, locale } = useI18n();
  const money = (cents: number) => formatMoney(cents, locale);
  const L = (en: string, el: string) => (lang === "el" ? el : en);
  const blocks = lang === "el" ? option.blocks_el : option.blocks;
  const isLoan = option.id === "loan";
  return (
    <section
      aria-labelledby={`opt-${option.id}`}
      data-testid={`funding-option-${option.id}`}
      className={cn("flex min-w-0 flex-col rounded-xl border-2 bg-card p-4 sm:p-5", picked ? "border-verdigris" : "border-border")}
    >
      <div className="flex items-center gap-3">
        <span className={cn("flex size-11 shrink-0 items-center justify-center rounded-full", isLoan ? "bg-accent text-verdigris-deep" : "bg-carob-soft text-carob-deep")}>
          {icon}
        </span>
        <h3 id={`opt-${option.id}`} className="text-lg leading-snug font-semibold text-ink">
          {L(option.title, option.title_el)}
        </h3>
      </div>
      {picked && (
        <p className="mt-2 inline-flex w-fit items-center gap-1.5 rounded-full bg-verdigris-deep px-3 py-1 text-sm font-semibold text-white">
          <Check aria-hidden className="size-4" /> {t("funding.pick")}
        </p>
      )}
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3">
        <div>
          <dt className="text-sm text-muted-foreground">{t("funding.lowest")}</dt>
          <dd className={cn("text-xl font-semibold", option.lowest_cents < 0 ? "text-shortfall" : "text-ink")}>{money(option.lowest_cents)}</dd>
          <dd className="text-sm text-muted-foreground">{formatDate(option.lowest_date, locale)}</dd>
        </div>
        <div>
          <dt className="text-sm text-muted-foreground">{t("funding.yearEnd")}</dt>
          <dd className="text-xl font-semibold text-ink">{money(option.year_end_cents)}</dd>
          {isLoan && <dd className="text-sm text-muted-foreground">{t("funding.owed", { amount: money(option.owed_cents) })}</dd>}
        </div>
        {isLoan && (
          <div>
            <dt className="text-sm text-muted-foreground">{t("funding.monthly")}</dt>
            <dd className="text-xl font-semibold text-ink">{money(c.loan_terms.monthly_cents)}</dd>
          </div>
        )}
        {c.hire?.pays_for_itself && (
          <div>
            <dt className="text-sm text-muted-foreground">{t("funding.hireFrom")}</dt>
            <dd className="text-xl font-semibold text-ink">
              {option.hire_month
                ? new Intl.DateTimeFormat(locale, { month: "long" }).format(new Date(`${option.hire_month}-15T12:00:00`))
                : t("funding.hireNever")}
            </dd>
          </div>
        )}
      </dl>
      {blocks.length > 0 && (
        <ul className="mt-3 space-y-1.5">
          {blocks.map((b) => (
            <li key={b} className="flex gap-2 text-base text-ink">
              <CircleAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-carob" />
              <span>{b}</span>
            </li>
          ))}
        </ul>
      )}
      {isLoan && (
        <p className="mt-auto pt-3 text-base font-semibold text-verdigris-deep">
          {c.net_vs_cash_cents > 0
            ? t("funding.net", { amount: money(c.net_vs_cash_cents) })
            : t("funding.netCash", { amount: money(-c.net_vs_cash_cents) })}
        </p>
      )}
    </section>
  );
}

function CashChart({ c }: { c: Comparison }) {
  const { t, locale } = useI18n();
  const [table, setTable] = useState(false);
  const tableId = useId();
  const rows = useMemo(() => c.path.map((p) => ({ date: p.date, cash: p.cash_cents / 100, loan: p.loan_cents / 100 })), [c.path]);
  const money = (v: number) => formatMoney(v * 100, locale);
  const short = (d: string) => new Intl.DateTimeFormat(locale, { month: "short" }).format(new Date(`${d}T12:00:00`));
  return (
    <div>
      <h3 className="text-base font-semibold text-ink">{t("funding.chart.title")}</h3>
      <ul className="mt-1 flex flex-wrap gap-x-5 text-sm text-ink">
        <li className="flex items-center gap-2">
          <span aria-hidden className="h-1 w-5 rounded" style={{ background: CASH }} /> {t("funding.chart.cash")}
        </li>
        <li className="flex items-center gap-2">
          <span aria-hidden className="h-1 w-5 rounded" style={{ background: LOAN }} /> {t("funding.chart.loan")}
        </li>
      </ul>
      <div className="mt-2 h-[240px] w-full" role="img" aria-label={t("funding.chart.label")}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart accessibilityLayer={false} data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <XAxis dataKey="date" tickFormatter={short} tickLine={false} axisLine={false} tick={{ fill: AXIS, fontSize: 12 }} minTickGap={16} />
            <YAxis tickFormatter={(v: number) => money(v)} tickLine={false} axisLine={false} width={72} tick={{ fill: AXIS, fontSize: 12 }} />
            <ReferenceLine y={0} stroke="#c93a3a" strokeDasharray="4 4" />
            <Tooltip formatter={(v) => money(Number(v))} labelFormatter={(d) => formatDate(String(d), locale, "long")} />
            <Line type="monotone" dataKey="cash" name={t("funding.chart.cash")} stroke={CASH} strokeWidth={3} dot={false} isAnimationActive={false} />
            <Line type="monotone" dataKey="loan" name={t("funding.chart.loan")} stroke={LOAN} strokeWidth={3} dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <button
        type="button"
        aria-expanded={table}
        aria-controls={tableId}
        onClick={() => setTable(!table)}
        className="mt-2 min-h-10 text-sm font-medium text-ink underline underline-offset-4"
      >
        {table ? t("funding.table.hide") : t("funding.table.show")}
      </button>
      {table && (
        <div id={tableId} className="mt-2 overflow-x-auto">
          <table className="w-full min-w-[320px] text-left text-sm">
            <thead>
              <tr className="border-b border-border">
                <th scope="col" className="py-1.5 pr-3 font-semibold">{t("funding.table.date")}</th>
                <th scope="col" className="py-1.5 pr-3 text-right font-semibold">{t("funding.chart.cash")}</th>
                <th scope="col" className="py-1.5 text-right font-semibold">{t("funding.chart.loan")}</th>
              </tr>
            </thead>
            <tbody>
              {c.path.map((p) => (
                <tr key={p.date} className="border-b border-border/60">
                  <th scope="row" className="py-1.5 pr-3 font-normal">{formatDate(p.date, locale)}</th>
                  <td className={cn("py-1.5 pr-3 text-right", p.cash_cents < 0 && "text-shortfall")}>{formatMoney(p.cash_cents, locale)}</td>
                  <td className={cn("py-1.5 text-right", p.loan_cents < 0 && "text-shortfall")}>{formatMoney(p.loan_cents, locale)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function HireView() {
  const { t, lang, locale } = useI18n();
  const [withOven, setWithOven] = useState(true);
  const { data: h, error, refresh } = useApi<HirePlan>(`/funding/hire?with_oven=${withOven}`);
  const L = (en: string, el: string) => (lang === "el" ? el : en);
  const money = (cents: number) => formatMoney(cents, locale);
  if (error) return <LoadError error={error} onRetry={refresh} />;
  if (!h) return <Skeleton className="h-80" />;
  const monthName = (m: string) => new Intl.DateTimeFormat(locale, { month: "long", year: "numeric" }).format(new Date(`${m}-15T12:00:00`));
  return (
    <div className="min-w-0 space-y-5" data-testid="funding-hire">
      <div className="flex flex-wrap gap-2" role="group" aria-label={t("funding.hire.title")}>
        {[true, false].map((v) => (
          <button
            key={String(v)}
            type="button"
            aria-pressed={withOven === v}
            onClick={() => setWithOven(v)}
            className={cn("min-h-11 rounded-full border px-4 text-base", withOven === v ? "border-ink bg-ink text-white" : "border-border bg-card text-ink")}
          >
            {v ? t("funding.hire.withOven") : t("funding.hire.withoutOven")}
          </button>
        ))}
      </div>
      <section aria-labelledby="hire-headline" className={cn("rounded-xl border-2 p-4 sm:p-6", h.pays_for_itself && h.start ? "border-verdigris bg-accent/40" : "border-carob bg-carob-soft")}>
        <p className="flex items-center gap-2 text-sm font-semibold tracking-wide text-ink uppercase">
          <Users aria-hidden className="size-4" /> {t("funding.hire.title")}
        </p>
        <h2 id="hire-headline" className="mt-1 text-xl leading-snug font-semibold text-ink sm:text-2xl" data-testid="hire-headline">
          {L(h.headline, h.headline_el)}
        </h2>
        <p className="mt-2 text-base leading-relaxed text-ink">{L(h.detail, h.detail_el)}</p>
      </section>
      <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label={t("funding.hire.cost")} value={money(h.cost.month_cents)} />
        <Stat label={t("funding.hire.gain")} value={money(h.gain_month_cents)} good />
        <Stat label={t("funding.hire.needed")} value={money(h.cash_needed_cents)} />
        <Stat
          label={t("funding.hire.payback")}
          value={h.payback_months && h.payback_month ? t("funding.hire.paybackValue", { months: h.payback_months, month: monthName(h.payback_month) }) : t("funding.hire.never")}
        />
      </dl>
      {h.product && (
        <section className="rounded-lg border border-border bg-card p-4">
          <h3 className="text-base font-semibold text-ink">{t("funding.hire.product")}</h3>
          <p className="mt-1 text-base text-ink">{L(h.product.why, h.product.why_el)}</p>
          <p className="mt-1 text-sm text-muted-foreground">
            {L(h.product.product, h.product.product_el)} · {money(h.product.amount_cents)}
          </p>
        </section>
      )}
      <div className="flex flex-wrap gap-3">
        <Link href={h.payroll_href} className={cn(buttonVariants({ variant: "outline" }), "h-auto min-h-11 px-5 py-2 text-base whitespace-normal max-w-full shrink")}>
          {t("funding.hire.openPayroll")}
        </Link>
        {h.staff_invite_href && (
          <Link href={h.staff_invite_href} className={cn(buttonVariants({ variant: "outline" }), "h-auto min-h-11 px-5 py-2 text-base whitespace-normal max-w-full shrink")}>
            {t("funding.hire.invite")}
          </Link>
        )}
      </div>
      <details className="group rounded-lg border border-border bg-card p-4">
        <summary className="flex min-h-10 cursor-pointer list-none items-center gap-2 text-base font-semibold text-ink [&::-webkit-details-marker]:hidden">
          <ChevronDown aria-hidden className="size-5 transition-transform group-open:rotate-180" />
          {t("funding.details")}
        </summary>
        <dl className="mt-3 grid gap-2 text-base text-ink sm:grid-cols-2">
          <Row label={t("funding.hire.salary")} value={money(h.cost.salary_month_cents)} />
          <Row label={t("funding.hire.employer")} value={money(h.cost.employer_month_cents)} />
          <Row label={t("funding.hire.thirteenth")} value={money(h.cost.thirteenth_cents)} />
          <Row label={t("funding.hire.year")} value={money(h.cost.year_cents)} />
          <Row label={t("funding.hire.yearNet")} value={money(h.year_net_cents)} />
        </dl>
        <p className="mt-3 text-base text-ink">
          {t("funding.hire.payroll", { now: money(h.payroll_now_cents), after: money(h.payroll_after_cents) })}
        </p>
        <p className="mt-2 text-sm text-muted-foreground">{L(h.disclaimer, h.disclaimer_el)}</p>
      </details>
    </div>
  );
}

function Stat({ label, value, good }: { label: string; value: string; good?: boolean }) {
  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className={cn("mt-1 text-xl font-semibold", good ? "text-verdigris-deep" : "text-ink")}>{value}</dd>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-3 border-b border-border/60 py-1">
      <dt>{label}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  );
}

type CheckInOut =
  | { status: "no_plan" }
  | { status: "waiting"; from: string; text: string; text_el: string }
  | { status: "ready"; actual_month_cents: number; planned_month_cents: number; on_track: boolean; text: string; text_el: string };

function CheckIn() {
  const { t, lang, locale } = useI18n();
  const { data, error, refresh } = useApi<CheckInOut>("/funding/check-in");
  if (error) return <LoadError error={error} onRetry={refresh} />;
  if (!data) return <Skeleton className="h-40" />;
  return (
    <section aria-labelledby="checkin-title" className="rounded-xl border border-border bg-card p-4 sm:p-6" data-testid="funding-checkin">
      <h2 id="checkin-title" className="text-xl font-semibold text-ink">{t("funding.checkin.title")}</h2>
      {data.status === "no_plan" ? (
        <p className="mt-2 text-base text-ink">{t("funding.checkin.none")}</p>
      ) : (
        <>
          <p className="mt-2 text-base text-ink">{lang === "el" ? data.text_el : data.text}</p>
          {data.status === "ready" && (
            <dl className="mt-3 grid gap-3 sm:grid-cols-2">
              <Stat label={t("funding.checkin.actual")} value={formatMoney(data.actual_month_cents, locale)} good={data.on_track} />
              <Stat label={t("funding.checkin.planned")} value={formatMoney(data.planned_month_cents, locale)} />
            </dl>
          )}
        </>
      )}
    </section>
  );
}
