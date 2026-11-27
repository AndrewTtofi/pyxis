"use client";

import { ChefHat, CircleAlert, Clock, Handshake, ShieldCheck, Wallet } from "lucide-react";
import { useState } from "react";

import { useMoney } from "@/components/personal/ui";
import { DecisionCard, type StatusLevel } from "@/components/ui/decision";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { type Opportunity, opportunitiesApi } from "@/lib/opportunities-api";
import { cn } from "@/lib/utils";

import { LoanFlow } from "./loan-flow";

const GRADE_TONE: Record<string, string> = {
  A: "bg-accent text-verdigris-deep",
  B: "bg-accent text-verdigris-deep",
  C: "bg-copper-soft text-copper-deep",
  D: "bg-shortfall-soft text-shortfall",
  E: "bg-shortfall-soft text-shortfall",
};

/** One Jinius opportunity in plain words: who wants what, what you'd keep, whether you can do it,
 * and one main button. The numbers behind it sit under "See the details". */
export function OpportunityCard({ o, onChanged, compact = false }: { o: Opportunity; onChanged: () => void | Promise<void>; compact?: boolean }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const el = lang === "el";
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await fn();
      await onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const date = (iso: string | null) => (iso ? formatDate(iso, locale, "long") : "");
  const title = el ? o.title_el : o.title;
  const waiting = o.status === "submitted" || o.status === "in_review";
  const fits = o.capacity.ok && !o.financing.needed;

  const level: StatusLevel =
    o.status === "declined" || o.status === "expired"
      ? "now"
      : o.status === "open" || o.status === "approved" || o.status === "won"
        ? "ok"
        : "soon";
  const dismiss = { onClick: () => run(() => opportunitiesApi.dismiss(o.id)), disabled: busy };

  return (
    <li className="min-w-0" data-testid={`opportunity-${o.id}`} data-status={o.status}>
      <DecisionCard
        as="div"
        status={{ level, label: t(`opps.status.${o.status}` as keyof Messages) }}
        source="Jinius"
        title={title}
        why={
          <div className="space-y-2">
            <p className="flex gap-2">
              <Handshake aria-hidden className="mt-0.5 size-5 shrink-0 text-verdigris-deep" />
              <span>{t("opps.plain.ask", { buyer: o.buyer.name, value: money(o.value_cents), margin: money(o.margin_cents) })}</span>
            </p>
            <p className="flex gap-2">
              {fits ? (
                <ChefHat aria-hidden className="mt-0.5 size-5 shrink-0 text-verdigris-deep" />
              ) : (
                <CircleAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-copper-deep" />
              )}
              <span>
                {!o.capacity.ok
                  ? t("opps.plain.noTime")
                  : o.financing.needed
                    ? t("opps.plain.needsLoan", { amount: money(o.financing.amount_cents) })
                    : t("opps.plain.fits")}
              </span>
            </p>
            {/* Jinius's answer */}
            {o.assessment && o.status !== "won" && (
              <div
                role="status"
                className={cn(
                  "rounded-xl p-3",
                  o.assessment.decision === "approved" ? "bg-accent" : o.assessment.decision === "declined" ? "bg-shortfall-soft" : "bg-copper-soft",
                )}
              >
                <p className="font-semibold">
                  {t(`opps.answer.${o.assessment.decision}` as keyof Messages, { by: t(o.assessment.by === "auto" ? "opps.by.auto" : "opps.by.portal") })}
                </p>
                {o.assessment.reason && <p className="mt-0.5">{o.assessment.reason}</p>}
                {o.assessment.terms.payment_days !== undefined && (
                  <p className="mt-0.5 text-ink/80">
                    {t("opps.terms", { days: o.assessment.terms.payment_days })}
                    {o.assessment.terms.credit_limit_cents ? `, ${t("opps.termsLimit", { amount: money(o.assessment.terms.credit_limit_cents) })}` : ""}
                  </p>
                )}
              </div>
            )}
            {waiting && (
              <p role="status" className="flex items-center gap-2 font-medium">
                <Clock aria-hidden className="size-5 shrink-0 text-copper-deep" />
                {t("opps.plain.wait")} {o.partner_ref && <span className="text-muted-foreground">({o.partner_ref})</span>}
              </p>
            )}
            {o.status === "open" && <p className="font-semibold">{t("opps.plain.question")}</p>}
            {o.status === "approved" && <p className="font-semibold">{t("opps.plain.yes")}</p>}
            {error && (
              <p role="alert" className="text-shortfall">
                {t("opps.failed", { reason: error })}
              </p>
            )}
          </div>
        }
        primary={
          o.status === "open"
            ? {
                label: t("opps.accept"),
                disabled: busy,
                onClick: () => run(() => opportunitiesApi.accept(o.id)),
                confirm: (
                  <span className="block" data-testid="opportunity-consent">
                    <span className="block">{t("opps.consent.body")}</span>
                    <span className="mt-2 grid gap-1 text-base">
                      {o.shared.map((x) => (
                        <span key={x.key} className="flex gap-2">
                          <ShieldCheck aria-hidden className="mt-0.5 size-5 shrink-0 text-verdigris-deep" />
                          {el ? x.label_el : x.label}
                        </span>
                      ))}
                    </span>
                    <span className="mt-2 block text-base text-muted-foreground">{el ? o.not_shared_el : o.not_shared}</span>
                  </span>
                ),
              }
            : o.status === "approved"
              ? {
                  label: t("opps.confirm"),
                  disabled: busy,
                  onClick: () => run(() => opportunitiesApi.confirm(o.id)),
                  confirm: (
                    <>
                      <span className="block font-semibold">{title}</span>
                      <span className="mt-2 block text-base text-muted-foreground">{t("opps.confirmHint")}</span>
                    </>
                  ),
                }
              : undefined
        }
        secondary={o.status === "open" || o.status === "needs_info" || o.status === "declined" ? dismiss : undefined}
        done={o.status === "won" && o.won ? t("opps.wonNote", { lowest: money(o.won.cash.lowest_with_cents) }) : undefined}
        details={
          compact ? undefined : (
            <div className="space-y-4">
              <p className="flex gap-2 text-base text-ink">
                <Wallet aria-hidden className="mt-0.5 size-5 shrink-0 text-verdigris-deep" />
                <span>{t("opps.plain.when", { cost: date(o.cash.first_cost_date), paid: date(o.cash.first_payment_date) })}</span>
              </p>
              {o.financing.needed && (o.status === "open" || o.status === "approved") && (
                <LoanFlow
                  workspace="business"
                  purpose={title}
                  amountCents={o.financing.amount_cents}
                  merchant={o.financing.quote.merchant}
                  offerId={o.id}
                />
              )}
              <Details o={o} />
            </div>
          )
        }
      />
    </li>
  );
}

