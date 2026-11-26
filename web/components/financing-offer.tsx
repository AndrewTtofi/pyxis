"use client";

import { Button } from "@/components/ui/button";
import type { Proposal } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";

/** The slide that wins over the bank: a just-in-time BoC loan, one tap away. */
export function FinancingOffer({ offer, busy, onApply }: { offer: Proposal; busy: boolean; onApply: () => void }) {
  const { t, lang, locale } = useI18n();
  const p = offer.payload;
  const approved = offer.status === "executed";

  return (
    <section
      aria-labelledby="financing-title"
      className="relative overflow-hidden rounded-lg bg-ink px-5 py-6 text-white sm:px-8 sm:py-7"
    >
      <div className="relative flex flex-wrap items-end justify-between gap-6">
        <div className="min-w-0 max-w-2xl">
          <p className="text-sm font-medium text-[#9fd4cb]">{t("financing.eyebrow")}</p>
          <h2 id="financing-title" className="mt-1 text-2xl leading-snug font-bold sm:text-3xl">
            {approved
              ? t("financing.approved", {
                  amount: formatMoney(Number(offer.result.amount_cents ?? p.amount_cents), locale),
                  date: formatDate(String(offer.result.payout_date ?? p.payout_date), locale, "long"),
                })
              : lang === "el"
                ? offer.title_el
                : offer.title}
          </h2>
          {!approved && (
            <p className="mt-2 text-base leading-relaxed text-white/80">{lang === "el" ? offer.rationale_el : offer.rationale}</p>
          )}
          <p className="mt-3 text-sm text-white/70">
            {approved
              ? t("financing.ref", { ref: String(offer.result.application_ref ?? "") })
              : t("financing.terms", {
                  months: String(p.term_months),
                  apr: (Number(p.apr) * 100).toLocaleString(locale, { maximumFractionDigits: 1 }),
                  monthly: formatMoney(Number(p.monthly_cents), locale),
                })}
          </p>
          <p className="mt-1 text-xs text-white/50">{t("financing.demoNote")}</p>
        </div>
        {!approved && (
          <Button
            size="lg"
            onClick={onApply}
            disabled={busy}
            className="h-12 shrink-0 bg-white px-6 text-base text-ink hover:bg-white/90"
          >
            {busy ? t("financing.applying") : t("financing.apply")}
          </Button>
        )}
      </div>
    </section>
  );
}
