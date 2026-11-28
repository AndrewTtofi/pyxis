"use client";

// Smart loans, customer side: cash first, then the Bank of Cyprus options, the grade in one
// sentence, a short consent screen, the bank's answer and "Accept". Plain words, big buttons,
// the numbers a banker cares about (APR, total interest) behind "Details".
import { Check, ChevronDown, ChevronLeft, ChevronRight, Download, FileText, Send } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useId, useRef, useState } from "react";

import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { MoreDetails } from "@/components/ui/decision";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import {
  type Application,
  type Grade,
  type LoanKind,
  type LoanOption,
  loansApi,
  packUrl,
  type Quote,
  type Risk,
  type Workspace,
} from "@/lib/loans-api";
import { parseEuros } from "@/lib/afford-api";
import { DATA_CHANGED_EVENT, useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const btnPrimary =
  "inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-ink px-5 text-base font-semibold text-white transition-colors hover:bg-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50";
const btnSecondary =
  "inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-border bg-card px-5 text-base font-semibold text-ink transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50";
const card = "min-w-0 rounded-2xl bg-card p-5 ring-1 ring-foreground/10 sm:p-6";

const GRADE_TONE: Record<Grade, string> = {
  A: "bg-verdigris-deep text-white",
  B: "bg-verdigris text-white",
  C: "bg-carob text-ink",
  D: "bg-shortfall-soft text-shortfall ring-2 ring-shortfall",
  E: "bg-shortfall text-white",
};

export function GradeBadge({ grade, size = "lg" }: { grade: Grade; size?: "lg" | "sm" }) {
  const { t } = useI18n();
  return (
    <span
      role="img"
      aria-label={t("loans.grade", { grade })}
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-full font-bold",
        size === "lg" ? "size-16 text-3xl" : "size-8 text-base",
        GRADE_TONE[grade],
      )}
    >
      {grade}
    </span>
  );
}

const TOTAL_STEPS = 4;

/** "Step 2 of 4" with a four-part progress bar, above the step's heading. */
function StepHeader({ n }: { n: number }) {
  const { t } = useI18n();
  return (
    <div className="mb-4">
      <p className="text-base font-semibold text-verdigris-deep">{t("ui.step", { n, total: TOTAL_STEPS })}</p>
      <div aria-hidden className="mt-2 grid max-w-sm grid-cols-4 gap-1.5">
        {Array.from({ length: TOTAL_STEPS }, (_, i) => (
          <span key={i} className={cn("h-2 rounded-full", i < n ? "bg-verdigris-deep" : "bg-limestone-deep")} />
        ))}
      </div>
    </div>
  );
}

/** Back on the left, the step's main button on the right; both big. */
function StepNav({ onBack, next }: { onBack?: () => void; next?: React.ReactNode }) {
  const { t } = useI18n();
  return (
    <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
      {onBack ? (
        <button type="button" className={btnSecondary} onClick={onBack}>
          <ChevronLeft aria-hidden className="size-5" />
          {t("ui.back")}
        </button>
      ) : (
        <span />
      )}
      {next}
    </div>
  );
}