function Details({ o }: { o: Opportunity }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const el = lang === "el";
  const pct = o.margin_pct.toLocaleString(el ? "el-GR" : "en-GB");
  return (
    <div className="grid gap-4 text-base">
        <p className="text-ink/80">{el ? o.summary_el : o.summary}</p>
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Fact label={t("opps.value")} value={money(o.value_cents)} />
          <Fact label={t("opps.margin")} value={money(o.margin_cents)} sub={t("opps.marginPct", { pct })} />
          <Fact label={t("opps.upFront")} value={money(o.cash.up_front_cents)} sub={o.cash.first_cost_date ? t("opps.upFrontWhen", { date: formatDate(o.cash.first_cost_date, locale) }) : undefined} />
          <Fact
            label={t("opps.paid")}
            value={o.cash.first_payment_date ? formatDate(o.cash.first_payment_date, locale) : "-"}
            sub={t("opps.paidWait", { days: o.cash.days_waiting })}
          />
        </dl>
        <p className="text-ink">
          {t("opps.buyer", { name: o.buyer.name, city: o.buyer.city })}
          {o.buyer.type === "public"
            ? ` (${t("opps.buyerPublic")})`
            : o.buyer.rating
              ? `, ${t("opps.buyerRating", { rating: o.buyer.rating.toLocaleString(el ? "el-GR" : "en-GB"), orders: o.buyer.orders_on_jinius })}`
              : ""}
          . {el ? o.channel_el : o.channel} · {t("opps.expires", { date: formatDate(o.expires_on, locale) })}
        </p>
        <p className="text-ink">
          {t(o.capacity.ok ? "opps.capacityOk" : "opps.capacityNo", { hours: o.capacity.hours_needed_week, spare: o.capacity.spare_hours_week })}
        </p>
        <div>
          <p className="font-semibold text-ink">{t("opps.cash.title")}</p>
          <p className="text-ink/80">
            {t("opps.cash.lowest", { without: money(o.cash.lowest_without_cents), with: money(o.cash.lowest_with_cents) })}
          </p>
          <p className={cn(o.financing.needed ? "text-copper-deep" : "text-ink/80")}>
            {o.financing.needed ? t("opps.cash.needs", { amount: money(o.financing.amount_cents) }) : t("opps.cash.fine")}
          </p>
        </div>
        <div>
          <p className="flex items-center gap-2 font-semibold text-ink">
            {t("opps.riskTitle", { grade: o.risk.grade })}
            <span className={cn("rounded-md px-1.5 text-xs font-bold", GRADE_TONE[o.risk.grade])}>{o.risk.grade}</span>
          </p>
          <ul className="mt-1 grid gap-1">
            {o.risk.factors.map((f) => (
              <li key={f.key} className="flex gap-2 text-ink/80">
                <span
                  aria-hidden
                  className={cn("mt-1.5 size-2 shrink-0 rounded-full", f.tone === "good" ? "bg-verdigris" : f.tone === "watch" ? "bg-copper" : "bg-shortfall")}
                />
                {el ? f.text_el : f.text}
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className="font-semibold text-ink">{t("opps.flows")}</p>
          <ul className="mt-1 grid gap-1">
            {o.flows.map((f, i) => (
              <li key={i} className="flex justify-between gap-3 text-ink/80">
                <span className="min-w-0">
                  {formatDate(f.date, locale)} · {el ? f.label_el : f.label}
                </span>
                <span className={cn("shrink-0 tabular-nums", f.amount_cents < 0 ? "text-shortfall" : "text-verdigris-deep")}>
                  {money(f.amount_cents, { sign: true })}
                </span>
              </li>
            ))}
          </ul>
        </div>
    </div>
  );
}

function Fact({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="min-w-0 rounded-xl bg-limestone p-3">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-0.5 font-semibold text-ink tabular-nums">{value}</dd>
      {sub && <dd className="text-xs text-muted-foreground">{sub}</dd>}
    </div>
  );
}
