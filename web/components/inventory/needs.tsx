"use client";

import { Check, Landmark, Send, ShoppingCart, Wallet, Wrench } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { useMoney } from "@/components/personal/ui";
import { ShowMore } from "@/components/ui/show-more";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import {
  type BuyOption,
  type CashOption,
  type LoanOptionInv,
  type Need,
  type NeedOption,
  type NeedsResponse,
  type TenderOption,
  inventoryApi,
  tr,
} from "@/lib/inventory-api";
import { DATA_CHANGED_EVENT } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { FundingNudge } from "@/components/funding/funding-nudge";

import { LoanPanel } from "./loan-panel";
import { Details, StatusBadge, bigBtn } from "./parts";

type Changed = () => Promise<void> | void;

export function NeedsPanel({ data, onChanged }: { data: NeedsResponse; onChanged: Changed }) {
  const { t, lang } = useI18n();
  // Most urgent first: Now, then Soon, then the ones already handled.
  const order = { now: 0, soon: 1, ok: 2 } as const;
  const items = [...data.needs].sort((a, b) => order[a.level] - order[b.level] || a.date.localeCompare(b.date));
  return (
    <section aria-labelledby="inv-needs-title" className="min-w-0">
      <h2 id="inv-needs-title" className="text-lg font-semibold text-ink">
        {t("inv.needs.title")}
      </h2>
      <p className="mt-1 max-w-2xl text-sm text-muted-foreground">{t("inv.needs.subtitle")}</p>
      {items.length === 0 ? (
        <p className="mt-4 rounded-2xl border border-border bg-card p-5 text-ink">{t("inv.needs.empty")}</p>
      ) : (
        <ShowMore
          items={items}
          pageSize={4}
          getKey={(n) => n.id}
          className="mt-4 flex flex-col gap-3"
          label={t("inv.needs.title")}
          render={(n) => <NeedCard need={n} onChanged={onChanged} />}
        />
      )}
      <p className="mt-6 text-xs text-muted-foreground">{tr(data.source_note, data.source_note_el, lang)}</p>
    </section>
  );
}

const ICON: Record<string, typeof Wallet> = {
  free_fix: Wrench,
  cash: Wallet,
  loan: Landmark,
  jinius_tender: Send,
  jinius_buy: ShoppingCart,
};

function NeedCard({ need, onChanged }: { need: Need; onChanged: Changed }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const primary = need.options.find((o) => o.kind === need.primary);
  const others = need.options.filter((o) => o !== primary);
  const done = (msg?: string) => {
    if (msg) setMessage(msg);
    window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
    void onChanged();
  };
  const statusText =
    need.status === "paid"
      ? t("inv.need.status.paid")
      : need.status === "claimed"
        ? t("inv.need.status.claimed")
        : need.status === "ordered"
          ? t("inv.need.status.ordered")
          : null;

  return (
    <li className="min-w-0 rounded-2xl border border-border bg-card p-4 sm:p-5" aria-labelledby={`need-${need.id}`}>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <StatusBadge level={need.level} />
        <span className="text-sm font-semibold text-ink tabular-nums">{formatDate(need.date, locale)}</span>
        <span className="ml-auto text-lg font-semibold text-ink tabular-nums">
          {need.cost_cents > 0 ? money(need.cost_cents) : t("inv.need.free")}
        </span>
      </div>
      <h3 id={`need-${need.id}`} className="mt-3 text-base font-semibold break-words text-ink sm:text-lg">
        {tr(need.title, need.title_el, lang)}
      </h3>
      <p className="mt-1 max-w-2xl text-base break-words text-ink">{tr(need.plain, need.plain_el, lang)}</p>
      {/* Replacing the oven: Pyxis's cash-or-loan advice in one line (app/funding). */}
      {need.kind === "replace" && need.item_id === "asset-oven" && need.status !== "paid" && (
        <FundingNudge context="inventory" className="mt-3" />
      )}

      {statusText && (
        <p role="status" className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-accent px-3 py-1 text-sm font-semibold text-verdigris-deep">
          <Check aria-hidden className="size-4" />
          {statusText}
        </p>
      )}

      <div className="mt-4 flex flex-col gap-3">
        {need.primary === "fix_gap" && need.status === "open" ? (
          <div className="flex flex-wrap items-center gap-3">
            <Link href="/" className={bigBtn.primary}>
              {t("inv.fixGap")}
            </Link>
            <span className="text-sm text-muted-foreground">{t("inv.fixGapBody")}</span>
          </div>
        ) : (
          primary && <OptionAction need={need} option={primary} main onDone={done} onError={setError} />
        )}
        {message && (
          <p role="status" className="text-sm font-medium break-words text-verdigris-deep">
            {message}
          </p>
        )}
        {error && (
          <p role="alert" className="text-sm break-words text-shortfall">
            {error}
          </p>
        )}
      </div>

      <Details summary={t("inv.more")} className="mt-3 border-t border-border pt-2">
        <div className="flex flex-col gap-4">
          {need.cash && (
            <div>
              <p className="text-sm font-semibold text-ink">{t("inv.need.check")}</p>
              <p className="text-sm break-words text-ink">{tr(need.cash.text, need.cash.text_el, lang)}</p>
            </div>
          )}
          <div>
            <p className="text-sm font-semibold text-ink">{t("inv.whyDetail")}</p>
            <p className="text-sm break-words text-muted-foreground">{tr(need.why, need.why_el, lang)}</p>
          </div>
          {others.length > 0 && (
            <div className="flex flex-col gap-3">
              <p className="text-sm font-semibold text-ink">{t("inv.otherOptions")}</p>
              {others.map((o) => (
                <OptionAction key={o.kind} need={need} option={o} onDone={done} onError={setError} />
              ))}
            </div>
          )}
        </div>
      </Details>
    </li>
  );
}

