"use client";

import { Bike, CalendarDays, Car, ExternalLink, Landmark, MapPin, Route, ShoppingBasket, SquareParking, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { LoadError } from "@/components/load-error";
import { btn, Panel } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { DecisionCard, MoreDetails } from "@/components/ui/decision";
import { PageTabs } from "@/components/ui/page-tabs";
import { ShowMore } from "@/components/ui/show-more";
import { payFee } from "@/lib/city-api";
import { cityLifePaths, type LocalShop, orderLocal, type Resident, type ResidentCard } from "@/lib/city-life-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { DATA_CHANGED_EVENT, useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { OweCity } from "./owe-city";

const CARD_ICON: Record<ResidentCard["kind"], LucideIcon> = {
  fees: Landmark,
  parking: SquareParking,
  route: Route,
  events: CalendarDays,
  transport: Bike,
  local: ShoppingBasket,
};

const changed = () => window.dispatchEvent(new Event(DATA_CHANGED_EVENT));

/** The resident's city cards as decisions: pay a city bill through Bank of Cyprus or order from a local shop on
 * Jinius (both ask "Do this now?" first and are audited), or open the detail. */
function Cards({ data, shown, onChanged }: { data: Resident; shown: number; onChanged: () => void }) {
  const { t, locale } = useI18n();
  const [done, setDone] = useState<Record<string, string>>({});
  const money = (c: number) => formatMoney(c, locale);

  const run = async (c: ResidentCard) => {
    if (!c.target_id) return;
    if (c.action === "pay_fee") {
      await payFee(c.target_id, "boc");
      setDone((d) => ({ ...d, [c.id]: t("cityLife.p.scheduled") }));
    } else if (c.action === "order_local") {
      const shop = await orderLocal(c.target_id);
      setDone((d) => ({ ...d, [c.id]: t("cityLife.p.ordered", { ref: shop.reference ?? "" }) }));
    }
    onChanged();
    changed();
  };

  if (!data.cards.length) {
    return <p className="rounded-2xl border border-border bg-card p-5 text-base text-muted-foreground">{t("cityLife.p.none")}</p>;
  }
  return (
    <ShowMore
      items={data.cards}
      pageSize={shown}
      getKey={(c) => c.id}
      className="flex flex-col gap-3"
      label={t("cityLife.p.title")}
      render={(c) => {
        const Icon = CARD_ICON[c.kind];
        const shop = c.action === "order_local" ? data.shops.find((s) => s.id === c.target_id) : undefined;
        const confirm =
          c.action === "pay_fee"
            ? t("cityLife.p.payConfirm", {
                amount: money(c.amount_cents ?? 0),
                date: data.fees_next_due ? formatDate(data.fees_next_due, locale, "long") : "",
              })
            : c.action === "order_local"
              ? t("cityLife.p.orderConfirm", { shop: shop?.name ?? "", amount: money(c.amount_cents ?? 0) })
              : undefined;
        return (
          <DecisionCard
            key={c.id}
            testId={`city-card-${c.kind}`}
            source={t(`cityLife.p.partner.${c.partner}`)}
            title={c.title}
            figure={c.kind === "parking" || c.kind === "transport" ? t("cityLife.p.saving", { amount: money(c.amount_cents ?? 0) }) : undefined}
            why={
              <span className="flex items-start gap-2">
                <Icon aria-hidden className="mt-1 size-4 shrink-0 text-muted-foreground" strokeWidth={1.8} />
                <span>{c.body}</span>
              </span>
            }
            done={done[c.id]}
            primary={
              c.action
                ? { label: c.cta, ariaLabel: `${c.cta}: ${c.title}`, onClick: () => run(c), confirm }
                : { label: c.cta, ariaLabel: `${c.cta}: ${c.title}`, href: c.href }
            }
          />
        );
      }}
    />
  );
}

/** Personal Home, "Your city" tab: the headline and the top cards, with a link to /personal/city. */
export function YourCityTab() {
  const { t, lang } = useI18n();
  const res = useApi<Resident>(cityLifePaths.resident(lang));
  if (res.error && !res.data) return <LoadError error={res.error} onRetry={res.refresh} />;
  if (!res.data) return <Skeleton className="h-48" />;
  return (
    <section aria-labelledby="p-home-city" data-testid="p-home-city">
      <h2 id="p-home-city" className="mb-3 flex items-center gap-2 text-lg font-semibold text-ink">
        <MapPin aria-hidden className="size-5 text-verdigris-deep" strokeWidth={1.8} />
        {res.data.headline}
      </h2>
      <Cards data={res.data} shown={2} onChanged={() => void res.refresh()} />
      <p className="mt-3">
        <Link href="/personal/city" className={btn.link}>
          {t("cityLife.p.all")}
        </Link>
      </p>
    </section>
  );
}

/** /personal/city: Smart Nicosia for a resident. */
export function ResidentView() {
  const { t, lang } = useI18n();
  const res = useApi<Resident>(cityLifePaths.resident(lang));
  const data = res.data;
  const refresh = () => void res.refresh();

  return (
    <>
      <PageHeader
        title={t("cityLife.p.title")}
        subtitle={t("cityLife.p.subtitle")}
        action={
          data && (
            <p className="inline-flex items-center gap-1.5 text-sm text-muted-foreground">
              <Landmark aria-hidden className="size-4" strokeWidth={1.8} />
              {t("city.dataLabel", { source: data.source_label })}
            </p>
          )
        }
      />
      {res.error && !data ? (
        <LoadError error={res.error} onRetry={res.refresh} />
      ) : !data ? (
        <Skeleton className="h-80" />
      ) : (
        <div className="max-w-3xl pb-10">
          <p className="mb-6 text-xl font-semibold text-balance text-ink">{data.headline}</p>
          <PageTabs
            label={t("cityLife.p.tabs")}
            tabs={[
              { id: "for-you", label: t("cityLife.p.tab.forYou"), count: data.cards.filter((c) => c.action).length, content: <Cards data={data} shown={4} onChanged={refresh} /> },
              { id: "weekend", label: t("cityLife.p.tab.weekend"), content: <Weekend data={data} /> },
              { id: "route", label: t("cityLife.p.tab.route"), content: <RouteAndParking data={data} /> },
              { id: "local", label: t("cityLife.p.tab.local"), content: <Shops shops={data.shops} onChanged={refresh} /> },
              {
                id: "fees",
                label: t("cityLife.p.tab.fees"),
                content: (
                  <div className="space-y-3">
                    <p className="text-base text-muted-foreground">{t("cityLife.p.feesNote")}</p>
                    <OweCity payers={["household"]} onChanged={refresh} />
                  </div>
                ),
              },
            ]}
          />
          <MoreDetails summary={t("cityLife.p.sampleTitle")} className="mt-10">
            <p className="text-sm text-muted-foreground">{t("cityLife.p.sample")}</p>
          </MoreDetails>
        </div>
      )}
    </>
  );
}

function Weekend({ data }: { data: Resident }) {
  const { t, locale } = useI18n();
  const dates = `${formatDate(data.weekend_start, locale)}–${formatDate(data.weekend_end, locale)}`;
  return (
    <Panel id="weekend-events" title={t("cityLife.p.weekendTitle", { dates })} subtitle={t("cityLife.p.weekendSubtitle")}>
      {data.weekend.length === 0 ? (
        <p className="text-base text-muted-foreground">{t("cityLife.p.noWeekend")}</p>
      ) : (
        <ShowMore
          items={data.weekend}
          pageSize={4}
          getKey={(e) => e.id}
          className="divide-y divide-border"
          label={t("cityLife.p.weekendTitle", { dates })}
          render={(e) => (
            <li key={e.id} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 py-3 first:pt-0 last:pb-0">
              <div className="min-w-0 flex-1">
                <p className="font-semibold break-words text-ink">{e.name}</p>
                <p className="text-sm text-muted-foreground">
                  {formatDate(e.day, locale)} · {e.time} · {e.place}
                </p>
                <a
                  href={e.url}
                  target="_blank"
                  rel="noreferrer"
                  aria-label={t("cityLife.p.eventLink", { name: e.name })}
                  className={cn(btn.link, "min-h-9")}
                >
                  nicosia.org.cy
                  <ExternalLink aria-hidden className="size-3.5" />
                </a>
              </div>
              <span
                className={cn(
                  "shrink-0 rounded-md px-2.5 py-1 text-sm font-semibold",
                  e.free ? "bg-accent text-verdigris-deep" : "bg-limestone-deep text-ink",
                )}
              >
                {e.free ? t("cityLife.p.free") : t("cityLife.p.price", { amount: formatMoney(e.price_cents, locale) })}
              </span>
            </li>
          )}
        />
      )}
    </Panel>
  );
}

function RouteAndParking({ data }: { data: Resident }) {
  const { t, locale } = useI18n();
  const p = data.parking;
  const money = (c: number) => formatMoney(c, locale, { precise: c % 100 !== 0 });
  return (
    <div className="space-y-6">
      <Panel id="route-drive" title={t("cityLife.p.routeTitle", { route: data.route_name })} subtitle={t("cityLife.p.routeFrom", { home: data.home_label })}>
        <p className="flex items-start gap-2 text-base text-ink">
          <Car aria-hidden className="mt-1 size-4 shrink-0 text-muted-foreground" strokeWidth={1.8} />
          {data.closures.length ? t("cityLife.p.closures", { streets: data.closures.join(", ") }) : t("cityLife.p.noClosures")}
        </p>
        {data.works.length > 0 && (
          <>
            <h3 className="mt-4 text-sm font-semibold text-ink">{t("cityLife.p.works")}</h3>
            <ul className="mt-1 divide-y divide-border">
              {data.works.map((w) => (
                <li key={w.id} className="py-2 text-base text-ink">
                  <span className="font-semibold">{w.name}</span>
                  <span className="block text-sm text-muted-foreground">
                    {formatDate(w.start, locale)} – {formatDate(w.end, locale)} · {w.place}
                  </span>
                </li>
              ))}
            </ul>
          </>
        )}
      </Panel>
      <Panel id="route-parking" title={t("cityLife.p.parkingTitle")}>
        <p className="text-base text-ink">
          {t("cityLife.p.parking", {
            spent: money(p.month_cents),
            trips: p.trips_month,
            park: p.car_park,
            park_rate: money(p.car_park_cents_per_hour),
            street_rate: money(p.street_cents_per_hour),
            walk: p.walk_minutes,
          })}
        </p>
        {p.saving_month_cents > 0 && (
          <p className="mt-2 text-lg font-semibold text-verdigris-deep">{t("cityLife.p.parkingSave", { amount: money(p.saving_month_cents) })}</p>
        )}
      </Panel>
    </div>
  );
}

function Shops({ shops, onChanged }: { shops: LocalShop[]; onChanged: () => void }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  return (
    <section aria-labelledby="local-shops">
      <h2 id="local-shops" className="text-lg font-semibold text-ink">
        {t("cityLife.p.localTitle")}
      </h2>
      <p className="mt-0.5 mb-3 text-sm text-muted-foreground">{t("cityLife.p.localSubtitle")}</p>
      <ul className="flex flex-col gap-3">
        {shops.map((s) => (
          <DecisionCard
            key={s.id}
            testId={`local-${s.id}`}
            source={`${s.street} · Jinius`}
            title={s.name}
            why={`${s.what} · ${t("cityLife.p.pickup", { when: s.pickup })}`}
            figure={money(s.basket_cents)}
            done={s.ordered ? t("cityLife.p.ordered", { ref: s.reference ?? "" }) : undefined}
            primary={{
              label: t("cityLife.p.order"),
              ariaLabel: t("cityLife.p.orderLabel", { shop: s.name }),
              confirm: t("cityLife.p.orderConfirm", { shop: s.name, amount: money(s.basket_cents) }),
              onClick: async () => {
                await orderLocal(s.id);
                onChanged();
                changed();
              },
            }}
          />
        ))}
      </ul>
    </section>
  );
}
