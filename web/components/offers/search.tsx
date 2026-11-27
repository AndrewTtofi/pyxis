"use client";

import { ArrowDown, ArrowUp, ArrowUpDown, Search } from "lucide-react";
import Link from "next/link";
import { useEffect, useId, useMemo, useRef, useState } from "react";

import { LoadError } from "@/components/load-error";
import { MarketplaceOffers } from "@/components/marketplace/marketplace-offers";
import { btn, useMoney } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { Paginated } from "@/components/ui/paginated";
import { useI18n } from "@/lib/i18n";
import { loansHref } from "@/lib/loans-api";
import type { Messages } from "@/lib/messages/en";
import { type OfferWorkspace, type SavingItem, type SearchResponse, type SearchResult, offersApi, tr } from "@/lib/offers-api";
import { cn } from "@/lib/utils";

import { JiniusTag, QualitySpecs, useOfferText } from "./parts";

const SPREAD_MIN_CENTS = 30_000; // offer smart loans only for purchases from €300

type Category = { label: keyof Messages; q: string };
const CATEGORIES: Record<OfferWorkspace, Category[]> = {
  business: [
    { label: "offers.cat.flour", q: "flour" },
    { label: "offers.cat.butter", q: "butter" },
    { label: "offers.cat.sugar", q: "sugar" },
    { label: "offers.cat.packaging", q: "packaging" },
    { label: "offers.cat.ovens", q: "oven" },
    { label: "offers.cat.mixers", q: "mixer" },
    { label: "offers.cat.cardFees", q: "card fees" },
  ],
  personal: [
    { label: "offers.cat.laptops", q: "laptop" },
    { label: "offers.cat.phones", q: "phone" },
    { label: "offers.cat.mobile", q: "mobile plan" },
    { label: "offers.cat.home", q: "home insurance" },
    { label: "offers.cat.car", q: "car insurance" },
    { label: "offers.cat.groceries", q: "groceries" },
  ],
};

type SortKey = "price" | "delivery" | "rating";
type Sort = { key: SortKey; dir: "asc" | "desc" };

function sortValue(o: SearchResult, key: SortKey) {
  if (key === "price") return o.unit_price_cents;
  if (key === "delivery") return o.delivery_days ?? Number.POSITIVE_INFINITY;
  return o.rating ?? 0;
}

/** A sortable column header: a button inside the th, with aria-sort on the th. */
function SortHeader({ label, k, sort, onSort, align = "left" }: { label: string; k: SortKey; sort: Sort; onSort: (k: SortKey) => void; align?: "left" | "right" }) {
  const { t } = useI18n();
  const on = sort.key === k;
  const Icon = on ? (sort.dir === "asc" ? ArrowUp : ArrowDown) : ArrowUpDown;
  return (
    <th scope="col" aria-sort={on ? (sort.dir === "asc" ? "ascending" : "descending") : "none"} className={cn("px-3 py-2 font-medium", align === "right" && "text-right")}>
      <button
        type="button"
        onClick={() => onSort(k)}
        title={t("offers.sortBy", { column: label })}
        className={cn(
          "inline-flex min-h-11 items-center gap-1 rounded px-1 -mx-1 hover:text-ink focus-visible:outline-2 focus-visible:outline-verdigris",
          on && "text-ink",
        )}
      >
        {label}
        <Icon aria-hidden className="size-3.5" />
      </button>
    </th>
  );
}

/** "per sack"; nothing for one-off items sold as a single unit. */
function Unit({ o }: { o: SearchResult }) {
  const text = useOfferText();
  if (o.unit === "unit") return null;
  return <span className="block text-xs text-muted-foreground">{text.unit(o)}</span>;
}

function Badges({ o, same }: { o: SearchResult; same: boolean }) {
  const { t } = useI18n();
  return (
    <>
      {o.best && <span className="shrink-0 rounded-full bg-ink px-2 py-0.5 text-xs font-semibold text-white">{t("offers.best")}</span>}
      {same && (
        <span className="shrink-0 rounded-full bg-accent px-2 py-0.5 text-xs font-semibold text-verdigris-deep">{t("offers.sameQuality")}</span>
      )}
    </>
  );
}

