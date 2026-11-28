"use client";

import { Check, CreditCard, Loader2, PackageCheck, ShoppingBag, Store, Truck } from "lucide-react";
import { type ReactNode, useState } from "react";

import { CheckoutFlow, InstalmentNudge } from "@/components/marketplace/checkout-flow";
import { LoanFlow } from "@/components/opportunities/loan-flow";
import { btn, useMoney } from "@/components/personal/ui";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { type Listing, type MarketplaceOrder, type MarketplaceSearch, marketplacePaths, opportunitiesApi } from "@/lib/opportunities-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

/** Jinius Marketplace offers for a personal purchase, shown first wherever the customer wants to buy
 * something (Better deals, "Can I afford it?"). One main button per offer: buy in cash when the
 * current account covers it, otherwise spread the cost with a Bank of Cyprus smart loan. */
export function MarketplaceOffers({ query, max = 3, className, focus }: { query: string; max?: number; className?: string; focus?: string | null }) {
  const { t } = useI18n();
  const { data } = useApi<MarketplaceSearch>(query.trim() ? marketplacePaths.search(query.trim()) : null);
  if (!data || data.items.length === 0) return null; // nothing on Jinius for this: say nothing
  return (
    <section aria-labelledby="market-title" className={cn("min-w-0 rounded-2xl border border-verdigris/40 bg-accent/40 p-4 sm:p-5", className)} data-testid="marketplace-offers">
      <h3 id="market-title" className="flex items-center gap-2 text-base font-semibold text-ink">
        <Store aria-hidden className="size-5 text-verdigris-deep" />
        {t("market.title")}
      </h3>
      <p className="mt-0.5 text-sm text-muted-foreground">{t("market.subtitle")}</p>
      <ul className="mt-3 grid gap-3">
        {[...data.items]
          .sort((a, b) => Number(b.id === focus) - Number(a.id === focus))
          .slice(0, max)
          .map((x) => (
            <ListingCard key={x.id} x={x} instalments={x.id === focus} />
          ))}
      </ul>
    </section>
  );
}

/** One Jinius Marketplace listing with the buy flow (cash, Bank of Cyprus instalments or a smart loan).
 * `why` is an optional line under the title saying why Pyxis shows it. */
