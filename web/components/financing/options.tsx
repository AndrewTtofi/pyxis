"use client";

import { useId, useState } from "react";

import { Section } from "@/components/section";
import { MobileDisclosure } from "@/components/ui/mobile-disclosure";
import { annuity, type FinancingOption, formatRate } from "@/lib/financing-api";
import { formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { cn } from "@/lib/utils";

const NAMES: Record<FinancingOption["id"], keyof Messages> = {
  loan: "financing.opt.loan",
  overdraft: "financing.opt.overdraft",
  invoice: "financing.opt.invoice",
};
const PROS: Record<FinancingOption["id"], (keyof Messages)[]> = {
  loan: ["financing.opt.loan.pro1", "financing.opt.loan.pro2"],
  overdraft: ["financing.opt.overdraft.pro1", "financing.opt.overdraft.pro2"],
  invoice: ["financing.opt.invoice.pro1", "financing.opt.invoice.pro2"],
};
const CONS: Record<FinancingOption["id"], (keyof Messages)[]> = {
  loan: ["financing.opt.loan.con1", "financing.opt.loan.con2"],
  overdraft: ["financing.opt.overdraft.con1", "financing.opt.overdraft.con2"],
  invoice: ["financing.opt.invoice.con1", "financing.opt.invoice.con2"],
};

/** Indicative Bank of Cyprus SME products, sized to this gap. Illustrations, not offers. */
export function Options({
  options,
  gapCents,
  defaultAmount,
  covered,
}: {
  options: FinancingOption[];
  gapCents: number;
  defaultAmount: number;
  covered: boolean;
}) {
  const { t } = useI18n();
  return (
    <Section title={t("financing.opt.title")} subtitle={covered ? t("financing.opt.subtitleCovered") : gapCents > 0 ? t("financing.opt.subtitle") : t("financing.opt.subtitleNoGap")}>
      <ul className="grid min-w-0 gap-4 lg:grid-cols-3">
        {options.map((o) => (
          <OptionCard key={o.id} o={o} gapCents={gapCents} />
        ))}
      </ul>
      <p className="mt-3 text-sm text-muted-foreground">{t("financing.opt.disclaimer")}</p>
      <Calculator defaultAmount={defaultAmount} apr={options.find((o) => o.id === "loan")?.apr ?? 0.069} />
    </Section>
  );
}

function OptionCard({ o, gapCents }: { o: FinancingOption; gapCents: number }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  const sized = gapCents > 0;
  const apr = formatRate(o.apr, locale);

  let how: string;
  let cost: string | null = null;
  if (o.id === "loan") {
    how = sized
      ? t("financing.opt.loan.how", { amount: money(o.amount_cents), months: o.months ?? 12, monthly: money(o.monthly_cents ?? 0) })
      : t("financing.opt.loan.generic", { apr });
    if (sized) cost = t("financing.opt.loan.cost", { amount: money(o.cost_cents), apr });
  } else if (o.id === "overdraft") {
    how = sized
      ? t("financing.opt.overdraft.how", { amount: money(o.amount_cents), days: o.days_used ?? 0 })
      : t("financing.opt.overdraft.generic", { apr });
    if (sized)
      cost = t("financing.opt.overdraft.cost", {
        amount: money(o.cost_cents),
        fee: money(o.fee_cents ?? 0),
        interest: money(o.cost_cents - (o.fee_cents ?? 0)),
        apr,
      });
  } else if (!o.invoice_count) {
    how = t("financing.opt.invoice.none");
  } else {
    how = t(o.invoice_count === 1 ? "financing.opt.invoice.howOne" : "financing.opt.invoice.howMany", {
      amount: money(o.amount_cents),
      count: o.invoice_count,
      total: money(o.invoice_total_cents ?? 0),
    });
    cost = t("financing.opt.invoice.cost", { amount: money(o.cost_cents), days: o.days ?? 45 });
  }

  let fit: { text: string; ok: boolean } | null = null;
  if (sized) {
    if (o.covers_gap) fit = { text: t("financing.opt.closes"), ok: true };
    else if (o.id === "invoice" && (o.chased_count ?? 0) > 0) fit = { text: t("financing.opt.alreadyCounted"), ok: false };
    else if (o.id === "invoice" && o.invoice_count) fit = { text: t("financing.opt.partial", { amount: money(o.amount_cents) }), ok: false };
  }

  return (
    <li className="flex min-w-0 flex-col rounded-xl bg-card p-4 ring-1 ring-foreground/10 sm:p-5">
      <h3 className="text-base font-semibold text-ink">{t(NAMES[o.id])}</h3>
      {fit && (
        <p
          className={cn(
            "mt-2 self-start rounded-md px-2 py-1 text-xs font-medium",
            fit.ok ? "bg-verdigris/10 text-verdigris-deep" : "bg-carob-soft text-carob-deep",
          )}
        >
          {fit.text}
        </p>
      )}
      <p className="mt-2 text-sm text-ink">{how}</p>
      {cost && <p className="mt-2 text-sm font-medium text-ink">{cost}</p>}
      <MobileDisclosure summary={t("financing.opt.prosCons")} className="mt-3">
      <div className="mt-1 grid gap-3 text-sm sm:mt-0">
        <div>
          <p className="font-medium text-ink">{t("financing.opt.good")}</p>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-muted-foreground">
            {PROS[o.id].map((k) => (
              <li key={k}>{t(k)}</li>
            ))}
          </ul>
        </div>
        <div>
          <p className="font-medium text-ink">{t("financing.opt.watch")}</p>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-muted-foreground">
            {CONS[o.id].map((k) => (
              <li key={k}>{t(k)}</li>
            ))}
          </ul>
        </div>
      </div>
      </MobileDisclosure>
    </li>
  );
}

const TERMS = [3, 6, 12, 18, 24, 36];

function Calculator({ defaultAmount, apr }: { defaultAmount: number; apr: number }) {
  const { t, locale } = useI18n();
  const id = useId();
  const [euros, setEuros] = useState(String(Math.round(defaultAmount / 100)));
  const [months, setMonths] = useState(12);
  const amount = Math.max(0, Math.min(1_000_000, Number(euros.replace(/[^\d]/g, "")) || 0)) * 100;
  const r = annuity(amount, apr, months);
  const money = (c: number) => formatMoney(c, locale);

  return (
    <div className="mt-6 min-w-0 rounded-xl bg-card p-4 ring-1 ring-foreground/10 sm:p-5">
      <h3 className="text-base font-semibold text-ink">{t("financing.calc.title")}</h3>
      <p className="text-sm text-muted-foreground">{t("financing.calc.subtitle", { apr: formatRate(apr, locale) })}</p>
      <div className="mt-4 grid min-w-0 gap-4 sm:grid-cols-2 lg:grid-cols-[minmax(0,14rem)_minmax(0,14rem)_minmax(0,1fr)] lg:items-end">
        <div className="min-w-0">
          <label htmlFor={`${id}-amount`} className="text-sm font-medium text-ink">
            {t("financing.calc.amount")}
          </label>
          <div className="mt-1 flex min-w-0 items-center rounded-md border border-input bg-background focus-within:ring-2 focus-within:ring-verdigris">
            <span className="pl-3 text-muted-foreground" aria-hidden="true">
              €
            </span>
            <input
              id={`${id}-amount`}
              inputMode="numeric"
              value={euros}
              onChange={(e) => setEuros(e.target.value)}
              className="h-10 w-full min-w-0 bg-transparent px-2 text-ink tabular-nums outline-none"
            />
          </div>
        </div>
        <div className="min-w-0">
          <label htmlFor={`${id}-months`} className="text-sm font-medium text-ink">
            {t("financing.calc.months")}
          </label>
          <select
            id={`${id}-months`}
            value={months}
            onChange={(e) => setMonths(Number(e.target.value))}
            className="mt-1 h-10 w-full min-w-0 rounded-md border border-input bg-background px-2 text-ink focus-visible:outline-2 focus-visible:outline-verdigris"
          >
            {TERMS.map((m) => (
              <option key={m} value={m}>
                {t("financing.months", { count: m })}
              </option>
            ))}
          </select>
        </div>
        <dl aria-live="polite" className="grid min-w-0 grid-cols-3 gap-3 sm:col-span-2 lg:col-span-1">
          <div className="min-w-0">
            <dt className="text-sm text-muted-foreground">{t("financing.calc.monthly")}</dt>
            <dd className="text-lg font-semibold text-ink tabular-nums">{money(r.monthly)}</dd>
          </div>
          <div className="min-w-0">
            <dt className="text-sm text-muted-foreground">{t("financing.calc.interest")}</dt>
            <dd className="text-lg font-semibold text-ink tabular-nums">{money(r.interest)}</dd>
          </div>
          <div className="min-w-0">
            <dt className="text-sm text-muted-foreground">{t("financing.calc.total")}</dt>
            <dd className="text-lg font-semibold text-ink tabular-nums">{money(r.total)}</dd>
          </div>
        </dl>
      </div>
    </div>
  );
}