/** "Compare prices": search the catalogue; a sortable table on desktop, stacked rows on phones. */
export function CompareSearch({ side, swaps }: { side: OfferWorkspace; swaps: SavingItem[] }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const text = useOfferText();
  const id = useId();
  const [q, setQ] = useState("");
  const [active, setActive] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [res, setRes] = useState<SearchResponse | null>(null);
  const [focus, setFocus] = useState<string | null>(null);
  const [sort, setSort] = useState<Sort>({ key: "price", dir: "asc" });
  const seq = useRef(0);

  const run = async (query: string, chip: string | null = null) => {
    const term = query.trim();
    if (!term) return;
    const n = ++seq.current;
    setActive(chip);
    setBusy(true);
    setError(null);
    try {
      const r = await offersApi.search(term, side, lang);
      if (n === seq.current) {
        setRes(r);
        setSort({ key: "price", dir: "asc" });
      }
    } catch (e) {
      if (n === seq.current) setError(e as Error);
    } finally {
      if (n === seq.current) setBusy(false);
    }
  };

  // Open on the first category so the comparison is visible straight away.
  const first = CATEGORIES[side][0].q;
  useEffect(() => {
    // A link can ask for a search (e.g. the assistant's "Compare prices": ?q=laptop).
    const link = new URLSearchParams(window.location.search);
    const asked = link.get("q")?.trim().slice(0, 100);
    const chip = asked ? (CATEGORIES[side].find((c) => c.q === asked)?.q ?? null) : first;
    // ...and open one Jinius listing with the Bank of Cyprus instalments (&checkout=<listing id>).
    // eslint-disable-next-line react-hooks/set-state-in-effect -- read the link once per side
    setFocus(link.get("checkout"));
    void run(asked || first, chip);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per side, not on every render of run
  }, [side]);

  const sameIds = useMemo(() => new Set(swaps.filter((s) => s.same_quality).map((s) => s.candidate.id)), [swaps]);
  const rows = useMemo(() => {
    const list = [...(res?.results ?? [])];
    list.sort((a, b) => {
      const d = sortValue(a, sort.key) - sortValue(b, sort.key);
      return (sort.dir === "asc" ? d : -d) || a.unit_price_cents - b.unit_price_cents;
    });
    return list;
  }, [res, sort]);
  const cheapest = rows.length ? Math.min(...rows.map((r) => r.unit_price_cents)) : 0;
  const onSort = (k: SortKey) =>
    setSort((s) => (s.key === k ? { key: k, dir: s.dir === "asc" ? "desc" : "asc" } : { key: k, dir: k === "rating" ? "desc" : "asc" }));

  const delta = (o: SearchResult) =>
    o.unit_price_cents === cheapest ? t("offers.cheapest") : t("offers.vsCheapest", { amount: money(o.unit_price_cents - cheapest, { precise: o.unit_price_cents - cheapest < 10_000 }) });
  const days = (o: SearchResult) =>
    o.delivery_days == null || o.delivery_days === 0 ? "–" : o.delivery_days === 1 ? t("offers.day") : t("offers.days", { days: o.delivery_days });
  const rating = (o: SearchResult) => (o.rating == null ? "–" : o.rating.toLocaleString(locale, { maximumFractionDigits: 1 }));
  const price = (o: SearchResult) => money(o.unit_price_cents, { precise: o.unit_price_cents < 100_000 });

  return (
    <section aria-labelledby={`${id}-title`} className="min-w-0 rounded-2xl border border-border bg-card p-5 sm:p-6">
      <h2 id={`${id}-title`} className="text-lg font-semibold text-ink">
        {t("offers.search.title")}
      </h2>
      <form
        role="search"
        onSubmit={(e) => {
          e.preventDefault();
          void run(q);
        }}
        className="mt-3"
      >
        <label htmlFor={`${id}-q`} className="block text-sm text-muted-foreground">
          {t("offers.search.label")}
        </label>
        <div className="mt-1.5 flex gap-2">
          <div className="relative min-w-0 flex-1">
            <Search aria-hidden className="pointer-events-none absolute top-1/2 left-3.5 size-4.5 -translate-y-1/2 text-muted-foreground" />
            <input
              id={`${id}-q`}
              type="search"
              value={q}
              maxLength={100}
              onChange={(e) => setQ(e.target.value)}
              placeholder={t(side === "business" ? "offers.search.placeholder.business" : "offers.search.placeholder.personal")}
              className="h-12 w-full min-w-0 rounded-xl border border-input bg-limestone pr-3 pl-10 text-base text-ink placeholder:text-muted-foreground focus-visible:bg-card focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris"
            />
          </div>
          <button type="submit" className={cn(btn.primary, "h-12")} disabled={busy || !q.trim()}>
            {busy ? t("offers.search.searching") : t("offers.search.button")}
          </button>
        </div>
      </form>
      <div role="group" aria-label={t("offers.search.categories")} className="mt-3 flex flex-wrap gap-1.5">
        {CATEGORIES[side].map((c) => {
          const on = active === c.q;
          return (
            <button
              key={c.q}
              type="button"
              aria-pressed={on}
              disabled={busy && on}
              onClick={() => {
                setQ("");
                void run(c.q, c.q);
              }}
              className={cn(
                "inline-flex min-h-11 items-center rounded-full px-3.5 text-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris",
                on ? "border border-ink bg-ink text-white" : "border border-border bg-card text-ink hover:bg-limestone",
              )}
            >
              {t(c.label)}
            </button>
          );
        })}
      </div>

      <div className="mt-6" aria-live="polite" aria-busy={busy}>
        {error && <LoadError error={error} onRetry={() => void run(q || first, active)} />}
        {busy && !res && <Skeleton className="h-64" />}
        {!busy && !res && !error && <p className="text-sm text-muted-foreground">{t("offers.search.start")}</p>}
        {res && (
          <div className={busy ? "opacity-60 transition-opacity" : undefined}>
            {side === "personal" && <MarketplaceOffers query={res.query} focus={focus} className="mb-5" />}
            <p className="text-sm font-medium text-ink">
              {rows.length > 0
                ? t("offers.search.results", { count: rows.length, query: res.query })
                : t("offers.search.none", { query: res.query })}
            </p>

            {rows.length > 0 && (
              <Paginated key={res.query} items={rows} pageSize={3}>
                {(page) => (
                  <>
                {/* Desktop: a comparison table */}
                <div className="mt-3 hidden overflow-x-auto md:block">
                  <table className="w-full min-w-[44rem] border-collapse text-sm">
                    <caption className="sr-only">{t("offers.search.results", { count: rows.length, query: res.query })}</caption>
                    <thead>
                      <tr className="border-b border-border text-left text-muted-foreground">
                        <th scope="col" className="px-3 py-2 font-medium">{t("offers.col.offer")}</th>
                        <th scope="col" className="px-3 py-2 font-medium">{t("offers.col.quality")}</th>
                        <SortHeader label={t("offers.col.delivery")} k="delivery" sort={sort} onSort={onSort} />
                        <SortHeader label={t("offers.col.rating")} k="rating" sort={sort} onSort={onSort} />
                        <SortHeader label={t("offers.col.price")} k="price" sort={sort} onSort={onSort} align="right" />
                      </tr>
                    </thead>
                    <tbody>
                      {page.map((o) => (
                        <tr key={o.id} className={cn("border-b border-border align-top last:border-0", o.best && "bg-accent/50")}>
                          <td className="px-3 py-3">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="font-semibold text-ink">{text.product(o)}</span>
                              <Badges o={o} same={sameIds.has(o.id)} />
                            </div>
                            <p className="mt-0.5 text-muted-foreground">
                              {o.supplier}, {o.supplier_city}
                            </p>
                            <JiniusTag offer={o} className="mt-1" />
                          </td>
                          <td className="px-3 py-3">
                            <QualitySpecs offer={o} />
                          </td>
                          <td className="px-3 py-3 whitespace-nowrap text-ink">{days(o)}</td>
                          <td className="px-3 py-3 whitespace-nowrap text-ink tabular-nums">{rating(o)}</td>
                          <td className="px-3 py-3 text-right whitespace-nowrap">
                            <span className="block font-semibold text-ink tabular-nums">{price(o)}</span>
                            <Unit o={o} />
                            <span className={cn("mt-1 block text-xs tabular-nums", o.unit_price_cents === cheapest ? "font-semibold text-verdigris-deep" : "text-muted-foreground")}>
                              {delta(o)}
                            </span>
                            {side === "personal" && <SpreadLink offer={o} label={text.product(o)} />}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* Phones: stacked rows */}
                <ul className="mt-3 divide-y divide-border md:hidden">
                  {page.map((o) => (
                    <li key={o.id} className={cn("min-w-0 px-3 py-3.5", o.best && "rounded-xl bg-accent/50")}>
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="font-semibold break-words text-ink">{text.product(o)}</p>
                          <p className="text-sm break-words text-muted-foreground">
                            {o.supplier}, {o.supplier_city}
                          </p>
                        </div>
                        <p className="shrink-0 text-right">
                          <span className="block font-semibold text-ink tabular-nums">{price(o)}</span>
                          <Unit o={o} />
                        </p>
                      </div>
                      <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                        <Badges o={o} same={sameIds.has(o.id)} />
                        <JiniusTag offer={o} />
                      </div>
                      <QualitySpecs offer={o} className="mt-2" />
                      <p className="mt-2 flex flex-wrap gap-x-3 gap-y-0.5 text-sm text-muted-foreground">
                        <span>{t("offers.col.delivery")}: {days(o)}</span>
                        <span>{t("offers.col.rating")}: {rating(o)}</span>
                        <span className={o.unit_price_cents === cheapest ? "font-semibold text-verdigris-deep" : undefined}>{delta(o)}</span>
                      </p>
                      {side === "personal" && <SpreadLink offer={o} label={text.product(o)} />}
                    </li>
                  ))}
                </ul>
                  </>
                )}
              </Paginated>
            )}
            <p className="mt-4 text-xs text-muted-foreground">{tr(res.source_note, res.source_note_el, lang)}</p>
          </div>
        )}
      </div>
    </section>
  );
}

/** Smart loans: spread a bigger personal purchase with Bank of Cyprus (pre-approval flow). */
function SpreadLink({ offer, label }: { offer: SearchResult; label: string }) {
  const { t } = useI18n();
  if (offer.unit_price_cents < SPREAD_MIN_CENTS) return null;
  return (
    <Link
      href={loansHref("personal", { purpose: label, amount_cents: offer.unit_price_cents, merchant: offer.supplier, offer_id: offer.id })}
      className="mt-1.5 inline-flex min-h-11 items-center text-sm font-semibold text-verdigris-deep underline underline-offset-2 hover:no-underline focus-visible:outline-2 focus-visible:outline-verdigris"
    >
      {t("loans.entry.spread")}
    </Link>
  );
}