function OptionAction({
  option,
  main,
  onDone,
  onError,
}: {
  option: NeedOption;
  need?: Need;
  main?: boolean;
  onDone: (msg?: string) => void;
  onError: (msg: string) => void;
}) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [loanOpen, setLoanOpen] = useState(false);
  const cls = main ? bigBtn.primary : bigBtn.secondary;
  const Icon = ICON[option.kind] ?? Wallet;

  const run = async (path: string | null, body?: Record<string, unknown> | null) => {
    if (!path) return;
    setBusy(true);
    onError("");
    try {
      const res = await inventoryApi.act(path, body);
      onDone(tr(res.message ?? "", res.message_el, lang) || undefined);
    } catch (e) {
      onError((e as Error).message);
    } finally {
      setBusy(false);
      setConfirm(false);
    }
  };

  if (option.kind === "free_fix") {
    return (
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className={cls} disabled={!option.enabled || busy} onClick={() => run(option.path)}>
          <Icon aria-hidden className="size-5" />
          {t("inv.opt.freeFix")}
        </button>
        <span className="text-sm text-muted-foreground">{t("inv.opt.freeFixBody")}</span>
      </div>
    );
  }

  if (option.kind === "cash") {
    const o = option as CashOption;
    if (o.in_plan) {
      return (
        <p className="inline-flex items-center gap-1.5 text-sm font-semibold text-verdigris-deep">
          <Check aria-hidden className="size-4" />
          {t("inv.opt.cashPlan")}
        </p>
      );
    }
    const date = formatDate(o.date, locale);
    return confirm ? (
      <div className="flex flex-col gap-2 rounded-xl bg-limestone p-3">
        <p className="text-sm text-ink">{t("inv.opt.cashConfirm", { amount: money(o.amount_cents), date })}</p>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={bigBtn.primary} disabled={busy} onClick={() => run(o.path, o.body)}>
            {t("inv.opt.confirm")}
          </button>
          <button type="button" className={bigBtn.secondary} onClick={() => setConfirm(false)}>
            {t("inv.opt.cancel")}
          </button>
        </div>
      </div>
    ) : (
      <div>
        <button type="button" className={cls} disabled={!o.enabled || busy} onClick={() => setConfirm(true)}>
          <Icon aria-hidden className="size-5" />
          {o.moved ? t("inv.opt.cashOn", { date }) : t("inv.opt.cash")}
        </button>
      </div>
    );
  }

  if (option.kind === "loan") {
    const o = option as LoanOptionInv;
    const terms = t("inv.opt.loanTerms", {
      amount: money(o.amount_cents),
      months: o.term_months,
      apr: `${(o.apr * 100).toLocaleString(locale, { maximumFractionDigits: 1 })}%`,
      monthly: money(o.monthly_cents),
      interest: money(o.total_interest_cents),
    });
    return (
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-3">
          <button type="button" className={cls} disabled={!o.enabled || busy} onClick={() => setLoanOpen(true)} aria-expanded={loanOpen}>
            <Icon aria-hidden className="size-5" />
            {t("inv.opt.loan")}
          </button>
          <span className="min-w-0 text-sm break-words text-muted-foreground">{terms}</span>
        </div>
        {o.growth_plan && (
          <p className="text-sm font-medium text-ink">{o.growth_applied ? t("inv.need.growthApplied") : t("inv.need.growth")}</p>
        )}
        {o.note && <p className="text-sm text-muted-foreground">{tr(o.note, o.note_el, lang)}</p>}
        {loanOpen && o.path && <LoanPanel path={o.path} body={o.body ?? {}} onClose={() => setLoanOpen(false)} onSent={() => onDone()} />}
      </div>
    );
  }

  if (option.kind === "jinius_tender") {
    const o = option as TenderOption;
    if (o.requested) {
      return (
        <p className="inline-flex items-center gap-1.5 text-sm font-semibold text-verdigris-deep">
          <Check aria-hidden className="size-4" />
          {t("inv.opt.tenderDone")}
        </p>
      );
    }
    const hint =
      o.saving_year_cents && o.supplier
        ? t("inv.opt.tenderSaving", { supplier: o.supplier, amount: money(o.saving_year_cents) })
        : o.invitees?.length
          ? t("inv.opt.tenderAsk", { names: o.invitees.join(", ") })
          : "";
    return (
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className={cls} disabled={!o.enabled || busy} onClick={() => run(o.path, o.body)}>
          <Icon aria-hidden className="size-5" />
          {t("inv.opt.tender")}
        </button>
        {hint && <span className="min-w-0 text-sm break-words text-muted-foreground">{hint}</span>}
      </div>
    );
  }

  const o = option as BuyOption;
  return (
    <div className="min-w-0">
      <p className="text-sm font-semibold text-ink">{t("inv.opt.buyPick")}</p>
      <ul className="mt-2 flex flex-col gap-2">
        {o.listings.slice(0, 3).map((l) => {
          const ordered = o.ordered_listing_id === l.id;
          return (
            <li key={l.id} className={cn("flex min-w-0 flex-wrap items-center gap-3 rounded-xl p-3", l.growth_plan ? "bg-accent" : "bg-limestone")}>
              <div className="min-w-0 flex-1 basis-56">
                <p className="text-sm font-semibold break-words text-ink">
                  {tr(l.product, l.product_el, lang)}, {l.supplier}
                </p>
                <p className="text-xs text-muted-foreground">
                  {[
                    l.growth_plan ? t("inv.opt.growth") : null,
                    l.same_quality ? t("inv.opt.same") : l.upgrade ? t("inv.opt.upgrade") : null,
                    t("inv.opt.delivery", { days: l.delivery_days }),
                    t("inv.opt.rating", { rating: l.rating.toLocaleString(locale) }),
                  ]
                    .filter(Boolean)
                    .join(". ")}
                </p>
              </div>
              <span className="text-base font-semibold text-ink tabular-nums">{money(l.price_cents)}</span>
              {ordered ? (
                <span className="inline-flex items-center gap-1 text-sm font-semibold text-verdigris-deep">
                  <Check aria-hidden className="size-4" />
                  {t("inv.opt.buyDone")}
                </span>
              ) : (
                <button
                  type="button"
                  className={bigBtn.secondary}
                  disabled={!o.enabled || busy}
                  onClick={() => run(o.path, { listing_id: l.id })}
                  aria-label={`${t("inv.opt.buy")}: ${tr(l.product, l.product_el, lang)}, ${l.supplier}`}
                >
                  <ShoppingCart aria-hidden className="size-4" />
                  {t("inv.opt.buy")}
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