// ---- Page ---------------------------------------------------------------------------------
export function LoansView({ workspace }: { workspace: Workspace }) {
  const { t } = useI18n();
  const params = useSearchParams();
  const router = useRouter();
  const purpose = params.get("purpose");
  const amount = Number(params.get("amount") ?? "");
  const appId = Number(params.get("application") ?? "");
  const base = workspace === "personal" ? "/personal/loans" : "/loans";
  const list = useApi<{ applications: Application[] }>(`/loans/applications?workspace=${workspace}`);
  const [justSent, setJustSent] = useState<number | null>(null);

  const showApp = justSent ?? (appId > 0 ? appId : null);
  const inQuote = !showApp && !!purpose && amount > 0;
  const start = useCallback(
    (p: string, cents: number) => router.push(`${base}?${new URLSearchParams({ purpose: p, amount: String(cents) })}`),
    [base, router],
  );

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,20rem)] lg:gap-8">
      <div className="min-w-0 space-y-8">
        {showApp ? (
          <ApplicationCard id={showApp} workspace={workspace} onChange={list.refresh} />
        ) : purpose && amount > 0 ? (
          <QuoteFlow
            key={`${purpose}-${amount}`}
            workspace={workspace}
            purpose={purpose}
            amountCents={amount}
            merchant={params.get("merchant")}
            offerId={params.get("offer")}
            kind={(params.get("kind") as LoanKind | null) ?? undefined}
            goalId={Number(params.get("goal") ?? "") || undefined}
            onBack={() => router.push(`${base}?${new URLSearchParams({ draft: purpose, draftAmount: String(amount) })}`)}
            onSent={(a) => {
              setJustSent(a.id);
              void list.refresh();
              router.replace(`${base}?application=${a.id}`);
            }}
          />
        ) : (
          <QuoteForm
            workspace={workspace}
            onSubmit={start}
            initialWhat={params.get("draft") ?? ""}
            initialAmount={Number(params.get("draftAmount") ?? "") > 0 ? String(Number(params.get("draftAmount")) / 100) : ""}
          />
        )}
        {showApp && (
          <Link href={base} onClick={() => setJustSent(null)} className={btnSecondary}>
            {t("loans.form.another")}
          </Link>
        )}
      </div>
      {/* One step per screen on phones: the list of applications waits until the flow is done. */}
      <ApplicationsList apps={list.data?.applications} base={base} current={showApp} className={inQuote ? "hidden lg:block" : undefined} />
    </div>
  );
}

function QuoteForm({
  workspace,
  onSubmit,
  initialWhat = "",
  initialAmount = "",
}: {
  workspace: Workspace;
  onSubmit: (purpose: string, cents: number) => void;
  initialWhat?: string;
  initialAmount?: string;
}) {
  const { t } = useI18n();
  const [what, setWhat] = useState(initialWhat);
  const [amount, setAmount] = useState(initialAmount);
  const [error, setError] = useState("");
  const ids = useId();
  return (
    <form
      className={cn(card, "space-y-5")}
      onSubmit={(e) => {
        e.preventDefault();
        const cents = Math.round(parseEuros(amount));
        if (!what.trim() || !Number.isFinite(cents) || cents <= 0) {
          setError(t("loans.form.bad"));
          return;
        }
        onSubmit(what.trim(), cents);
      }}
    >
      <StepHeader n={1} />
      <h2 className="text-xl font-semibold text-ink sm:text-2xl">{t("loans.form.title")}</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="grid gap-1.5 text-base font-medium text-ink" htmlFor={`${ids}-what`}>
          {t("loans.form.what")}
          <input
            id={`${ids}-what`}
            value={what}
            onChange={(e) => setWhat(e.target.value)}
            placeholder={t(`loans.form.whatPlaceholder.${workspace}`)}
            maxLength={120}
            className="min-h-12 rounded-xl border border-border bg-background px-3 text-base"
          />
        </label>
        <label className="grid gap-1.5 text-base font-medium text-ink" htmlFor={`${ids}-amount`}>
          {t("loans.form.amount")}
          <input
            id={`${ids}-amount`}
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            inputMode="decimal"
            placeholder="2500"
            className="min-h-12 rounded-xl border border-border bg-background px-3 text-base tabular-nums"
          />
        </label>
      </div>
      {error && (
        <p role="alert" className="text-base text-shortfall">
          {error}
        </p>
      )}
      <div className="flex justify-end">
        <button type="submit" className={btnPrimary}>
          {t("loans.form.submit")}
          <ChevronRight aria-hidden className="size-5" />
        </button>
      </div>
    </form>
  );
}

