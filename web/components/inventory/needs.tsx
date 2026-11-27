"use client";

import { Check, Landmark, Send, ShoppingCart, Wallet, Wrench } from "lucide-react";
import { useState } from "react";

import { useMoney } from "@/components/personal/ui";
import { useNotNow } from "@/components/actions/next-moves";
import { ConfirmDialog, DecisionCard, MoreDetails } from "@/components/ui/decision";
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
import { bigBtn } from "./parts";

type Changed = () => Promise<void> | void;

export function NeedsPanel({ data, onChanged }: { data: NeedsResponse; onChanged: Changed }) {
  const { t, lang } = useI18n();
  const notNow = useNotNow();
  // Most urgent first: Now, then Soon, then the ones already handled.
  const order = { now: 0, soon: 1, ok: 2 } as const;
  const items = [...data.needs].filter((n) => !notNow.hidden.includes(`need:${n.id}`)).sort((a, b) => order[a.level] - order[b.level] || a.date.localeCompare(b.date));
  return (
    <section aria-labelledby="inv-needs-title" className="min-w-0">
      <h2 id="inv-needs-title" className="text-lg font-semibold text-ink">
        {t("inv.needs.title")}
      </h2>
      {items.length === 0 ? (
        <p className="mt-4 rounded-2xl border border-border bg-card p-5 text-ink">{t("inv.needs.empty")}</p>
      ) : (
        <ShowMore
          items={items}
          pageSize={2}
          getKey={(n) => n.id}
          className="mt-4 flex flex-col gap-3"
          label={t("inv.needs.title")}
          render={(n) => <NeedCard need={n} onChanged={onChanged} onNotNow={() => notNow.hide(`need:${n.id}`)} />}
        />
      )}
      <MoreDetails summary={t("inv.sourceTitle")} className="mt-4">
        <p className="text-base text-muted-foreground">{tr(data.source_note, data.source_note_el, lang)}</p>
      </MoreDetails>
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

function NeedCard({ need, onChanged, onNotNow }: { need: Need; onChanged: Changed; onNotNow: () => void }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loanOpen, setLoanOpen] = useState(false);
  const primary = need.options.find((o) => o.kind === need.primary);
  const others = need.options.filter((o) => o !== primary);
  const done = (msg?: string) => {
    if (msg) setMessage(msg);
    window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
    void onChanged();
  };
  const run = async (path: string | null, body?: Record<string, unknown> | null) => {
    if (!path) return;
    setError("");
    try {
      const res = await inventoryApi.act(path, body);
      done(tr(res.message ?? "", res.message_el, lang) || undefined);
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const statusText =
    need.status === "paid"
      ? t("inv.need.status.paid")
      : need.status === "claimed"
        ? t("inv.need.status.claimed")
        : need.status === "ordered"
          ? t("inv.need.status.ordered")
          : null;

  // The need's main option as the card's one big button (same pattern as every Pyxis suggestion).
  let action: Parameters<typeof DecisionCard>[0]["primary"];
  let doneText: string | undefined = statusText ?? undefined;
  let extra: React.ReactNode = null;
  if (!statusText) {
    if (need.primary === "fix_gap" && need.status === "open") {
      action = { label: t("inv.fixGap"), href: "/" };
      extra = <p className="text-base text-muted-foreground">{t("inv.fixGapBody")}</p>;
    } else if (primary?.kind === "free_fix") {
      action = { label: t("inv.opt.freeFix"), disabled: !primary.enabled, onClick: () => run(primary.path), confirm: t("inv.opt.freeFixBody") };
    } else if (primary?.kind === "cash") {
      const o = primary as CashOption;
      const date = formatDate(o.date, locale);
      if (o.in_plan) doneText = t("inv.opt.cashPlan");
      else
        action = {
          label: o.moved ? t("inv.opt.cashOn", { date }) : t("inv.opt.cash"),
          disabled: !o.enabled,
          onClick: () => run(o.path, o.body),
          confirm: t("inv.opt.cashConfirm", { amount: money(o.amount_cents), date }),
        };
    } else if (primary?.kind === "loan") {
      const o = primary as LoanOptionInv;
      action = { label: t("inv.opt.loan"), disabled: !o.enabled || loanOpen, onClick: () => setLoanOpen(true) };
      extra = loanOpen && o.path ? <LoanPanel path={o.path} body={o.body ?? {}} onClose={() => setLoanOpen(false)} onSent={() => done()} /> : null;
    } else if (primary?.kind === "jinius_tender") {
      const o = primary as TenderOption;
      if (o.requested) doneText = t("inv.opt.tenderDone");
      else
        action = {
          label: t("inv.opt.tender"),
          disabled: !o.enabled,
          onClick: () => run(o.path, o.body),
          confirm: tenderHint(o, t, money) || t("inv.opt.tender"),
        };
    } else if (primary) {
      extra = <OptionAction option={primary} main onDone={done} onError={setError} />;
    }
  }

  return (
    <li className="min-w-0">
      <DecisionCard
        as="div"
        status={{ level: need.level, label: t(`inv.level.${need.level}`) }}
        source={formatDate(need.date, locale)}
        title={tr(need.title, need.title_el, lang)}
        figure={need.cost_cents > 0 ? money(need.cost_cents) : t("inv.need.free")}
        why={
          <div className="space-y-3">
            <p className="break-words">{tr(need.plain, need.plain_el, lang)}</p>
            {/* Replacing the oven: Pyxis's cash-or-loan advice in one line (app/funding). */}
            {need.kind === "replace" && need.item_id === "asset-oven" && need.status !== "paid" && <FundingNudge context="inventory" />}
            {extra}
            {message && (
              <p role="status" className="font-medium break-words text-verdigris-deep">
                {message}
              </p>
            )}
            {error && (
              <p role="alert" className="break-words text-shortfall">
                {error}
              </p>
            )}
          </div>
        }
        primary={action}
        secondary={!statusText && !doneText ? { onClick: onNotNow, ariaLabel: `${t("ui.notNow")}: ${tr(need.title, need.title_el, lang)}` } : undefined}
        done={doneText}
        details={
          <div className="flex flex-col gap-4">
            {need.cash && (
              <div>
                <p className="text-base font-semibold text-ink">{t("inv.need.check")}</p>
                <p className="text-base break-words text-ink">{tr(need.cash.text, need.cash.text_el, lang)}</p>
              </div>
            )}
            <div>
              <p className="text-base font-semibold text-ink">{t("inv.whyDetail")}</p>
              <p className="text-base break-words text-muted-foreground">{tr(need.why, need.why_el, lang)}</p>
            </div>
            {others.length > 0 && (
              <div className="flex flex-col gap-3">
                <p className="text-base font-semibold text-ink">{t("inv.otherOptions")}</p>
                {others.map((o) => (
                  <OptionAction key={o.kind} need={need} option={o} onDone={done} onError={setError} />
                ))}
              </div>
            )}
          </div>
        }
      />
    </li>
  );
}

function tenderHint(o: TenderOption, t: ReturnType<typeof useI18n>["t"], money: (c: number) => string): string {
  return o.saving_year_cents && o.supplier
    ? t("inv.opt.tenderSaving", { supplier: o.supplier, amount: money(o.saving_year_cents) })
    : o.invitees?.length
      ? t("inv.opt.tenderAsk", { names: o.invitees.join(", ") })
      : "";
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
    return (
      <div>
        {confirm && (
          <ConfirmDialog
            body={t("inv.opt.cashConfirm", { amount: money(o.amount_cents), date })}
            busy={busy}
            onConfirm={() => void run(o.path, o.body)}
            onCancel={() => setConfirm(false)}
          />
        )}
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
