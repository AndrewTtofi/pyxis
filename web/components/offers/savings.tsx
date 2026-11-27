"use client";

import { CircleCheck } from "lucide-react";
import { useState } from "react";

import { TenderTimeline } from "@/components/jinius/tender-timeline";
import { useMoney } from "@/components/personal/ui";
import { ConfirmDialog, decisionBtn, MoreDetails, StatusBadge } from "@/components/ui/decision";
import { ShowMore } from "@/components/ui/show-more";
import { useI18n } from "@/lib/i18n";
import { type Offer, type SavingItem, type SavingsResponse, offersApi, tr } from "@/lib/offers-api";
import { cn } from "@/lib/utils";

import { JiniusTag, OfferFacts, SplitBar, SupplierAvatar, useOfferText } from "./parts";

const live = (items: SavingItem[]) => items.filter((i) => i.status !== "dismissed");
const yearly = (o: Offer, units: number) => o.unit_price_cents * units;

/** The one strong element on the page: the yearly amount Maria keeps by switching. */
export function SavingsHero({ data }: { data: SavingsResponse }) {
  const { t } = useI18n();
  const money = useMoney();
  const items = live(data.items);
  const keep = items.reduce((s, i) => s + i.saving_year_cents, 0);
  const today = items.reduce((s, i) => s + yearly(i.current, i.units_per_year), 0);
  const after = Math.max(0, today - keep);
  const any = items.length > 0 && keep > 0;
  return (
    <section aria-labelledby="offers-hero" className="relative overflow-hidden rounded-3xl bg-ink p-5 text-white sm:p-8">
      <div className="relative min-w-0">
        {any ? (
          <>
            <h2 id="offers-hero" className="min-w-0">
              <span className="block text-4xl font-semibold tracking-tight text-copper-light tabular-nums sm:text-6xl">
                {money(keep)}
              </span>
              <span className="mt-1 block text-xl font-medium text-balance text-white sm:text-2xl">{t("offers.hero.label")}</span>
            </h2>
            <p className="mt-3 max-w-2xl text-white/80">
              {items.length === 1 ? t("offers.hero.swaps1") : t("offers.hero.swaps", { count: items.length })}
            </p>
            <div className="mt-4 max-w-2xl">
              <p className="sr-only">{t("offers.hero.barLabel", { today: money(today), after: money(after) })}</p>
              <SplitBar today={today} after={after} dark className="h-3" />
              <div aria-hidden className="mt-2 flex flex-wrap justify-between gap-x-4 gap-y-1 text-sm text-white/80 tabular-nums">
                <span>{t("offers.hero.after", { amount: money(after) })}</span>
                <span>{t("offers.hero.today", { amount: money(today) })}</span>
              </div>
            </div>
          </>
        ) : (
          <>
            <h2 id="offers-hero" className="text-2xl font-semibold text-balance sm:text-3xl">
              {t("offers.hero.none")}
            </h2>
            <p className="mt-3 max-w-2xl text-white/80">{t("offers.hero.noneBody")}</p>
          </>
        )}
        <p className="mt-3 text-sm text-white/75">{t("offers.sourceNote")}</p>
      </div>
    </section>
  );
}

function Side({ label, offer, item, isNew }: { label: string; offer: Offer; item: SavingItem; isNew?: boolean }) {
  const { t } = useI18n();
  const money = useMoney();
  const text = useOfferText();
  const diff = item.current.unit_price_cents - offer.unit_price_cents;
  return (
    <div className={cn("min-w-0 rounded-xl p-3 sm:p-4", isNew ? "bg-accent" : "bg-limestone")}>
      <p className={cn("text-xs font-semibold", isNew ? "text-verdigris-deep" : "text-muted-foreground")}>{label}</p>
      <div className="mt-1.5 flex min-w-0 items-start gap-3 sm:mt-2">
        <span className="hidden sm:contents">
          <SupplierAvatar name={offer.supplier} tone={isNew ? "new" : "today"} />
        </span>
        <div className="min-w-0">
          <p className="text-sm font-semibold break-words text-ink sm:text-base">{offer.supplier}</p>
          <p className="text-xs break-words text-muted-foreground sm:text-sm">{offer.supplier_city}</p>
        </div>
      </div>
      <p className="mt-2 flex flex-wrap items-baseline gap-x-2 tabular-nums sm:mt-3">
        {isNew && (
          <s className="text-xs text-muted-foreground sm:text-sm">{money(item.current.unit_price_cents, { precise: true })}</s>
        )}
        <span className="text-base font-semibold break-words text-ink sm:text-lg">
          {t("offers.perUnit", { price: money(offer.unit_price_cents, { precise: true }), unit: text.unit(offer) })}
        </span>
      </p>
      {isNew && diff > 0 && (
        <p className="text-xs font-medium text-verdigris-deep tabular-nums sm:text-sm">
          {t("offers.unitDiff", { amount: money(diff, { precise: true }), unit: text.unit(offer) })}
        </p>
      )}
    </div>
  );
}