// ---- Quote --------------------------------------------------------------------------------
function QuoteFlow(props: {
  workspace: Workspace;
  purpose: string;
  amountCents: number;
  merchant: string | null;
  offerId: string | null;
  kind?: LoanKind;
  goalId?: number;
  onBack: () => void;
  onSent: (a: Application) => void;
}) {
  const { workspace, purpose, amountCents, merchant, offerId, kind, goalId, onBack, onSent } = props;
  const { t, lang, locale } = useI18n();
  const el = lang === "el";
  const [quote, setQuote] = useState<Quote | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [chosen, setChosen] = useState<string | null>(null);
  const [step, setStep] = useState<2 | 3 | 4>(2);
  const [keptCash, setKeptCash] = useState(false);
  const [consent, setConsent] = useState(false);
  const [sending, setSending] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const money = (c: number) => formatMoney(c, locale);

  const focusHeading = () =>
    requestAnimationFrame(() => {
      heading.current?.focus({ preventScroll: true });
      heading.current?.closest("section")?.scrollIntoView({ block: "nearest" });
    });

  const load = useCallback(async () => {
    setError(null);
    try {
      const q = await loansApi.quote({ workspace, purpose, amount_cents: amountCents, merchant, offer_id: offerId, kind, goal_id: goalId });
      setQuote(q);
      setChosen(q.recommended_option_id);
      requestAnimationFrame(() => heading.current?.focus({ preventScroll: true }));
    } catch (e) {
      setError(e as Error);
    }
  }, [workspace, purpose, amountCents, merchant, offerId, kind, goalId]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetch the quote once per purchase
    void load();
  }, [load]);

  if (error) return <LoadError error={error} onRetry={load} />;
  if (!quote) return <Skeleton className="h-96" />;

  const a = quote.affordability;
  const option = quote.options.find((o) => o.id === chosen) ?? quote.options[0];
  const go = (n: 2 | 3 | 4) => {
    setStep(n);
    focusHeading();
  };
  const tone =
    a.cash_verdict === "yes"
      ? "border-verdigris/40 bg-verdigris/5"
      : a.cash_verdict === "tight"
        ? "border-carob/40 bg-carob-soft"
        : "border-shortfall/30 bg-shortfall-soft";

  const send = async () => {
    setSending(true);
    try {
      onSent(await loansApi.apply({ workspace, quote_id: quote.id, option_id: option.id, consent: true, lang }));
    } catch (e) {
      setError(e as Error);
    } finally {
      setSending(false);
    }
  };

  const what = (
    <p className="mt-1 text-base text-muted-foreground">
      {purpose} · {money(amountCents)}
      {merchant ? ` · ${merchant}` : ""}
    </p>
  );

  return (
    <div>
      {step === 2 && (
        <section aria-labelledby="loan-cash" className={cn("rounded-2xl border p-5 sm:p-6", tone)}>
          <StepHeader n={2} />
          <h2 id="loan-cash" className="text-xl font-semibold text-ink sm:text-2xl">
            {t("loans.step.cash")}
          </h2>
          {what}
          <h3 ref={heading} tabIndex={-1} className="mt-4 text-2xl leading-snug font-bold text-ink outline-none sm:text-3xl">
            {el ? a.headline_el : a.headline_en}
          </h3>
          <p className="mt-2 max-w-2xl text-lg leading-relaxed text-ink">{el ? a.detail_el : a.detail_en}</p>
          {a.free_fixes.length > 0 && (
            <MoreDetails className="mt-4" summary={t("loans.fixes.title")}>
              <ul className="space-y-2">
                {a.free_fixes.map((f) => (
                  <li key={f.title_en} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-card p-3 ring-1 ring-foreground/10">
                    <span className="min-w-0 flex-1 text-base text-ink">{el ? f.title_el : f.title_en}</span>
                    <Link href={f.href} className="inline-flex min-h-11 items-center rounded-xl border border-border px-4 text-base font-semibold text-ink hover:bg-muted">
                      {t("loans.fixes.open")}
                    </Link>
                  </li>
                ))}
              </ul>
            </MoreDetails>
          )}
          {keptCash && (
            <p role="status" className="mt-4 text-base font-medium text-verdigris-deep">
              {t("loans.cash.kept")}
            </p>
          )}
          <StepNav
            onBack={onBack}
            next={
              a.recommend === "cash" ? (
                <div className="flex flex-wrap gap-3">
                  <button type="button" className={btnSecondary} onClick={() => go(3)}>
                    {t("loans.cash.spread")}
                  </button>
                  <button type="button" className={btnPrimary} onClick={() => setKeptCash(true)} disabled={keptCash}>
                    <Check aria-hidden />
                    {t("loans.cash.keep")}
                  </button>
                </div>
              ) : (
                <button type="button" className={btnPrimary} onClick={() => go(3)}>
                  {t("loans.next.options")}
                  <ChevronRight aria-hidden className="size-5" />
                </button>
              )
            }
          />
        </section>
      )}

      {step === 3 && (
        <section aria-labelledby="loan-options" className={card}>
          <StepHeader n={3} />
          <h2 id="loan-options" ref={heading} tabIndex={-1} className="text-xl font-semibold text-ink outline-none sm:text-2xl">
            {t("loans.step.options")}
          </h2>
          {what}
          <div role="radiogroup" aria-labelledby="loan-options" className="mt-4 grid gap-3">
            {quote.options.map((o) => (
              <OptionCard
                key={o.id}
                option={o}
                workspace={workspace}
                selected={o.id === option.id}
                recommended={o.id === quote.recommended_option_id}
                onSelect={() => setChosen(o.id)}
              />
            ))}
          </div>
          <StepNav
            onBack={() => go(2)}
            next={
              <button type="button" className={btnPrimary} onClick={() => go(4)}>
                {t("ui.next")}
                <ChevronRight aria-hidden className="size-5" />
              </button>
            }
          />
        </section>
      )}

      {step === 4 && (
        <section aria-labelledby="loan-risk" className={card}>
          <StepHeader n={4} />
          <h2 id="loan-risk" ref={heading} tabIndex={-1} className="text-xl font-semibold text-ink outline-none sm:text-2xl">
            {t("loans.step.risk")}
          </h2>
          <p className="mt-1 text-base text-muted-foreground">{kindLabel(t, option)}</p>
          <RiskSummary risk={option.risk} summary={firstSentence(el ? option.summary_el : option.summary_en)} />
          {!option.risk.submittable && (
            <div className="mt-5 rounded-xl bg-shortfall-soft p-4">
              <h3 className="text-lg font-semibold text-ink">{t("loans.e.title")}</h3>
              <p className="mt-1 text-base text-ink">{t("loans.e.body")}</p>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-base text-ink">
                {(el ? option.risk.improve_el : option.risk.improve_en).map((x) => (
                  <li key={x}>{x}</li>
                ))}
              </ul>
            </div>
          )}
          <StepNav
            onBack={() => go(3)}
            next={
              option.risk.submittable ? (
                <button type="button" className={btnPrimary} onClick={() => setConsent(true)}>
                  <Send aria-hidden />
                  {t("loans.send")}
                </button>
              ) : undefined
            }
          />
        </section>
      )}

      {consent && <ConsentDialog quote={quote} sending={sending} onCancel={() => setConsent(false)} onConfirm={send} />}
    </div>
  );
}

