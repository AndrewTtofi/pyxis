"use client";

import { Landmark, Loader2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { btn, useMoney } from "@/components/personal/ui";
import { api, ApiError } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

// Minimal mirror of the smart-loans API (api/app/routers/loans.py, docs/smart-loans-and-partner-apis.md §1).
type LoanOption = {
  id: string;
  product_en: string;
  product_el: string;
  term_months: number;
  apr: number;
  monthly_cents: number;
  total_interest_cents: number;
  risk: { grade: string; submittable: boolean };
};
type Quote = {
  id: number;
  options: LoanOption[];
  recommended_option_id: string;
  risk: { grade: string; submittable: boolean; headline_en: string; headline_el: string };
  shared: { en: string[]; el: string[]; not_shared_en: string; not_shared_el: string };
};
export type LoanApplication = {
  id: number;
  ref: string;
  status: string;
  decision: { decision: "preapproved" | "conditional" | "declined"; amount_cents: number; term_months: number; apr: number; reason: string; reason_el?: string } | null;
  can_accept: boolean;
};

type State =
  | { step: "idle" }
  | { step: "quoting" }
  | { step: "unavailable" }
  | { step: "quote"; quote: Quote; option: string }
  | { step: "waiting"; app: LoanApplication }
  | { step: "decided"; app: LoanApplication };

const POLL_MS = 1500;

/** "Finance with Bank of Cyprus": quote -> option -> consent -> pre-approval, inline. When the
 * smart-loans API isn't there, the button is disabled with a note. */
export function LoanFlow({
  workspace,
  purpose,
  amountCents,
  merchant,
  offerId,
  label,
  renderApproved,
  autoStart = false,
  className,
}: {
  workspace: "business" | "personal";
  purpose: string;
  amountCents: number;
  merchant?: string;
  offerId?: string;
  label?: string;
  /** What to offer once pre-approved (e.g. "Pay with this loan"). */
  renderApproved?: (app: LoanApplication) => React.ReactNode;
  /** Ask for the quote straight away (the customer already tapped "Spread the cost"). */
  autoStart?: boolean;
  className?: string;
}) {
  const { t, lang } = useI18n();
  const money = useMoney();
  const el = lang === "el";
  const [state, setState] = useState<State>({ step: "idle" });
  const [error, setError] = useState("");

  const waitingId = state.step === "waiting" ? state.app.id : null;
  useEffect(() => {
    if (waitingId === null) return;
    const timer = window.setInterval(async () => {
      try {
        const app = await api.get<LoanApplication>(`/loans/applications/${waitingId}`);
        if (app.status !== "submitted" && app.status !== "in_review") setState({ step: "decided", app });
      } catch {
        /* keep waiting */
      }
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [waitingId]);

  const started = useRef(false);
  useEffect(() => {
    if (!autoStart || started.current) return;
    started.current = true;
    void quote();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once, when opened
  }, [autoStart]);

  async function quote() {
    setError("");
    setState({ step: "quoting" });
    try {
      const q = await api.post<Quote>("/loans/quote", { workspace, purpose, amount_cents: amountCents, merchant, offer_id: offerId });
      setState({ step: "quote", quote: q, option: q.recommended_option_id || q.options[0]?.id });
    } catch (e) {
      if (e instanceof ApiError && (e.status === 404 || e.status === 405)) setState({ step: "unavailable" });
      else {
        setError((e as Error).message);
        setState({ step: "idle" });
      }
    }
  }

  const send = async (q: Quote, option: string) => {
    setError("");
    try {
      const app = await api.post<LoanApplication>("/loans/applications", { workspace, quote_id: q.id, option_id: option, consent: true, lang });
      setState({ step: "waiting", app });
    } catch (e) {
      setError((e as Error).message);
    }
  };

  if (state.step === "unavailable") {
    return (
      <div className={cn("flex flex-wrap items-center gap-2", className)}>
        <button type="button" className={btn.secondary} disabled>
          <Landmark aria-hidden className="size-4" />
          {label ?? t("loan.cta")}
        </button>
        <p className="text-sm text-muted-foreground">{t("loan.unavailable")}</p>
      </div>
    );
  }

  if (state.step === "idle" || state.step === "quoting") {
    return (
      <div className={className}>
        <button type="button" className={btn.secondary} onClick={() => void quote()} disabled={state.step === "quoting"}>
          {state.step === "quoting" ? <Loader2 aria-hidden className="size-4 animate-spin" /> : <Landmark aria-hidden className="size-4" />}
          {state.step === "quoting" ? t("loan.quoting") : (label ?? t("loan.cta"))}
        </button>
        {error && (
          <p role="alert" className="mt-2 text-sm text-shortfall">
            {t("opps.failed", { reason: error })}
          </p>
        )}
      </div>
    );
  }

  if (state.step === "quote") {
    const { quote: q, option } = state;
    const chosen = q.options.find((o) => o.id === option);
    const submittable = q.risk.submittable && (chosen?.risk.submittable ?? true);
    return (
      <div className={cn("rounded-xl border border-border bg-limestone p-3", className)} data-testid="loan-quote">
        <p className="text-sm font-semibold text-ink">{t("loan.options")}</p>
        <fieldset className="mt-2 grid gap-2">
          <legend className="sr-only">{t("loan.options")}</legend>
          {q.options.map((o) => (
            <label key={o.id} className="flex cursor-pointer items-start gap-2 rounded-lg bg-card p-2 text-sm">
              <input type="radio" name={`loan-${q.id}`} className="mt-1" checked={option === o.id} onChange={() => setState({ ...state, option: o.id })} />
              <span className="min-w-0">
                <span className="block font-medium text-ink">{el ? o.product_el : o.product_en}</span>
                <span className="block text-muted-foreground tabular-nums">
                  {t("loan.option", { term: o.term_months, monthly: money(o.monthly_cents), apr: o.apr.toLocaleString(el ? "el-GR" : "en-GB") })} ·{" "}
                  {t("loan.interest", { interest: money(o.total_interest_cents) })}
                </span>
              </span>
            </label>
          ))}
        </fieldset>
        <p className="mt-2 text-sm text-ink/80">
          {t("loan.risk", { grade: q.risk.grade })}: {el ? q.risk.headline_el : q.risk.headline_en}
        </p>
        {submittable ? (
          <>
            <p className="mt-3 text-sm font-medium text-ink">{t("loan.consentTitle")}</p>
            <ul className="mt-1 list-disc pl-5 text-sm text-ink/80">
              {(el ? q.shared.el : q.shared.en).map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
            <p className="mt-1 text-xs text-muted-foreground">{el ? q.shared.not_shared_el : q.shared.not_shared_en}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button type="button" className={btn.primary} onClick={() => void send(q, option)}>
                {t("loan.send")}
              </button>
              <button type="button" className={btn.ghost} onClick={() => setState({ step: "idle" })}>
                {t("loan.cancel")}
              </button>
            </div>
          </>
        ) : (
          <p className="mt-2 text-sm text-shortfall">{t("loan.notSubmittable", { grade: q.risk.grade })}</p>
        )}
        {error && (
          <p role="alert" className="mt-2 text-sm text-shortfall">
            {t("opps.failed", { reason: error })}
          </p>
        )}
      </div>
    );
  }

  if (state.step === "waiting") {
    return (
      <p role="status" className={cn("inline-flex items-center gap-2 text-sm text-ink", className)}>
        <Loader2 aria-hidden className="size-4 animate-spin" />
        {t("loan.waiting", { ref: state.app.ref })}
      </p>
    );
  }

  const d = state.app.decision;
  const ok = d && d.decision !== "declined";
  return (
    <div className={className} data-testid="loan-decision">
      <p role="status" className={cn("text-sm font-medium", ok ? "text-verdigris-deep" : "text-shortfall")}>
        {ok && d
          ? t("loan.preapproved", { amount: money(d.amount_cents), apr: d.apr.toLocaleString(el ? "el-GR" : "en-GB"), term: d.term_months })
          : t("loan.declined", { reason: (el ? d?.reason_el : d?.reason) ?? "" })}
      </p>
      {ok && renderApproved?.(state.app)}
    </div>
  );
}
