"use client";

import { Check, ChevronDown, CircleCheck, Landmark, Loader2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { btn, useMoney } from "@/components/personal/ui";
import { b2cApi, type CheckoutQuote } from "@/lib/b2c-api";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Listing, MarketplaceOrder } from "@/lib/opportunities-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

type Suggest = { available: boolean; instalments: number; monthly_cents: number; apr: number };

/** "Pyxis suggests: spread it over 6 months for €133 a month" on a listing, read only. */
export function InstalmentNudge({ listingId, className }: { listingId: string; className?: string }) {
  const { t } = useI18n();
  const money = useMoney();
  const { data } = useApi<Suggest>(`/marketplace/listings/${encodeURIComponent(listingId)}/instalments`);
  if (!data?.available) return null;
  return (
    <p className={cn("text-sm text-verdigris-deep", className)} data-testid={`instalment-nudge-${listingId}`}>
      <span className="font-semibold">{t("suggests.label")}:</span> {t("checkout.suggest", { n: data.instalments, monthly: money(data.monthly_cents) })}
    </p>
  );
}

/** Buy now, pay with Bank of Cyprus: 3, 6 or 12 instalments, instant pre-approval from the cash
 * flow, the shop paid in full upfront. Never offered when the person can't afford it. */
export function CheckoutFlow({ x, onDone, onCancel }: { x: Listing; onDone: (o: MarketplaceOrder) => void; onCancel: () => void }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const el = lang === "el";
  const [q, setQ] = useState<CheckoutQuote | null>(null);
  const [chosen, setChosen] = useState("");
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState<MarketplaceOrder | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    b2cApi
      .checkoutQuote(el ? x.title_el : x.title, x.total_cents, x.merchant, x.id)
      .then((r) => {
        setQ(r);
        setChosen(r.recommended_option_id);
      })
      .catch((e: Error) => setError(e.message));
  }, [el, x]);

  if (error && !q)
    return (
      <p role="alert" className="text-sm text-shortfall">
        {error}
      </p>
    );
  if (!q)
    return (
      <p role="status" className="inline-flex items-center gap-2 text-sm text-ink">
        <Loader2 aria-hidden className="size-4 animate-spin" />
        {t("checkout.checking")}
      </p>
    );
  const co = q.checkout;
  if (done) {
    const n = done.instalments?.count ?? 0;
    return (
      <div role="status" className="rounded-xl bg-accent p-3 text-base text-ink" data-testid="checkout-done">
        <p className="flex items-start gap-2 font-medium">
          <CircleCheck aria-hidden className="mt-0.5 size-5 shrink-0 text-verdigris-deep" />
          {t("checkout.done", { merchant: x.merchant, monthly: money(done.instalments?.monthly_cents ?? 0), n })}
        </p>
        {done.instalments?.first_date && <p className="mt-1 pl-7 text-sm text-muted-foreground">{formatDate(done.instalments.first_date, locale, "long")}</p>}
      </div>
    );
  }
  if (!co.available) {
    return (
      <div className="rounded-xl bg-limestone p-3 text-base text-ink" data-testid="checkout-unavailable">
        <p className="font-semibold">{t("checkout.no")}</p>
        <p className="mt-1">{el ? co.sentence_el : co.sentence_en}</p>
        {(el ? co.alternative_el : co.alternative_en) && <p className="mt-1">{el ? co.alternative_el : co.alternative_en}</p>}
        <button type="button" className={cn(btn.ghost, "mt-2 min-h-11")} onClick={onCancel}>
          {t("checkout.notNow")}
        </button>
      </div>
    );
  }
  const option = q.options.find((o) => o.id === chosen) ?? q.options[0];
  const buy = async () => {
    setBusy(true);
    setError("");
    try {
      const r = await b2cApi.checkout(x.id, q.id, option.id, lang);
      if (r.order) {
        setDone(r.order);
        onDone(r.order);
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="rounded-xl border border-border bg-limestone p-3 sm:p-4" data-testid="checkout-flow">
      <fieldset>
        <legend className="text-base font-semibold text-ink">{t("checkout.choose")}</legend>
        <div className="mt-2 grid gap-2 sm:grid-cols-3">
          {q.options.map((o) => (
            <label
              key={o.id}
              className={cn(
                "flex min-h-14 cursor-pointer items-center gap-2 rounded-xl border bg-card p-3 text-base",
                o.id === option.id ? "border-verdigris ring-2 ring-verdigris/40" : "border-border",
              )}
            >
              <input type="radio" name={`checkout-${x.id}`} className="size-5" checked={o.id === option.id} onChange={() => setChosen(o.id)} />
              <span className="min-w-0">
                <span className="block font-semibold text-ink tabular-nums">{t("checkout.option", { n: o.term_months, monthly: money(o.monthly_cents) })}</span>
                {o.apr === 0 && <span className="block text-sm text-verdigris-deep">{t("checkout.free")}</span>}
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      <p className="mt-3 flex items-start gap-2 text-base text-ink">
        <Landmark aria-hidden className="mt-0.5 size-5 shrink-0 text-verdigris-deep" />
        <span>
          {el ? co.sentence_el : co.sentence_en} {el ? co.merchant_paid_el : co.merchant_paid_en}
        </span>
      </p>
      <button type="button" className={cn(btn.link, "mt-2")} aria-expanded={open} onClick={() => setOpen(!open)}>
        {t("checkout.shared")}
        <ChevronDown aria-hidden className={cn("size-4 transition-transform", open && "rotate-180")} />
      </button>
      {open && (
        <div className="mt-1 text-sm text-ink/80">
          <p className="text-muted-foreground">{el ? option.product_el : option.product_en}</p>
          <ul className="list-disc pl-5">
            {(el ? q.shared.el : q.shared.en).map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
          <p className="text-xs text-muted-foreground">{el ? q.shared.not_shared_el : q.shared.not_shared_en}</p>
        </div>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" className={cn(btn.primary, "min-h-12 px-5 text-base")} disabled={busy} onClick={() => void buy()}>
          {busy ? <Loader2 aria-hidden className="size-5 animate-spin" /> : <Check aria-hidden className="size-5" />}
          {t("checkout.yes", { n: option.term_months })}
        </button>
        <button type="button" className={cn(btn.ghost, "min-h-12")} onClick={onCancel}>
          {t("checkout.notNow")}
        </button>
      </div>
      {error && (
        <p role="alert" className="mt-2 text-sm text-shortfall">
          {error}
        </p>
      )}
    </div>
  );
}
