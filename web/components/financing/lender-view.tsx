"use client";

import { Section } from "@/components/section";
import type { LenderView as Lender } from "@/lib/financing-api";
import { formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** What a lender looks at (with the owner's consent). An explanation, not a credit decision. */
export function LenderView({ lender, noGap }: { lender: Lender; noGap: boolean }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  const max = Math.max(...lender.months.map((m) => m.card_cents), 1);
  const monthName = (m: string) => new Intl.DateTimeFormat(locale, { month: "long", year: "numeric" }).format(new Date(`${m}-15T12:00:00`));
  const pct = (v: number) => Math.round(v * 100);

  const facts: { label: string; text: string; tone: "good" | "watch" }[] = [
    {
      label: t("financing.lender.steady"),
      text: t("financing.lender.steadyText", { share: pct(lender.lowest_month_share), days: pct(lender.card_days_share) }),
      tone: lender.lowest_month_share >= 0.8 ? "good" : "watch",
    },
    {
      label: t("financing.lender.regular"),
      text: t("financing.lender.regularText", { paid: lender.regular_months_paid, months: lender.months.length }),
      tone: lender.regular_months_paid >= lender.months.length ? "good" : "watch",
    },
    {
      label: t("financing.lender.vat"),
      text:
        lender.vat_returns_due > 0
          ? t("financing.lender.vatText", { paid: lender.vat_returns_paid, due: lender.vat_returns_due })
          : t("financing.lender.vatNone"),
      tone: lender.vat_returns_paid >= lender.vat_returns_due ? "good" : "watch",
    },
    {
      label: t("financing.lender.debt"),
      text: lender.existing_loan_repayments ? t("financing.lender.debtSome") : t("financing.lender.debtNone"),
      tone: lender.existing_loan_repayments ? "watch" : "good",
    },
    {
      label: t("financing.lender.customers"),
      text: t(lender.overdue_count > 0 ? "financing.lender.customersText" : "financing.lender.customersOnTime", {
        late: lender.avg_days_late,
        count: lender.overdue_count,
        amount: money(lender.overdue_cents),
      }),
      tone: lender.avg_days_late > 14 || lender.overdue_count > 0 ? "watch" : "good",
    },
  ];

  return (
    <Section title={t("financing.lender.title")} subtitle={t("financing.lender.subtitle")}>
      <div className="grid min-w-0 gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <div className="min-w-0 rounded-xl bg-card p-4 ring-1 ring-foreground/10 sm:p-5">
          <h3 className="text-base font-semibold text-ink">{t("financing.lender.sales")}</h3>
          <p className="text-sm text-muted-foreground">{t("financing.lender.avg", { amount: money(lender.avg_monthly_card_cents) })}</p>
          <ul className="mt-4 space-y-2">
            {lender.months.map((m) => (
              <li key={m.month} className="grid grid-cols-[6.5rem_minmax(0,1fr)] items-center gap-3 text-sm sm:grid-cols-[7.5rem_minmax(0,1fr)]">
                <span className="truncate text-ink capitalize">{monthName(m.month)}</span>
                <span className="flex min-w-0 items-center gap-2">
                  <span className="h-3 rounded-sm bg-ink/80" style={{ width: `${Math.max(4, (m.card_cents / max) * 70)}%` }} aria-hidden="true" />
                  <span className="shrink-0 font-medium text-ink tabular-nums">{money(m.card_cents)}</span>
                </span>
              </li>
            ))}
          </ul>
          {noGap && lender.indicative_limit_cents > 0 && (
            <p className="mt-4 rounded-lg bg-muted/60 px-3 py-2 text-sm text-ink">
              {t("financing.lender.limit", { amount: money(lender.indicative_limit_cents) })}
            </p>
          )}
        </div>
        <ul className="grid min-w-0 gap-3">
          {facts.map((f) => (
            <li key={f.label} className="min-w-0 rounded-xl bg-card px-4 py-3 ring-1 ring-foreground/10">
              <p className="flex flex-wrap items-center gap-2 text-sm font-semibold text-ink">
                {f.label}
                <span
                  className={cn(
                    "rounded-md px-2 py-0.5 text-xs font-medium",
                    f.tone === "good" ? "bg-verdigris/10 text-verdigris-deep" : "bg-carob-soft text-carob-deep",
                  )}
                >
                  {f.tone === "good" ? t("financing.lender.helps") : t("financing.lender.asks")}
                </span>
              </p>
              <p className="mt-1 text-sm text-muted-foreground">{f.text}</p>
            </li>
          ))}
        </ul>
      </div>
      <p className="mt-3 text-sm text-muted-foreground">{t("financing.lender.note")}</p>
    </Section>
  );
}
