"use client";

import { Landmark } from "lucide-react";
import { useEffect, useState } from "react";

import { useMoney } from "@/components/personal/ui";
import { useI18n } from "@/lib/i18n";
import { type LoanQuote, inventoryApi, tr } from "@/lib/inventory-api";

import { bigBtn } from "./parts";

/** The Bank of Cyprus smart-loan quote (POST /loans/quote), then consent and send for pre-approval
 * (POST /loans/applications). Nothing is shared until the owner ticks the box and taps Send. */
export function LoanPanel({
  path,
  body,
  onClose,
  onSent,
}: {
  path: string;
  body: Record<string, unknown>;
  onClose: () => void;
  onSent: () => void;
}) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const [quote, setQuote] = useState<LoanQuote | null>(null);
  const [error, setError] = useState("");
  const [consent, setConsent] = useState(false);
  const [state, setState] = useState<"idle" | "busy" | "sent">("idle");

  useEffect(() => {
    let live = true;
    inventoryApi
      .quote(path, body)
      .then((q) => live && setQuote(q))
      .catch((e: Error) => live && setError(e.message));
    return () => {
      live = false;
    };
    // The quote is made once when the panel opens.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const option = quote?.options.find((o) => o.id === quote.recommended_option_id) ?? quote?.options[0];
  const send = async () => {
    if (!quote || !option) return;
    setState("busy");
    try {
      await inventoryApi.apply(quote.id, option.id, lang);
      setState("sent");
      onSent();
    } catch (e) {
      setError((e as Error).message);
      setState("idle");
    }
  };

  return (
    <section aria-label={t("inv.loan.title")} className="flex flex-col gap-3 rounded-xl border border-border bg-limestone p-4">
      <p className="inline-flex items-center gap-2 text-sm font-semibold text-ink">
        <Landmark aria-hidden className="size-4" />
        {t("inv.loan.title")}
      </p>
      {error && (
        <p role="alert" className="text-sm text-shortfall">
          {error}
        </p>
      )}
      {!quote && !error && <p className="text-sm text-muted-foreground">…</p>}
      {quote && option && (
        <>
          <p className="text-base text-ink">{tr(quote.affordability.headline_en, quote.affordability.headline_el, lang)}</p>
          <p className="text-base font-semibold text-ink">
            {t("inv.loan.option", {
              product: lang === "el" ? option.product_el : option.product_en,
              monthly: money(option.monthly_cents),
              months: option.term_months,
            })}
          </p>
          <p className="text-sm text-ink">
            {t("inv.loan.grade", { grade: quote.risk.grade })}: {tr(quote.risk.headline_en, quote.risk.headline_el, lang)}
          </p>
          {state === "sent" ? (
            <p role="status" className="text-sm font-semibold text-verdigris-deep">
              {t("inv.loan.sent")}
            </p>
          ) : quote.risk.submittable ? (
            <>
              <div>
                <p className="text-sm font-semibold text-ink">{t("inv.loan.shared")}</p>
                <ul className="mt-1 list-disc pl-5 text-sm text-ink">
                  {(lang === "el" ? quote.shared.el : quote.shared.en).map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ul>
              </div>
              <label className="flex min-h-11 items-start gap-3 text-sm text-ink">
                <input type="checkbox" className="mt-1 size-5" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
                {t("inv.loan.consent")}
              </label>
              <div className="flex flex-wrap gap-2">
                <button type="button" className={bigBtn.primary} disabled={!consent || state === "busy"} onClick={send}>
                  {t("inv.loan.send")}
                </button>
                <button type="button" className={bigBtn.secondary} onClick={onClose}>
                  {t("inv.loan.close")}
                </button>
              </div>
            </>
          ) : (
            <>
              <p className="text-sm text-ink">{t("inv.loan.notSubmittable")}</p>
              <ul className="list-disc pl-5 text-sm text-ink">
                {(lang === "el" ? quote.risk.improve_el : quote.risk.improve_en).map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ul>
              <button type="button" className={bigBtn.secondary} onClick={onClose}>
                {t("inv.loan.close")}
              </button>
            </>
          )}
          <p className="text-xs text-muted-foreground">
            {t("inv.opt.loanIndicative")} ({(option.apr * 100).toLocaleString(locale, { maximumFractionDigits: 1 })}%)
          </p>
        </>
      )}
    </section>
  );
}