export function ListingCard({ x, instalments = false, why }: { x: Listing; instalments?: boolean; why?: ReactNode }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const el = lang === "el";
  const [step, setStep] = useState<"idle" | "confirm" | "loan" | "instalments">(instalments ? "instalments" : "idle");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [order, setOrder] = useState<MarketplaceOrder | null>(null);
  const title = el ? x.title_el : x.title;
  const canCash = x.cash_ok !== false;

  const buy = async (payWith: "cash" | "loan", applicationId?: string, accept?: number) => {
    setBusy(true);
    setError("");
    try {
      // Paying with the loan means taking the bank's offer: accept it first (audited there).
      if (accept !== undefined) await api.post(`/loans/applications/${accept}/accept`).catch(() => undefined);
      setOrder(await opportunitiesApi.order(x.id, payWith, applicationId));
      setStep("idle");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <li className="min-w-0 rounded-xl border border-border bg-card p-3 sm:p-4" data-testid={`listing-${x.id}`}>
      <div className="flex items-start gap-3">
        <ShoppingBag aria-hidden className="mt-0.5 size-5 shrink-0 text-verdigris-deep" />
        <div className="min-w-0 flex-1">
          <p className="font-semibold break-words text-ink">{title}</p>
          {why}
          <p className="mt-0.5 text-sm text-ink tabular-nums">
            {t("market.short", { amount: money(x.total_cents), days: x.delivery_days, rating: x.rating.toLocaleString(locale) })}
          </p>
          <p className="mt-0.5 text-xs text-muted-foreground">{el ? x.label_el : x.label}</p>
          {!order && step !== "instalments" && <InstalmentNudge listingId={x.id} className="mt-1" />}
        </div>
      </div>

      {step === "instalments" ? (
        <div className="mt-3">
          <CheckoutFlow x={x} onDone={(o) => setOrder(o)} onCancel={() => setStep("idle")} />
        </div>
      ) : order ? (
        <p role="status" className="mt-3 flex gap-2 rounded-lg bg-accent p-2.5 text-sm text-ink" data-testid="marketplace-ordered">
          <PackageCheck aria-hidden className="mt-0.5 size-4 shrink-0 text-verdigris-deep" />
          {t("market.ordered", { ref: order.ref, merchant: order.listing.merchant, date: formatDate(order.delivery_by, locale, "long") })}
        </p>
      ) : step === "confirm" ? (
        <div className="mt-3 rounded-lg bg-limestone p-3" role="group" aria-label={t("market.cash")}>
          <p className="text-sm text-ink">{t("market.confirmCash", { title, merchant: x.merchant, amount: money(x.total_cents) })}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <button type="button" className={btn.primary} disabled={busy} onClick={() => void buy("cash")}>
              {busy ? <Loader2 aria-hidden className="size-4 animate-spin" /> : <Check aria-hidden className="size-4" />}
              {t("market.confirm")}
            </button>
            <button type="button" className={btn.ghost} disabled={busy} onClick={() => setStep("idle")}>
              {t("opps.consent.cancel")}
            </button>
          </div>
        </div>
      ) : (
        <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
          {canCash ? (
            <>
              <button type="button" className={btn.primary} onClick={() => setStep("confirm")}>
                {t("market.buyFor", { amount: money(x.total_cents) })}
              </button>
              <button type="button" className={btn.secondary} onClick={() => setStep("instalments")}>
                <CreditCard aria-hidden className="size-4" />
                {t("checkout.cta")}
              </button>
              {step !== "loan" && (
                <button type="button" className={btn.link} onClick={() => setStep("loan")}>
                  {t("market.spread")}
                </button>
              )}
            </>
          ) : (
            <>
              <p className="w-full text-sm text-ink/80">{t("market.cashNo")}</p>
              <button type="button" className={btn.secondary} onClick={() => setStep("instalments")}>
                <CreditCard aria-hidden className="size-4" />
                {t("checkout.cta")}
              </button>
            </>
          )}
          {(!canCash || step === "loan") && (
            <LoanFlow
              className="w-full"
              workspace="personal"
              purpose={title}
              amountCents={x.total_cents}
              merchant={x.merchant}
              offerId={x.id}
              label={t("market.spread")}
              autoStart={step === "loan"}
              renderApproved={(app) => (
                <button type="button" className={cn(btn.primary, "mt-2")} disabled={busy} onClick={() => void buy("loan", app.ref, app.can_accept ? app.id : undefined)}>
                  <Truck aria-hidden className="size-4" />
                  {t("market.payLoan")}
                </button>
              )}
            />
          )}
        </div>
      )}
      {error && (
        <p role="alert" className="mt-2 text-sm text-shortfall">
          {t("opps.failed", { reason: error })}
        </p>
      )}
    </li>
  );
}

/** The customer's Jinius Marketplace orders and where each one is (the merchant updates it on Jinius). */
export function MarketplaceOrders({ className, empty }: { className?: string; empty?: string }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const { data } = useApi<{ items: MarketplaceOrder[] }>(marketplacePaths.orders);
  if (data && data.items.length === 0 && empty) {
    return <p className="rounded-2xl border border-dashed border-border p-5 text-base text-muted-foreground">{empty}</p>;
  }
  if (!data || data.items.length === 0) return null;
  const el = lang === "el";
  return (
    <section aria-labelledby="market-orders" className={cn("min-w-0 rounded-2xl border border-border bg-card p-5 sm:p-6", className)} data-testid="marketplace-orders">
      <h2 id="market-orders" className="flex items-center gap-2 text-lg font-semibold text-ink">
        <Truck aria-hidden className="size-5 text-verdigris-deep" />
        {t("market.orders")}
      </h2>
      <ul className="mt-3 divide-y divide-border">
        {data.items.map((o) => (
          <li key={o.id} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 py-3">
            <div className="min-w-0">
              <p className="font-medium text-ink">{el ? o.listing.title_el : o.listing.title}</p>
              <p className="text-sm text-muted-foreground">
                {el ? o.label_el : o.label} ·{" "}
                {o.pay_with === "cash"
                  ? t("market.paidCash")
                  : o.pay_with === "instalments" && o.instalments
                    ? `${t("checkout.option", { n: o.instalments.count, monthly: money(o.instalments.monthly_cents) })} · ${t("checkout.paidBoc")}`
                    : t("market.paidLoan", { ref: o.application_id ?? "" })}{" "}
                ·{" "}
                {formatDate(o.delivery_by, locale)}
              </p>
            </div>
            <div className="text-right">
              <p className="font-semibold text-ink tabular-nums">{money(o.amount_cents)}</p>
              <p className="text-sm text-verdigris-deep">{t(`market.order.${o.status}` as keyof Messages)}</p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
