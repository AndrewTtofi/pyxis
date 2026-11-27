"use client";

import { LenderPackLink } from "@/components/financing/lender-pack-link";
import { BANKING_LOANS_PATH, type LoanFacts } from "@/lib/banking-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

/** B7: existing Bank of Cyprus loans, read from the loan accounts; plus the lender pack (B9). */
export function ExistingLoans() {
  const { t, locale } = useI18n();
  const { data } = useApi<LoanFacts[]>(BANKING_LOANS_PATH);
  if (!data) return null;
  const unknown = t("banking.loans.unknown");
  return (
    <section className="min-w-0 rounded-lg border border-border bg-card p-4 sm:p-5">
      <h2 className="text-lg font-semibold text-ink">{t("banking.loans.title")}</h2>
      <p className="text-sm text-muted-foreground">{t("banking.loans.subtitle")}</p>
      {data.length === 0 ? (
        <p className="mt-3 text-sm text-ink">{t("banking.loans.none")}</p>
      ) : (
        <ul className="mt-3 space-y-3">
          {data.map((l) => (
            <li key={l.account_id} className="rounded-md bg-muted/50 p-3">
              <p className="text-sm font-semibold text-ink">
                {l.name} <span className="font-normal text-muted-foreground">· {l.account_id}</span>
              </p>
              <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-5">
                <Fact label={t("banking.loans.balance")} value={l.balance_cents !== null ? formatMoney(l.balance_cents, locale) : unknown} />
                <Fact label={t("banking.loans.rate")} value={l.interest_rate_pct !== null ? `${l.interest_rate_pct}%` : unknown} />
                <Fact label={t("banking.loans.next")} value={l.next_payment_date ? formatDate(l.next_payment_date, locale) : unknown} />
                <Fact label={t("banking.loans.left")} value={l.remaining_installments !== null ? String(l.remaining_installments) : unknown} />
                <Fact label={t("banking.loans.maturity")} value={l.maturity_date ? formatDate(l.maturity_date, locale, "long") : unknown} />
              </dl>
            </li>
          ))}
        </ul>
      )}
      <div className="mt-4 border-t border-border pt-3">
        <LenderPackLink withNote />
      </div>
    </section>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="font-medium text-ink tabular-nums">{value}</dd>
    </div>
  );
}