function Reasons({ reasons }: { reasons: string[] }) {
  return (
    <ul className="mt-1.5 grid gap-x-4 gap-y-1 sm:grid-cols-2">
      {reasons.map((r) => (
        <li key={r} className="flex min-w-0 items-start gap-1.5 text-sm text-ink">
          <CircleCheck aria-hidden className="mt-0.5 size-4 shrink-0 text-verdigris-deep" strokeWidth={1.8} />
          <span className="min-w-0 break-words">{r}</span>
        </li>
      ))}
    </ul>
  );
}

/** One swap: today's supplier against a same-quality cheaper one, with the reasons it matches. */
type Changed = () => Promise<void> | void;
type Messages = { get: (id: string) => string | undefined; set: (id: string, text: string) => void };

function SwapCard({ item, onChanged, messages }: { item: SavingItem; onChanged: Changed; messages: Messages }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const text = useOfferText();
  const [state, setState] = useState<"idle" | "confirm" | "busy" | "error">("idle");
  const [error, setError] = useState("");
  const reasons = lang === "el" && item.reasons_el?.length ? item.reasons_el : item.reasons;
  const c = item.candidate;

  const decide = async (decision: "switch" | "dismiss") => {
    setState("busy");
    try {
      const res = await offersApi.decide(item.id, decision);
      if (decision === "switch" && res?.message) messages.set(item.id, tr(res.message, res.message_el, lang));
      await onChanged();
      setState("idle");
    } catch (e) {
      setError((e as Error).message);
      setState("error");
    }
  };

  const pct = t("offers.pct", { pct: item.saving_pct.toLocaleString(locale, { maximumFractionDigits: 1 }) });

  return (
    <li className={cn("min-w-0 rounded-2xl border border-border bg-card p-5", item.status === "dismissed" && "opacity-75")}>
      <h3 className="text-lg leading-snug font-semibold break-words text-balance text-ink">{tr(item.title, item.title_el, lang)}</h3>
      <p className="mt-1 flex flex-wrap items-baseline gap-x-3">
        <span className="text-2xl font-bold text-copper-deep tabular-nums">{t("offers.perYear", { amount: money(item.saving_year_cents) })}</span>
        <span className="text-base text-muted-foreground tabular-nums">{pct}</span>
      </p>
      <p className="mt-1 text-base leading-relaxed text-ink/85">
        {t("offers.why", {
          today: item.current.supplier,
          next: c.supplier,
          price: money(c.unit_price_cents, { precise: true }),
          unit: text.unit(c),
        })}
      </p>

      {item.status === "switched" ? (
        <div role="status" className="mt-3 min-w-0">
          <StatusBadge level="ok" label={t("offers.status.switched")} className="max-w-full" />
          {messages.get(item.id) && <p className="mt-1.5 text-sm break-words text-ink">{messages.get(item.id)}</p>}
        </div>
      ) : item.status === "dismissed" ? (
        <p role="status" className="mt-3 text-base font-semibold text-muted-foreground">
          {t("offers.status.dismissed")}
        </p>
      ) : (
        <div className="mt-4 flex flex-wrap gap-3">
          <button type="button" className={decisionBtn.primary} disabled={state === "busy"} onClick={() => setState("confirm")}>
            {state === "busy" ? t("ui.working") : t("offers.ask")}
          </button>
          <button type="button" className={decisionBtn.secondary} disabled={state === "busy"} onClick={() => void decide("dismiss")}>
            {t("ui.notNow")}
          </button>
        </div>
      )}
      {state === "error" && (
        <p role="alert" className="mt-2 text-sm text-shortfall">
          {t("offers.failed", { reason: error })}
        </p>
      )}
      {item.status === "switched" && <TenderTimeline savingId={item.id} />}

      <MoreDetails className="mt-3">
        <p className="text-sm text-muted-foreground">
          {text.product(item.current)}.{" "}
          {item.basis ? tr(item.basis, item.basis_el, lang) : t("offers.unitsYear", { units: item.units_per_year.toLocaleString(locale) })}
        </p>
        <div className="mt-3 grid grid-cols-2 gap-2">
          <Side label={t("offers.today")} offer={item.current} item={item} />
          <Side label={t("offers.switchTo")} offer={c} item={item} isNew />
        </div>
        {reasons.length > 0 && (
          <div className="mt-3">
            <p className="text-sm font-semibold text-ink">{t("offers.matchWhy")}</p>
            <Reasons reasons={reasons} />
          </div>
        )}
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
          <OfferFacts offer={c} />
          <JiniusTag offer={c} />
        </div>
      </MoreDetails>

      {state === "confirm" && (
        <ConfirmDialog
          body={t("offers.askConfirm", { supplier: c.supplier, price: money(c.unit_price_cents, { precise: true }), unit: text.unit(c) })}
          onConfirm={() => void decide("switch")}
          onCancel={() => setState("idle")}
        />
      )}
    </li>
  );
}

