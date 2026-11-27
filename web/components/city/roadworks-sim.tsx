"use client";

import { Construction, ParkingSquare, Send } from "lucide-react";
import { useEffect, useId, useState } from "react";

import { LoadError } from "@/components/load-error";
import { btn } from "@/components/personal/ui";
import { TableFrame } from "@/components/reports/shared";
import { Skeleton } from "@/components/section";
import {
  cityPaths,
  DEFAULT_WORKS,
  type Roadworks,
  requestBridge,
  type WorksScenario,
} from "@/lib/city-api";
import { formatRate } from "@/lib/financing-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";
import { MoreDetails } from "@/components/ui/decision";

function useDebounced<T>(value: T, ms: number) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const id = window.setTimeout(() => setV(value), ms);
    return () => window.clearTimeout(id);
  }, [value, ms]);
  return v;
}

function span(s: WorksScenario, locale: string) {
  return `${formatDate(s.start, locale)} – ${formatDate(s.end, locale)}`;
}

/** For the Municipality: move a planned works item and see what it does to the street's cash. */
export function RoadworksSimulator() {
  const { t, lang, locale } = useI18n();
  const uid = useId();
  const [worksId, setWorksId] = useState(DEFAULT_WORKS);
  const [shift, setShift] = useState(0);
  const debounced = useDebounced(shift, 250);
  const sim = useApi<Roadworks>(cityPaths.roadworks(lang, worksId, debounced));
  const data = sim.data;
  const money = (c: number) => formatMoney(c, locale);

  return (
    <div
      className="min-w-0 rounded-2xl border border-border bg-card p-5 sm:p-6"
      data-testid="roadworks-sim"
    >
      <h3 className="inline-flex items-center gap-2 text-lg font-semibold text-ink">
        <Construction aria-hidden className="size-5" strokeWidth={1.8} />
        {t("city.sim.title")}
      </h3>
      <p className="mt-1 max-w-3xl text-sm text-muted-foreground">
        {t("city.sim.subtitle")}
      </p>

      {sim.error && !data ? (
        <div className="mt-3">
          <LoadError error={sim.error} onRetry={sim.refresh} />
        </div>
      ) : !data ? (
        <Skeleton className="mt-3 h-72" />
      ) : (
        <div
          className={cn(
            "mt-4 space-y-5 transition-opacity",
            sim.loading && "opacity-80",
          )}
          aria-busy={sim.loading}
        >
          <div className="grid gap-4 md:grid-cols-2">
            <div className="min-w-0">
              <label
                htmlFor={`${uid}-works`}
                className="text-sm font-medium text-ink"
              >
                {t("city.sim.works")}
              </label>
              <select
                id={`${uid}-works`}
                value={worksId}
                onChange={(e) => {
                  setWorksId(e.target.value);
                  setShift(0);
                }}
                className="mt-1 min-h-11 w-full rounded-xl border border-input bg-card px-3 text-sm text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris"
              >
                {data.works.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name} ({formatDate(w.start, locale)} –{" "}
                    {formatDate(w.end, locale)})
                  </option>
                ))}
              </select>
              <p className="mt-1 text-xs text-muted-foreground">
                {data.works.find((w) => w.id === worksId)?.place} ·{" "}
                {data.source}
              </p>
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <label
                  htmlFor={`${uid}-shift`}
                  className="text-sm font-medium text-ink"
                >
                  {t("city.sim.move")}
                </label>
                <output
                  htmlFor={`${uid}-shift`}
                  className="text-sm font-semibold tabular-nums text-ink"
                  data-testid="sim-shift"
                >
                  {shift === 0
                    ? t("city.sim.asPlanned")
                    : t("city.sim.weeks", { n: shift })}
                </output>
              </div>
              <input
                id={`${uid}-shift`}
                type="range"
                min={data.shift_min}
                max={data.shift_max}
                step={1}
                value={shift}
                onChange={(e) => setShift(Number(e.target.value))}
                className="mt-2 w-full accent-[#1b6a60]"
                aria-valuetext={
                  shift === 0
                    ? t("city.sim.asPlanned")
                    : t("city.sim.weeks", { n: shift })
                }
              />
              {data.best.shift_weeks !== shift &&
                data.best.below_buffer <= data.moved.below_buffer && (
                  <button
                    type="button"
                    className={cn(btn.link, "mt-1")}
                    onClick={() => setShift(data.best.shift_weeks)}
                  >
                    {t("city.sim.useBest", {
                      n: data.best.shift_weeks,
                      dates: span(data.best, locale),
                    })}
                  </button>
                )}
            </div>
          </div>

          <Compare data={data} />
          <p
            className="max-w-3xl border-l-2 border-verdigris pl-3 text-ink"
            data-testid="sim-insight"
          >
            {data.insight}
          </p>

            <StreetBridge
              data={data}
              worksId={worksId}
              shift={debounced}
              onSent={() => void sim.refresh()}
            />
          <MoreDetails summary={t("city.sim.more")}>
          <TableFrame label={t("city.sim.tableLabel")}>
            <table className="w-full min-w-[36rem] text-left text-sm">
              <caption className="sr-only">{t("city.sim.tableLabel")}</caption>
              <thead className="text-muted-foreground">
                <tr className="border-b border-border">
                  <th scope="col" className="px-2 py-2 font-medium">
                    {t("city.muni.street")}
                  </th>
                  <th scope="col" className="px-2 py-2 text-right font-medium">
                    {t("city.sim.col.footfall")}
                  </th>
                  <th scope="col" className="px-2 py-2 text-right font-medium">
                    {t("city.sim.col.planned")}
                  </th>
                  <th scope="col" className="px-2 py-2 text-right font-medium">
                    {t("city.sim.col.moved")}
                  </th>
                  <th scope="col" className="px-2 py-2 text-right font-medium">
                    {t("city.sim.col.sales")}
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.streets.map((s) => (
                  <tr
                    key={s.id}
                    className="border-b border-border last:border-0"
                  >
                    <th
                      scope="row"
                      className="px-2 py-2 font-semibold text-ink"
                    >
                      {s.name}
                      <span className="block text-xs font-normal text-muted-foreground">
                        {t("city.muni.businesses", { n: s.businesses })}
                        {s.is_your_street && ` · ${t("city.muni.yours")}`}
                      </span>
                    </th>
                    <td className="px-2 py-2 text-right tabular-nums">
                      {s.footfall_index}
                    </td>
                    <td className="px-2 py-2 text-right tabular-nums">
                      {s.planned.below_buffer}
                    </td>
                    <td className="px-2 py-2 text-right tabular-nums">
                      {s.moved.below_buffer}
                    </td>
                    <td className="px-2 py-2 text-right tabular-nums">
                      {money(s.moved.sales_at_risk_cents)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableFrame>
          <p className="text-sm text-muted-foreground">
            {t("city.sim.kNote", { k: data.k_min })}
            {data.groups_hidden > 0 &&
              ` ${t("city.sim.hidden", { count: data.groups_hidden })}`}
          </p>

          <div className="mt-5 grid gap-5 lg:grid-cols-2">
            <div className="min-w-0 rounded-xl bg-muted p-4">
              <h4 className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink">
                <ParkingSquare
                  aria-hidden
                  className="size-4"
                  strokeWidth={1.8}
                />
                {t("city.sim.parking")}
              </h4>
              <ul className="mt-2 space-y-1 text-sm text-ink">
                {data.car_parks.map((c) => (
                  <li key={c.name}>
                    {c.url ? (
                      <a
                        href={c.url}
                        target="_blank"
                        rel="noreferrer"
                        className="font-medium underline underline-offset-2"
                      >
                        {c.name}
                      </a>
                    ) : (
                      c.name
                    )}{" "}
                    · {t("city.sim.metres", { m: c.distance_m })}
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-xs text-muted-foreground">
                {t("city.sim.openData", {
                  licence: data.car_parks_source.licence,
                  date: formatDate(
                    data.car_parks_source.fetched,
                    locale,
                    "long",
                  ),
                })}
              </p>
            </div>
            <Closures data={data} />
          </div>
          </MoreDetails>
        </div>
      )}
    </div>
  );
}

function Compare({ data }: { data: Roadworks }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  const p = data.planned;
  const m = data.moved;
  const rows: {
    key: string;
    label: string;
    a: number;
    b: number;
    fmt: (n: number) => string;
  }[] = [
    {
      key: "below",
      label: t("city.sim.row.below"),
      a: p.below_buffer,
      b: m.below_buffer,
      fmt: String,
    },
    {
      key: "pushed",
      label: t("city.sim.row.pushed"),
      a: p.pushed_below,
      b: m.pushed_below,
      fmt: String,
    },
    {
      key: "sales",
      label: t("city.sim.row.sales"),
      a: p.sales_at_risk_cents,
      b: m.sales_at_risk_cents,
      fmt: money,
    },
    {
      key: "bridge",
      label: t("city.sim.row.bridge"),
      a: p.bridge_cents,
      b: m.bridge_cents,
      fmt: money,
    },
  ];
  return (
    <div className="min-w-0">
      <dl
        className="grid min-w-0 gap-3 sm:grid-cols-2"
        data-testid="sim-compare"
      >
        {rows.map((r) => {
          const better = r.b < r.a;
          const worse = r.b > r.a;
          return (
            <div
              key={r.key}
              className="min-w-0 rounded-xl border border-border bg-card p-3"
            >
              <dt className="text-sm break-words hyphens-auto text-muted-foreground">{r.label}</dt>
              <dd className="mt-1 flex flex-wrap items-baseline gap-x-2">
                <span className="text-sm text-muted-foreground tabular-nums">
                  <span className="sr-only">{t("city.sim.asPlanned")}: </span>
                  {r.fmt(r.a)}
                </span>
                <span aria-hidden className="text-muted-foreground">
                  →
                </span>
                <span
                  className={cn(
                    "text-lg font-semibold tabular-nums",
                    better
                      ? "text-verdigris-deep"
                      : worse
                        ? "text-carob-deep"
                        : "text-ink",
                  )}
                >
                  <span className="sr-only">
                    {t("city.sim.movedTo", { dates: span(m, locale) })}:{" "}
                  </span>
                  <span data-testid={`sim-${r.key}`}>{r.fmt(r.b)}</span>
                </span>
              </dd>
            </div>
          );
        })}
      </dl>
      <p className="mt-2 text-xs text-muted-foreground">
        {t("city.sim.dates", {
          planned: span(p, locale),
          moved: span(m, locale),
        })}
      </p>
    </div>
  );
}

function StreetBridge({
  data,
  worksId,
  shift,
  onSent,
}: {
  data: Roadworks;
  worksId: string;
  shift: number;
  onSent: () => void;
}) {
  const { t, locale } = useI18n();
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error>();
  const sent = data.requests.filter((r) => r.audience === "street");
  const m = data.moved;

  async function send() {
    setBusy(true);
    setError(undefined);
    try {
      await requestBridge(worksId, shift, "street");
      setConfirm(false);
      onSent();
    } catch (e) {
      setError(e as Error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className="min-w-0 rounded-xl border border-ink/20 bg-card p-4"
      aria-live="polite"
    >
      <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
        {t("city.partner.boc")}
      </p>
      <h4 className="mt-1 text-sm font-semibold text-ink">
        {t("city.sim.bridgeTitle")}
      </h4>
      <p className="mt-1 text-sm text-ink">
        {m.below_buffer > 0
          ? t("city.sim.bridgeBody", {
              amount: formatMoney(m.bridge_cents, locale),
              n: m.below_buffer,
              dates: span(m, locale),
            })
          : t("city.sim.bridgeNone")}
      </p>
      {sent.map((r) => (
        <p
          key={r.ref}
          className="mt-2 text-sm font-semibold text-verdigris-deep"
          data-testid="street-bridge-sent"
        >
          {t("city.sim.bridgeSent", {
            ref: r.ref,
            n: r.businesses,
            amount: formatMoney(r.amount_cents, locale),
          })}
        </p>
      ))}
      {m.below_buffer > 0 &&
        (confirm ? (
          <div
            role="group"
            aria-label={t("city.sim.bridgeButton")}
            className="mt-3"
          >
            <p className="text-sm text-ink">{t("city.sim.bridgeConfirm")}</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <button
                type="button"
                className={btn.primary}
                disabled={busy}
                onClick={() => void send()}
              >
                {busy ? t("city.owe.sending") : t("city.sim.bridgeSend")}
              </button>
              <button
                type="button"
                className={btn.secondary}
                disabled={busy}
                onClick={() => setConfirm(false)}
              >
                {t("city.owe.cancel")}
              </button>
            </div>
            {error && (
              <div className="mt-2">
                <LoadError error={error} onRetry={() => void send()} />
              </div>
            )}
          </div>
        ) : (
          <button
            type="button"
            className={cn(btn.secondary, "mt-3")}
            onClick={() => setConfirm(true)}
          >
            <Send aria-hidden className="size-4" strokeWidth={1.8} />
            {t("city.sim.bridgeButton")}
          </button>
        ))}
    </div>
  );
}

/** For the shop: the Bank of Cyprus roadworks bridge when planned works touch its street. */
export function ShopRoadworksOffer() {
  const { t, lang, locale } = useI18n();
  const sim = useApi<Roadworks>(cityPaths.roadworks(lang, DEFAULT_WORKS, 0));
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error>();
  const offer = sim.data?.shop_offer;
  if (!sim.data || !offer) return null;
  const sent = sim.data.requests.filter((r) => r.audience === "shop");
  const works = sim.data.works.find((w) => w.id === sim.data?.selected);
  const money = (c: number) => formatMoney(c, locale);

  async function send() {
    setBusy(true);
    setError(undefined);
    try {
      await requestBridge(DEFAULT_WORKS, 0, "shop");
      setConfirm(false);
      void sim.refresh();
    } catch (e) {
      setError(e as Error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section
      aria-labelledby="shop-bridge"
      className="min-w-0 rounded-2xl border border-border bg-card p-5 sm:p-6"
      data-testid="shop-bridge"
      aria-live="polite"
    >
      <span className="inline-flex items-center rounded-full bg-ink px-2 py-0.5 text-xs font-semibold text-white">
        {t("city.partner.boc")}
      </span>
      <h2 id="shop-bridge" className="mt-2 text-base font-semibold text-ink">
        {t("city.shopBridge.title", {
          works: works?.name ?? "",
          dates: `${formatDate(offer.start, locale)} – ${formatDate(offer.end, locale)}`,
        })}
      </h2>
      <p className="mt-1 max-w-3xl text-sm text-muted-foreground">
        {t("city.shopBridge.body", {
          lost: money(offer.lost_sales_cents),
          product: lang === "el" ? t("city.shopBridge.product") : offer.product,
          amount: money(offer.amount_cents),
          months: offer.term_months,
          monthly: money(offer.monthly_cents),
        })}
      </p>
      <MoreDetails summary={t("ui.details")} className="mt-1">
        <p className="text-sm text-muted-foreground">{t("city.shopBridge.rate", { apr: formatRate(offer.apr, locale) })}</p>
      </MoreDetails>
      {sent.length > 0 ? (
        <p
          className="mt-2 text-sm font-semibold text-verdigris-deep"
          data-testid="shop-bridge-sent"
        >
          {t("city.shopBridge.sent", { ref: sent[sent.length - 1].ref })}
        </p>
      ) : confirm ? (
        <div
          role="group"
          aria-label={t("city.shopBridge.button")}
          className="mt-3"
        >
          <p className="text-sm text-ink">{t("city.shopBridge.confirm")}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <button
              type="button"
              className={btn.primary}
              disabled={busy}
              onClick={() => void send()}
            >
              {busy ? t("city.owe.sending") : t("city.shopBridge.send")}
            </button>
            <button
              type="button"
              className={btn.secondary}
              disabled={busy}
              onClick={() => setConfirm(false)}
            >
              {t("city.owe.cancel")}
            </button>
          </div>
          {error && (
            <div className="mt-2">
              <LoadError error={error} onRetry={() => void send()} />
            </div>
          )}
        </div>
      ) : (
        <button
          type="button"
          className={cn(btn.secondary, "mt-3")}
          onClick={() => setConfirm(true)}
        >
          {t("city.shopBridge.button")}
        </button>
      )}
    </section>
  );
}

function Closures({ data }: { data: Roadworks }) {
  const { t, locale } = useI18n();
  return (
    <div className="min-w-0 rounded-xl bg-muted p-4 lg:col-span-2" data-testid="sim-closures">
      <h4 className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink">
        <Construction aria-hidden className="size-4" strokeWidth={1.8} />
        {t("city.sim.closures", { n: data.closures_total })}
      </h4>
      <p className="mt-1 text-sm text-ink">
        {data.closures.length
          ? data.closures.map((c) => `${c.street} (${t("city.sim.metres", { m: c.distance_m })})`).join(" · ")
          : t("city.live.noneNear")}
      </p>
      <p className="mt-1 text-xs text-muted-foreground">
        {t("city.live.closuresSource", { licence: data.closures_source.licence, date: formatDate(data.closures_source.fetched, locale, "long") })}
      </p>
    </div>
  );
}
