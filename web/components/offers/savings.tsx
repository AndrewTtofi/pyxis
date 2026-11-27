"use client";

import { Check, CircleCheck, Send } from "lucide-react";
import { useState } from "react";

import { TenderTimeline } from "@/components/jinius/tender-timeline";
import { btn, useMoney } from "@/components/personal/ui";
import { MobileDisclosure } from "@/components/ui/mobile-disclosure";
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
    <section aria-labelledby="offers-hero" className="relative overflow-hidden rounded-3xl bg-ink p-6 text-white sm:p-8">
      <div className="relative min-w-0">
        {any ? (
          <>
            <h2 id="offers-hero" className="min-w-0">
              <span className="block text-5xl font-semibold tracking-tight text-copper-light tabular-nums sm:text-6xl">
                {money(keep)}
              </span>
              <span className="mt-1 block text-xl font-medium text-balance text-white sm:text-2xl">{t("offers.hero.label")}</span>
            </h2>
            <p className="mt-3 max-w-2xl text-white/80">
              {items.length === 1 ? t("offers.hero.swaps1") : t("offers.hero.swaps", { count: items.length })}
            </p>
            <div className="mt-6 max-w-2xl">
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
        <p className="mt-5 text-xs text-white/65">{t("offers.sourceNote")}</p>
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

  const yearCurrent = yearly(item.current, item.units_per_year);

  return (
    <li className={cn("min-w-0 rounded-2xl border border-border bg-card p-4 sm:p-5", item.status === "dismissed" && "opacity-75")}>
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <div className="min-w-0 flex-1 basis-60">
          <h3 className="font-semibold break-words text-ink">{tr(item.title, item.title_el, lang)}</h3>
          <p className="mt-0.5 text-sm text-muted-foreground">
            {text.product(item.current)}.{" "}
            {item.basis
              ? tr(item.basis, item.basis_el, lang)
              : t("offers.unitsYear", { units: item.units_per_year.toLocaleString(locale) })}
          </p>
        </div>
        <div className="w-full shrink-0 sm:w-48">
          <p className="flex flex-wrap items-baseline justify-between gap-x-3 sm:block">
            <span className="block text-lg font-semibold text-copper-deep tabular-nums sm:text-right">
              {t("offers.perYear", { amount: money(item.saving_year_cents) })}
            </span>
            <span className="text-xs text-muted-foreground sm:hidden">
              {t("offers.pct", { pct: item.saving_pct.toLocaleString(locale, { maximumFractionDigits: 1 }) })}
            </span>
          </p>
          <SplitBar today={yearCurrent} after={yearCurrent - item.saving_year_cents} className="mt-1.5" />
          <p className="mt-1 hidden text-xs text-muted-foreground sm:block sm:text-right">
            {t("offers.pct", { pct: item.saving_pct.toLocaleString(locale, { maximumFractionDigits: 1 }) })}
          </p>
        </div>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2 sm:mt-4">
        <Side label={t("offers.today")} offer={item.current} item={item} />
        <Side label={t("offers.switchTo")} offer={c} item={item} isNew />
      </div>

      <div className="mt-3 flex flex-wrap items-start justify-between gap-x-6 gap-y-3 sm:mt-4">
        <div className="min-w-0 flex-1 basis-64">
          {/* Phones: the checklist behind a disclosure; wider screens: always shown */}
          {reasons.length > 0 ? (
            <MobileDisclosure
              summary={t("offers.matchWhy")}
              desktopTitle={<p className="text-sm font-semibold text-ink">{t("offers.match")}</p>}
            >
              <Reasons reasons={reasons} />
            </MobileDisclosure>
          ) : (
            <p className="hidden text-sm font-semibold text-ink sm:block">{t("offers.match")}</p>
          )}
          <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
            <OfferFacts offer={c} />
            <JiniusTag offer={c} />
          </div>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-border pt-3 sm:mt-4 sm:pt-4">
        {item.status === "switched" ? (
          <div role="status" className="min-w-0">
            <p className="inline-flex max-w-full items-center gap-1.5 rounded-full bg-accent px-3 py-1 text-sm font-semibold text-verdigris-deep">
              <Send aria-hidden className="size-3.5 shrink-0" />
              <span className="min-w-0 break-words">{t("offers.status.switched")}</span>
            </p>
            {messages.get(item.id) && <p className="mt-1.5 text-sm break-words text-ink">{messages.get(item.id)}</p>}
          </div>
        ) : item.status === "dismissed" ? (
          <span role="status" className="text-sm font-semibold text-muted-foreground">
            {t("offers.status.dismissed")}
          </span>
        ) : state === "confirm" ? (
          <div className="w-full rounded-xl bg-limestone p-3">
            <p className="text-sm break-words text-ink">
              {t("offers.askConfirm", {
                supplier: c.supplier,
                price: money(c.unit_price_cents, { precise: true }),
                unit: text.unit(c),
              })}
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <button type="button" className={btn.primary} onClick={() => void decide("switch")}>
                <Check aria-hidden className="size-4" />
                {t("offers.confirm")}
              </button>
              <button type="button" className={btn.ghost} onClick={() => setState("idle")}>
                {t("offers.cancel")}
              </button>
            </div>
          </div>
        ) : (
          <>
            <button type="button" className={btn.primary} disabled={state === "busy"} onClick={() => setState("confirm")}>
              {t("offers.ask")}
            </button>
            <button type="button" className={btn.ghost} disabled={state === "busy"} onClick={() => void decide("dismiss")}>
              {t("offers.dismiss")}
            </button>
          </>
        )}
        {state === "error" && (
          <p role="alert" className="w-full text-sm text-shortfall">
            {t("offers.failed", { reason: error })}
          </p>
        )}
      </div>
      {item.status === "switched" && <TenderTimeline savingId={item.id} />}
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
        <Group title={t("offers.group.open")} note={t("offers.group.openNote")} items={open} onChanged={onChanged} messages={messages} />
      ) : (
        <p className="rounded-2xl border border-dashed border-border p-5 text-sm text-muted-foreground">{t("offers.emptyOpen")}</p>
      )}
      {requested.length > 0 && <Group title={t("offers.group.requested")} items={requested} onChanged={onChanged} messages={messages} />}
      {dismissed.length > 0 && <Group title={t("offers.group.dismissed")} items={dismissed} onChanged={onChanged} messages={messages} />}
    </div>
  );
}
