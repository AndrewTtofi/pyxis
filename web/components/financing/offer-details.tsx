"use client";

import Link from "next/link";

import { EffectChart } from "@/components/financing/effect-chart";
import { Section } from "@/components/section";
import { MoreDetails } from "@/components/ui/decision";
import { Paginated } from "@/components/ui/paginated";
import { type FinancingOffer, type FinancingSituation, formatRate } from "@/lib/financing-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** The offer (or the active loan) in full: terms, effect on the forecast, repayment schedule. */
export function OfferDetails({ offer, today }: { offer: FinancingOffer; today: string }) {
  const { t, locale } = useI18n();
  const money = (c: number, precise = false) => formatMoney(c, locale, { precise });
  const active = offer.status === "executed";
  const next = offer.next_repayment;

  return (
    <Section
      title={active ? t("financing.offer.activeTitle") : t("financing.offer.title")}
      subtitle={active ? t("financing.offer.activeSubtitle", { ref: offer.application_ref ?? "" }) : t("financing.offer.subtitle")}
    >
      {offer.status === "rejected" && (
        <p className="mb-4 rounded-lg border border-border bg-card px-4 py-3 text-sm text-ink">{t("financing.offer.rejected")}</p>
      )}
      {offer.status === "failed" && (
        <p role="alert" className="mb-4 rounded-lg border border-shortfall/30 bg-shortfall-soft px-4 py-3 text-sm text-ink">
          {t("financing.offer.failed")}
        </p>
      )}

      <div className="min-w-0 rounded-xl bg-card p-4 ring-1 ring-foreground/10 sm:p-5">
          <dl className="grid grid-cols-2 gap-x-4 gap-y-4">
            <Term label={t("financing.offer.amount")} value={money(offer.amount_cents)} strong />
            <Term
              label={active ? t("financing.offer.paidOut") : t("financing.offer.payout")}
              value={formatDate(offer.payout_date, locale, "long")}
            />
            <Term label={t("financing.offer.monthly")} value={money(offer.monthly_cents, true)} />
            <Term label={t("financing.offer.term")} value={t("financing.months", { count: offer.term_months })} />
          </dl>
          {active && (
            <div className="mt-5 rounded-lg bg-muted/60 px-4 py-3">
              <p className="text-sm font-medium text-ink">
                {next
                  ? t("financing.offer.next", { amount: money(next.payment_cents, true), date: formatDate(next.date, locale, "long") })
                  : t("financing.offer.repaid")}
              </p>
              <p className="mt-1 text-sm text-muted-foreground">
                {t("financing.offer.outstanding", { amount: money(offer.outstanding_cents), paid: money(offer.paid_cents) })}
              </p>
            </div>
          )}
          <p className="mt-4 text-sm text-muted-foreground">{t("financing.offer.sizing", { gap: money(offer.gap_cents) })}</p>
      </div>

      <MoreDetails summary={t("financing.offer.more")} className="mt-4">
        <div className="grid min-w-0 gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <div className="min-w-0 rounded-xl bg-card p-4 ring-1 ring-foreground/10 sm:p-5">
            <dl className="grid grid-cols-2 gap-x-4 gap-y-4">
              <Term label={t("financing.offer.rate")} value={t("financing.aprValue", { apr: formatRate(offer.apr, locale) })} />
              <Term label={t("financing.offer.cost")} value={money(offer.total_interest_cents, true)} />
              <Term label={t("financing.offer.totalRepay")} value={money(offer.total_repayable_cents, true)} className="col-span-2" />
            </dl>
          </div>
        <div className="min-w-0 rounded-xl bg-card p-4 ring-1 ring-foreground/10 sm:p-5">
          <h3 className="text-base font-semibold text-ink">{t("financing.effect.title")}</h3>
          <dl className="mt-3 grid grid-cols-2 gap-4">
            <div className="min-w-0">
              <dt className="text-sm text-muted-foreground">{t("financing.effect.lowestWithout")}</dt>
              <dd className={cn("text-xl font-semibold tabular-nums", offer.lowest_without_cents < 0 ? "text-shortfall" : "text-ink")}>
                {money(offer.lowest_without_cents)}
              </dd>
              <dd className="text-xs text-muted-foreground">{formatDate(offer.lowest_without_date, locale, "long")}</dd>
            </div>
            <div className="min-w-0">
              <dt className="text-sm text-muted-foreground">{t("financing.effect.lowestWith")}</dt>
              <dd className={cn("text-xl font-semibold tabular-nums", offer.lowest_with_cents < 0 ? "text-shortfall" : "text-verdigris-deep")}>
                {money(offer.lowest_with_cents)}
              </dd>
              <dd className="text-xs text-muted-foreground">{formatDate(offer.lowest_with_date, locale, "long")}</dd>
            </div>
          </dl>
          <div className="mt-4">
            <EffectChart path={offer.path} payoutDate={offer.payout_date} />
          </div>
          <p className="mt-3 text-sm text-muted-foreground">
            {offer.repayments_in_forecast
              ? t("financing.effect.repaymentsIncluded")
              : offer.repayments_in_horizon_cents > 0
                ? t("financing.effect.repaymentsMissing", { amount: money(offer.repayments_in_horizon_cents) })
                : t("financing.effect.repaymentsLater", {
                    date: formatDate(offer.schedule[0]?.date ?? offer.payout_date, locale, "long"),
                  })}{" "}
            <Link
              href="/cashflow"
              className="inline-flex min-h-11 items-center rounded-sm font-medium text-verdigris-deep underline underline-offset-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
            >
              {t("financing.effect.seeCashflow")}
            </Link>
          </p>
        </div>
        </div>
        <ScheduleTable offer={offer} today={today} />
      </MoreDetails>
    </Section>
  );
}

