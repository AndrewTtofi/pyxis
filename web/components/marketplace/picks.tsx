"use client";

import { ChevronRight, Sparkles, Store } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { LoadError } from "@/components/load-error";
import { ListingCard } from "@/components/marketplace/marketplace-offers";
import { btn, useMoney } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { ShowMore } from "@/components/ui/show-more";
import { useI18n } from "@/lib/i18n";
import { pick } from "@/lib/personal-api";
import { type PickItem, type Picks, picksPaths } from "@/lib/picks-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

/** Keep what's on screen while the list refreshes: a pick just ordered stays (showing "Ordered")
 * instead of vanishing, and new picks join at the end. */
function useStablePicks(items: PickItem[] | undefined) {
  const [shown, setShown] = useState<PickItem[] | null>(null);
  const [seen, setSeen] = useState<PickItem[] | undefined>(undefined);
  if (items && items !== seen) {
    setSeen(items);
    const fresh = new Map(items.map((x) => [x.id, x]));
    const kept = (shown ?? []).map((x) => fresh.get(x.id) ?? x);
    const keptIds = new Set(kept.map((x) => x.id));
    setShown([...kept, ...items.filter((x) => !keptIds.has(x.id))]);
  }
  return shown;
}

/** The "why" under each pick: what the person already pays for, then what the item is good for. */
function PickWhy({ x }: { x: PickItem }) {
  const { lang } = useI18n();
  return (
    <>
      <p className="mt-0.5 flex gap-1.5 text-base text-ink" data-testid="pick-why">
        <Sparkles aria-hidden className="mt-1 size-4 shrink-0 text-verdigris-deep" />
        <span>{pick(x, "why", lang)}</span>
      </p>
      {x.reason && <p className="mt-0.5 text-base text-muted-foreground">{pick(x, "reason", lang)}</p>}
    </>
  );
}

/** /personal/offers#picks: Jinius Marketplace items picked from the person's interests, each with
 * the usual buy flow (cash, Bank of Cyprus instalments or a smart loan). */
export function PicksForYou() {
  const { t, lang } = useI18n();
  const { data, error, refresh } = useApi<Picks>(picksPaths.picks());
  const items = useStablePicks(data?.items);
  const [interest, setInterest] = useState<string | null>(null);
  if (error && !data) return <LoadError error={error} onRetry={refresh} />;
  if (!data || !items) return <Skeleton className="h-96 rounded-2xl" />;
  const note = interest ? data.interests.find((i) => i.key === interest) : undefined;
  const list = interest ? items.filter((x) => x.interest === interest) : items;
  return (
    <section aria-labelledby="picks-title" className="min-w-0" data-testid="picks">
      <h2 id="picks-title" className="flex items-center gap-2 text-xl font-semibold text-ink">
        <Store aria-hidden className="size-5 text-verdigris-deep" />
        {t("picks.title")}
      </h2>
      <p className="mt-1 text-base text-muted-foreground">{t("picks.subtitle")}</p>
      {items.length === 0 ? (
        <p className="mt-4 rounded-2xl border border-dashed border-border p-5 text-base text-muted-foreground">{t("picks.empty")}</p>
      ) : (
        <>
          <div role="group" aria-label={t("picks.filter.label")} className="mt-4 flex gap-2 overflow-x-auto p-1">
            {[{ key: null as string | null, label: t("picks.filter.all") }, ...data.interests.map((i) => ({ key: i.key as string | null, label: pick(i, "label", lang) }))].map((f) => (
              <button
                key={f.key ?? "all"}
                type="button"
                aria-pressed={interest === f.key}
                onClick={() => setInterest(f.key)}
                className={cn(
                  "min-h-11 shrink-0 rounded-full border px-4 text-base font-medium whitespace-nowrap transition-colors",
                  "focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris",
                  interest === f.key ? "border-ink bg-ink text-white" : "border-border bg-card text-ink hover:bg-muted",
                )}
              >
                {f.label}
              </button>
            ))}
          </div>
          {note?.note && <p className="mt-3 rounded-xl bg-carob-soft p-3 text-base text-ink">{pick(note, "note", lang)}</p>}
          <ShowMore
            key={interest ?? "all"}
            items={list}
            pageSize={2}
            getKey={(x) => x.id}
            className="mt-4 grid gap-3"
            label={t("picks.title")}
            render={(x) => <ListingCard x={x} why={<PickWhy x={x} />} />}
          />
          <p className="mt-3 text-sm text-muted-foreground">{pick(data, "source_note", lang)}</p>
        </>
      )}
    </section>
  );
}

/** A short teaser on the personal home: the first two picks and a link to all of them. */
export function PicksTeaser({ className }: { className?: string }) {
  const { t, lang } = useI18n();
  const money = useMoney();
  const { data } = useApi<Picks>(picksPaths.picks(2));
  if (!data || data.items.length === 0) return null;
  return (
    <section aria-labelledby="picks-teaser" className={cn("min-w-0 rounded-2xl border border-verdigris/40 bg-accent/40 px-5 pt-4 pb-1", className)} data-testid="picks-teaser">
      <h2 id="picks-teaser" className="flex items-center gap-2 text-lg font-semibold text-ink">
        <Store aria-hidden className="size-5 shrink-0 text-verdigris-deep" />
        {t("picks.teaser.title")}
      </h2>
      {/* Why once (the first pick's), then the picks themselves. */}
      <p className="mt-1 text-base text-muted-foreground">{pick(data.items[0], "why", lang)}</p>
      <ul className="mt-1 list-disc pl-5 text-base text-ink">
        {data.items.map((x) => (
          <li key={x.id}>{t("picks.teaser.item", { title: pick(x, "title", lang), amount: money(x.total_cents) })}</li>
        ))}
      </ul>
      <Link href="/personal/offers#picks" className={btn.link}>
        {t("picks.teaser.all")}
        <ChevronRight aria-hidden className="size-4" />
      </Link>
    </section>
  );
}