/** The plain first sentence ("You pay €155 a month for 4 years."); the bank's reasoning goes behind Details. */
function firstSentence(text: string): string {
  const i = text.indexOf(". ");
  return i < 0 ? text : text.slice(0, i + 1);
}
function restOf(text: string): string {
  const i = text.indexOf(". ");
  return i < 0 ? "" : text.slice(i + 2);
}

function kindLabel(t: ReturnType<typeof useI18n>["t"], o: Pick<LoanOption, "kind" | "term_months">) {
  return `${t(`loans.kind.${o.kind}`)} · ${t("loans.kind.term", { n: o.term_months })}`;
}

function OptionCard({
  option: o,
  workspace,
  selected,
  recommended,
  onSelect,
}: {
  option: LoanOption;
  workspace: Workspace;
  selected: boolean;
  recommended: boolean;
  onSelect: () => void;
}) {
  const { t, lang, locale } = useI18n();
  const el = lang === "el";
  const money = (c: number) => formatMoney(c, locale);
  return (
    <div className={cn("rounded-2xl bg-card p-4 ring-1 sm:p-5", selected ? "ring-2 ring-verdigris" : "ring-foreground/10")}>
      <button
        type="button"
        role="radio"
        aria-checked={selected}
        onClick={onSelect}
        className="flex w-full items-start gap-4 text-left focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-verdigris"
      >
        <GradeBadge grade={o.risk.grade} size="sm" />
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-center gap-2">
            <span className="text-lg font-semibold text-ink">{kindLabel(t, o)}</span>
            {recommended && (
              <span className="rounded-full bg-verdigris/10 px-2.5 py-0.5 text-sm font-semibold text-verdigris-deep">{t("loans.option.recommended")}</span>
            )}
          </span>
          <span className="mt-1 block text-base leading-relaxed text-ink">{firstSentence(el ? o.summary_el : o.summary_en)}</span>
        </span>
        <span
          aria-hidden
          className={cn(
            "mt-1 inline-flex size-6 shrink-0 items-center justify-center rounded-full border-2",
            selected ? "border-verdigris bg-verdigris text-white" : "border-border",
          )}
        >
          {selected && <Check className="size-4" />}
        </span>
      </button>
      <details className="group mt-3 pl-12">
        <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-1 text-base font-semibold text-verdigris-deep">
          {t("loans.option.details")}
          <ChevronDown aria-hidden className="size-4 transition-transform group-open:rotate-180" />
        </summary>
        {restOf(el ? o.summary_el : o.summary_en) && (
          <p className="mt-2 text-base leading-relaxed text-ink">{restOf(el ? o.summary_el : o.summary_en)}</p>
        )}
        <dl className="mt-2 grid gap-x-6 gap-y-2 text-base sm:grid-cols-2">
          <Row label={t("loans.option.product")} value={el ? o.product_el : o.product_en} />
          <Row label={t("loans.option.apr")} value={`${(o.apr * 100).toLocaleString(locale, { maximumFractionDigits: 1 })}%`} />
          <Row label={t("loans.option.interest")} value={money(o.total_interest_cents)} />
          <Row label={t("loans.option.total")} value={money(o.total_repayable_cents)} />
          <Row label={t("loans.option.first")} value={formatDate(o.first_payment, locale, "long")} />
          {workspace === "business" && o.lowest_cents !== null && (
            <Row label={t("loans.option.lowest")} value={`${money(o.lowest_cents)}${o.lowest_date ? ` (${formatDate(o.lowest_date, locale)})` : ""}`} />
          )}
          {workspace === "personal" && o.free_monthly_after_cents !== null && (
            <Row label={t("loans.option.free")} value={money(o.free_monthly_after_cents)} />
          )}
        </dl>
      </details>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="font-medium text-ink tabular-nums">{value}</dd>
    </div>
  );
}