function Term({ label, value, strong, className }: { label: string; value: string; strong?: boolean; className?: string }) {
  return (
    <div className={cn("min-w-0", className)}>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className={cn("font-semibold text-ink tabular-nums", strong ? "text-2xl" : "text-lg")}>{value}</dd>
    </div>
  );
}

function ScheduleTable({ offer, today }: { offer: FinancingOffer; today: string }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale, { precise: true });
  const active = offer.status === "executed";
  const nextN = offer.next_repayment?.n;
  return (
    <div className="mt-6 min-w-0">
      <h3 className="text-base font-semibold text-ink">{t("financing.schedule.title")}</h3>
      <p className="text-sm text-muted-foreground">{t("financing.schedule.subtitle")}</p>
      <Paginated items={offer.schedule} pageSize={6} className="mt-3">
        {(page) => (
      <div
        className="overflow-x-auto rounded-xl bg-card ring-1 ring-foreground/10"
        tabIndex={0}
        role="region"
        aria-label={t("financing.schedule.title")}
      >
        <table className="w-full min-w-[34rem] text-sm">
          <caption className="sr-only">{t("financing.schedule.caption")}</caption>
          <thead>
            <tr className="border-b border-border text-left text-muted-foreground">
              <th scope="col" className="px-3 py-2 font-medium">
                {t("financing.schedule.month")}
              </th>
              <th scope="col" className="px-3 py-2 font-medium">
                {t("financing.schedule.date")}
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                {t("financing.schedule.payment")}
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                {t("financing.schedule.principal")}
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                {t("financing.schedule.interest")}
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                {t("financing.schedule.balance")}
              </th>
            </tr>
          </thead>
          <tbody>
            {page.map((r) => {
              const isNext = active && r.n === nextN;
              const done = active && r.date <= today;
              return (
                <tr key={r.n} className={cn("border-b border-border last:border-0", isNext && "bg-verdigris/10", done && "text-muted-foreground")}>
                  <td className="px-3 py-2 tabular-nums">
                    {r.n}
                    {isNext && <span className="ml-2 text-xs font-medium text-verdigris-deep">{t("financing.schedule.next")}</span>}
                  </td>
                  <td className="px-3 py-2 whitespace-nowrap">{formatDate(r.date, locale, "long")}</td>
                  <td className="px-3 py-2 text-right font-medium tabular-nums">{money(r.payment_cents)}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{money(r.principal_cents)}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{money(r.interest_cents)}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{money(r.balance_cents)}</td>
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <tr className="border-t border-border font-semibold text-ink">
              <th scope="row" colSpan={2} className="px-3 py-2 text-left">
                {t("financing.schedule.total")}
              </th>
              <td className="px-3 py-2 text-right tabular-nums">{money(offer.total_repayable_cents)}</td>
              <td className="px-3 py-2 text-right tabular-nums">{money(offer.amount_cents)}</td>
              <td className="px-3 py-2 text-right tabular-nums">{money(offer.total_interest_cents)}</td>
              <td className="px-3 py-2" />
            </tr>
          </tfoot>
        </table>
      </div>
        )}
      </Paginated>
    </div>
  );
}

/** Shown when there's a gap but no offer yet: the plan's free actions come first. */
export function NoOfferYet({ s }: { s: FinancingSituation }) {
  const { t, locale } = useI18n();
  return (
    <div className="rounded-xl bg-card p-4 ring-1 ring-foreground/10 sm:p-5">
      <h2 className="text-base font-semibold text-ink">{t("financing.noOffer.title")}</h2>
      <p className="mt-1 max-w-3xl text-sm text-muted-foreground">
        {s.pending_actions > 0
          ? t("financing.noOffer.pending", { amount: formatMoney(s.gap_if_pending_approved_cents, locale) })
          : t("financing.noOffer.refresh")}
      </p>
      <Link
        href="/cashflow#plan"
        className="mt-3 inline-flex min-h-11 items-center rounded-md bg-verdigris-deep px-4 text-sm font-medium text-white hover:bg-verdigris focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
      >
        {t("financing.noOffer.cta")}
      </Link>
    </div>
  );
}