function Group({
  title,
  note,
  items,
  onChanged,
  messages,
  pageSize = 3,
}: {
  title: string;
  pageSize?: number;
  note?: string;
  items: SavingItem[];
  onChanged: Changed;
  messages: Messages;
}) {
  return (
    <section className="min-w-0">
      <div className="mb-3 flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
        <h2 className="text-lg font-semibold text-ink">
          {title} <span className="font-normal text-muted-foreground tabular-nums">({items.length})</span>
        </h2>
        {note && <p className="text-sm text-muted-foreground">{note}</p>}
      </div>
      <ShowMore
        items={items}
        pageSize={pageSize}
        getKey={(item) => item.id}
        className="grid gap-3"
        render={(item) => <SwapCard item={item} onChanged={onChanged} messages={messages} />}
      />
    </section>
  );
}

/** Swaps grouped by what still needs a decision: ready, requested, dismissed. */
export function SwapGroups({ data, onChanged }: { data: SavingsResponse; onChanged: Changed }) {
  const { t } = useI18n();
  // The supplier's reply text survives the card moving from "Ready" to "Requested".
  const [sent, setSent] = useState<Record<string, string>>({});
  const messages: Messages = { get: (id) => sent[id], set: (id, text) => setSent((m) => ({ ...m, [id]: text })) };
  const by = (s: SavingItem["status"]) =>
    data.items.filter((i) => i.status === s).sort((a, b) => b.saving_year_cents - a.saving_year_cents);
  const open = by("open");
  const requested = by("switched");
  const dismissed = by("dismissed");
  if (data.items.length === 0) {
    return <p className="rounded-2xl border border-dashed border-border p-5 text-sm text-muted-foreground">{t("offers.emptyCuts")}</p>;
  }
  return (
    <div className="flex min-w-0 flex-col gap-8">
      {open.length > 0 ? (
        <Group title={t("offers.group.open")} items={open} onChanged={onChanged} messages={messages} />
      ) : (
        <p className="rounded-2xl border border-dashed border-border p-5 text-sm text-muted-foreground">{t("offers.emptyOpen")}</p>
      )}
      {requested.length > 0 && <Group title={t("offers.group.requested")} items={requested} onChanged={onChanged} messages={messages} />}
      {dismissed.length > 0 && <Group title={t("offers.group.dismissed")} items={dismissed} onChanged={onChanged} messages={messages} />}
    </div>
  );
}