const STATUS_DOT = { good: "bg-verdigris", ok: "bg-sea", weak: "bg-carob", bad: "bg-shortfall" } as const;

export function RiskSummary({ risk, summary }: { risk: Risk; summary?: string }) {
  const { t, lang } = useI18n();
  const el = lang === "el";
  return (
    <div className="mt-4">
      <div className="flex items-start gap-4">
        <GradeBadge grade={risk.grade} />
        <div className="min-w-0">
          <p className="text-xl font-semibold text-ink">{el ? risk.headline_el : risk.headline_en}</p>
          {summary && <p className="mt-1 text-lg leading-relaxed text-ink">{summary}</p>}
          <p className="mt-1 text-sm text-muted-foreground">{t("loans.grade.scale")}</p>
        </div>
      </div>
      <details className="group mt-4">
        <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-1 text-base font-semibold text-verdigris-deep">
          {t("loans.grade.why")}
          <ChevronDown aria-hidden className="size-4 transition-transform group-open:rotate-180" />
        </summary>
        <ul className="mt-2 space-y-3">
          {risk.factors.map((f) => (
            <li key={f.key} className="flex gap-3">
              <span aria-hidden className={cn("mt-2 size-2.5 shrink-0 rounded-full", STATUS_DOT[f.status])} />
              <span className="min-w-0 text-base text-ink">
                <span className="font-semibold">{el ? f.label_el : f.label_en}</span>{" "}
                <span className="text-muted-foreground">({t(`loans.status.${f.status}`)})</span>
                <span className="block">{el ? f.reason_el : f.reason_en}</span>
              </span>
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}

function ConsentDialog({ quote, sending, onCancel, onConfirm }: { quote: Quote; sending: boolean; onCancel: () => void; onConfirm: () => void }) {
  const { t, lang } = useI18n();
  const el = lang === "el";
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby="consent-title"
      onCancel={(e) => {
        e.preventDefault();
        onCancel();
      }}
      className="m-auto w-[min(34rem,calc(100vw-2rem))] rounded-2xl bg-card p-0 text-ink shadow-xl backdrop:bg-ink/50"
    >
      <div className="p-6">
        <h2 id="consent-title" className="text-2xl font-bold text-ink">
          {t("loans.consent.title")}
        </h2>
        <p className="mt-3 text-lg text-ink">{t("loans.consent.body")}</p>
        <ul className="mt-3 space-y-2">
          {(el ? quote.shared.el : quote.shared.en).map((x) => (
            <li key={x} className="flex gap-2 text-base text-ink">
              <Check aria-hidden className="mt-1 size-4 shrink-0 text-verdigris-deep" />
              {x}
            </li>
          ))}
        </ul>
        <p className="mt-4 rounded-xl bg-limestone-deep p-3 text-base font-medium text-ink">{el ? quote.shared.not_shared_el : quote.shared.not_shared_en}</p>
        <div className="mt-6 flex flex-wrap gap-3">
          <button type="button" className={btnPrimary} onClick={onConfirm} disabled={sending} autoFocus>
            <Send aria-hidden />
            {sending ? t("loans.consent.sending") : t("loans.consent.yes")}
          </button>
          <button type="button" className={btnSecondary} onClick={onCancel} disabled={sending}>
            {t("loans.consent.no")}
          </button>
        </div>
      </div>
    </dialog>
  );
}

// ---- Application status -------------------------------------------------------------------
export function ApplicationCard({ id, workspace, onChange }: { id: number; workspace: Workspace; onChange?: () => void }) {
  const { t, lang, locale } = useI18n();
  const el = lang === "el";
  const { data: app, error, refresh } = useApi<Application>(`/loans/applications/${id}`);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<Error | null>(null);
  const money = (c: number) => formatMoney(c, locale);
  const waiting = app && (app.status === "submitted" || app.status === "in_review");

  useEffect(() => {
    if (!waiting) return;
    // Poll every second so the (mock) bank's answer shows as soon as it's made (PARTNER_AUTO_DECISION_S).
    const timer = setInterval(() => void refresh(), 1000);
    return () => clearInterval(timer);
  }, [waiting, refresh]);
  const lastStatus = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (app && lastStatus.current && lastStatus.current !== app.status) onChange?.();
    lastStatus.current = app?.status;
  }, [app, onChange]);

  if (error && !app) return <LoadError error={error} onRetry={refresh} />;
  if (!app) return <Skeleton className="h-64" />;
  const d = app.decision;

  const accept = async () => {
    setBusy(true);
    setActionError(null);
    try {
      await loansApi.accept(app.id);
      setConfirming(false);
      await refresh();
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
    } catch (e) {
      setActionError(e as Error);
    } finally {
      setBusy(false);
    }
  };

  const head = waiting
    ? t("loans.app.sent")
    : app.status === "accepted"
      ? t("loans.app.accepted")
      : d?.decision === "preapproved"
        ? t("loans.app.yes")
        : d?.decision === "conditional"
          ? t("loans.app.conditional")
          : t("loans.app.no");
  const tone = waiting
    ? "border-border bg-card"
    : d?.decision === "declined"
      ? "border-shortfall/30 bg-shortfall-soft"
      : "border-verdigris/40 bg-verdigris/5";

  return (
    <section aria-labelledby="app-head" aria-live="polite" className={cn("rounded-2xl border p-5 sm:p-6", tone)}>
      <p className="text-base text-muted-foreground">
        {t("loans.app.ref", { ref: app.ref })} · {app.purpose} · {money(app.amount_cents)}
      </p>
      <h2 id="app-head" className="mt-2 text-2xl leading-snug font-bold text-ink sm:text-3xl">
        {head}
      </h2>
      {waiting && (
        <p className="mt-2 flex items-center gap-2 text-lg text-ink">
          <span aria-hidden className="size-3 animate-pulse rounded-full bg-verdigris" />
          {app.status === "in_review" ? t("loans.app.review") : t("loans.app.waiting")}
        </p>
      )}
      {d && d.decision !== "declined" && (
        <div className="mt-3 space-y-1">
          <p className="text-xl font-semibold text-ink tabular-nums">
            {t("loans.app.offer", { amount: money(d.amount_cents), monthly: money(d.monthly_cents), term: d.term_months })}
          </p>
          {app.status !== "accepted" && <p className="text-base text-ink">{t("loans.app.until", { date: formatDate(d.expires_at, locale, "long") })}</p>}
        </div>
      )}
      {d && (el ? d.conditions_el : d.conditions).length > 0 && (
        <div className="mt-4">
          <h3 className="text-lg font-semibold text-ink">{t("loans.app.conditions")}</h3>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-base text-ink">
            {(el ? d.conditions_el : d.conditions).map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
        </div>
      )}
      {d?.decision === "declined" && (el ? d.reason_el : d.reason) && (
        <p className="mt-3 text-base text-ink">
          <span className="font-semibold">{t("loans.app.reason")}:</span> {el ? d.reason_el : d.reason}
        </p>
      )}
      <div className="mt-6 flex flex-wrap gap-3">
        {app.can_accept && !confirming && (
          <button type="button" className={btnPrimary} onClick={() => setConfirming(true)}>
            <Check aria-hidden />
            {t("loans.app.accept")}
          </button>
        )}
        {app.status === "accepted" && (
          <Link href={workspace === "personal" ? "/personal" : "/cashflow"} className={btnPrimary}>
            {workspace === "personal" ? t("loans.app.seePersonal") : t("loans.app.seePlan")}
          </Link>
        )}
        <a href={packUrl(app, lang)} className={btnSecondary}>
          <Download aria-hidden />
          {t("loans.app.pack")}
        </a>
      </div>
      {confirming && d && (
        <div role="alertdialog" aria-labelledby="accept-q" className="mt-5 rounded-xl bg-card p-4 ring-2 ring-verdigris">
          <p id="accept-q" className="text-lg font-semibold text-ink">
            {t("loans.app.acceptConfirm", { amount: money(d.amount_cents), monthly: money(d.monthly_cents) })}
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            <button type="button" className={btnPrimary} onClick={accept} disabled={busy} autoFocus>
              {busy ? t("loans.app.accepting") : t("loans.app.acceptYes")}
            </button>
            <button type="button" className={btnSecondary} onClick={() => setConfirming(false)} disabled={busy}>
              {t("loans.consent.no")}
            </button>
          </div>
        </div>
      )}
      {actionError && (
        <p role="alert" className="mt-3 text-base text-shortfall">
          {actionError.message}
        </p>
      )}
    </section>
  );
}

function ApplicationsList({
  apps,
  base,
  current,
  className,
}: {
  apps?: Application[];
  base: string;
  current: number | null;
  className?: string;
}) {
  const { t, lang, locale } = useI18n();
  const el = lang === "el";
  return (
    <aside aria-labelledby="apps-title" className={cn("min-w-0", className)}>
      <h2 id="apps-title" className="text-lg font-semibold text-ink">
        {t("loans.list.title")}
      </h2>
      {!apps ? (
        <Skeleton className="mt-3 h-24" />
      ) : apps.length === 0 ? (
        <p className="mt-2 text-base text-muted-foreground">{t("loans.list.empty")}</p>
      ) : (
        <ul className="mt-3 space-y-2">
          {apps.map((a) => (
            <li key={a.id}>
              <Link
                href={`${base}?application=${a.id}`}
                aria-current={a.id === current ? "page" : undefined}
                className={cn(
                  "flex items-start gap-3 rounded-xl bg-card p-3 ring-1 ring-foreground/10 hover:bg-muted focus-visible:outline-2 focus-visible:outline-verdigris",
                  a.id === current && "ring-2 ring-verdigris",
                )}
              >
                <FileText aria-hidden className="mt-0.5 size-5 shrink-0 text-muted-foreground" />
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold text-ink">
                    {a.purpose} · {formatMoney(a.amount_cents, locale)}
                  </span>
                  <span className="block text-sm text-muted-foreground">{el ? a.status_el : a.status_en}</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}
