"use client";

import { CalendarDays, Construction, Landmark, MapPin, PartyPopper, ShoppingBag, SquareParking, Store, type LucideIcon } from "lucide-react";

import { PageHeader } from "@/components/app-shell";
import { LoadError } from "@/components/load-error";
import { Panel } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { type CityEvent, type CityEventKind, type CityOverview, type CitySuggestion, cityPaths, type Municipality } from "@/lib/city-api";
import { formatDate, formatMoney } from "@/lib/format";
import { DecisionCard, MoreDetails } from "@/components/ui/decision";
import { PageTabs } from "@/components/ui/page-tabs";
import { ShowMore } from "@/components/ui/show-more";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { FootfallChart } from "./footfall-chart";
import { LiveCity } from "./live-city";
import { ParkingPricingView, PulseDownload } from "./parking-pricing";
import { WeatherRisk } from "./weather-risk";
import { MunicipalityView } from "./municipality-view";
import { OweCity } from "./owe-city";
import { RoadworksSimulator, ShopRoadworksOffer } from "./roadworks-sim";

export const KIND_ICON: Record<CityEventKind, LucideIcon> = {
  market: Store,
  festival: PartyPopper,
  sales: ShoppingBag,
  roadworks: Construction,
  parking: SquareParking,
};

export function CityView() {
  const { t, lang } = useI18n();
  const overview = useApi<CityOverview>(cityPaths.overview(lang));
  const muni = useApi<Municipality>(cityPaths.municipality(lang));
  const data = overview.data;

  return (
    <>
      <PageHeader
        title={t("city.title")}
        subtitle={t("city.subtitle")}
        action={
          data && (
            <p className="inline-flex items-center gap-1.5 text-sm text-muted-foreground">
              <Landmark aria-hidden className="size-4" strokeWidth={1.8} />
              {t("city.dataLabel", { source: data.source_label })}
            </p>
          )
        }
      />
      {overview.error && !data ? (
        <LoadError error={overview.error} onRetry={overview.refresh} />
      ) : !data ? (
        <div className="space-y-6" aria-busy="true">
          <Skeleton className="h-32" />
          <Skeleton className="h-80" />
        </div>
      ) : (
        <div className="pb-10">
          <PageTabs
            label={t("city.tabs.label")}
            tabs={[
              {
                id: "street",
                label: t("city.tabs.street"),
                content: (
                  <div className="space-y-8">
                    <Headline data={data} />
                    <Suggestions items={data.suggestions} />
                  </div>
                ),
              },
              {
                id: "events",
                label: t("city.tabs.events"),
                content: (
                  <div className="space-y-8">
                    <EventList events={data.events} />
                    <FootfallChart data={data} />
                  </div>
                ),
              },
              {
                id: "today",
                label: t("city.tabs.today"),
                content: (
                  <div className="space-y-8">
                    <WeatherRisk />
                    <LiveCity />
                  </div>
                ),
              },
              {
                id: "owe",
                label: t("city.tabs.owe"),
                content: (
                  <div className="max-w-3xl">
                    <OweCity />
                  </div>
                ),
              },
              {
                id: "municipality",
                label: t("city.tabs.municipality"),
                content:
                  muni.error && !muni.data ? (
                    <LoadError error={muni.error} onRetry={muni.refresh} />
                  ) : muni.data ? (
                    <MunicipalityView data={muni.data}>
                      <PulseDownload />
                      <MoreDetails summary={t("city.parking.more")} className="mt-6">
                        <ParkingPricingView />
                      </MoreDetails>
                    </MunicipalityView>
                  ) : (
                    <Skeleton className="h-96" />
                  ),
              },
              {
                id: "roadworks",
                label: t("city.tabs.roadworks"),
                content: (
                  <div className="grid gap-8 xl:grid-cols-[minmax(0,1fr)_minmax(0,24rem)]">
                    <div className="min-w-0 xl:order-last">
                      <ShopRoadworksOffer />
                    </div>
                    <RoadworksSimulator />
                  </div>
                ),
              },
            ]}
          />
          <MoreDetails summary={t("city.sampleTitle")} className="mt-10 max-w-3xl">
            <p className="text-sm text-muted-foreground">{t("city.sampleNote")}</p>
          </MoreDetails>
        </div>
      )}
    </>
  );
}

function Headline({ data }: { data: CityOverview }) {
  const { t, locale } = useI18n();
  const total = data.total_effect_cents;
  const amount = formatMoney(Math.abs(total), locale);
  return (
    <Panel>
      <p className="inline-flex items-center gap-1.5 text-sm font-medium text-verdigris-deep">
        <MapPin aria-hidden className="size-4" strokeWidth={1.8} />
        {t("city.where", { street: data.shop.street, area: data.shop.area })}
      </p>
      <p className="mt-2 max-w-3xl text-xl font-semibold text-balance text-ink sm:text-2xl">
        {!data.signal_enabled ? t("city.off") : total > 0 ? t("city.headline.up", { amount }) : total < 0 ? t("city.headline.down", { amount }) : t("city.headline.none")}
      </p>
      {data.signal_enabled && <p className="mt-1.5 max-w-3xl text-muted-foreground">{t("city.headline.body")}</p>}
    </Panel>
  );
}

function Suggestions({ items }: { items: CitySuggestion[] }) {
  const { t } = useI18n();
  if (!items.length) return null;
  return (
    <section aria-labelledby="city-suggest" className="min-w-0">
      <h2 id="city-suggest" className="text-lg font-semibold text-ink">
        {t("city.suggest.title")}
      </h2>
      <ul className="mt-3 space-y-3">
        {items.map((s) => (
          <DecisionCard
            key={s.id}
            source={t(`city.partner.${s.partner}`)}
            title={s.title}
            primary={{ label: s.cta, href: s.href }}
            details={<p className="text-base text-ink">{s.body}</p>}
          />
        ))}
      </ul>
    </section>
  );
}

function EventList({ events }: { events: CityEvent[] }) {
  const { t, locale } = useI18n();
  const pct = (u: number) => `${u > 0 ? "+" : "−"}${Math.round(Math.abs(u) * 100)}%`;
  return (
    <Panel title={t("city.events.title")} subtitle={t("city.events.subtitle")}>
      <ShowMore
        as="ol"
        items={events}
        pageSize={3}
        getKey={(e) => e.id}
        className="divide-y divide-border"
        label={t("city.events.title")}
        render={(e, i) => {
          const Icon = KIND_ICON[e.kind] ?? CalendarDays;
          const up = (e.effect_cents ?? 0) >= 0;
          return (
            <li key={e.id} className="flex gap-3 py-3 first:pt-0 last:pb-0">
              <span aria-hidden className="mt-0.5 grid size-6 shrink-0 place-items-center rounded-full bg-ink text-xs font-semibold text-white">
                {i + 1}
              </span>
              <span aria-hidden className="grid size-9 shrink-0 place-items-center rounded-xl bg-limestone-deep text-ink">
                <Icon className="size-4.5" strokeWidth={1.8} />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                  <p className="font-semibold text-ink">
                    <span className="sr-only">{i + 1}. </span>
                    {e.name}
                  </p>
                  {e.in_forecast && e.effect_cents !== null ? (
                    <p className={cn("font-semibold tabular-nums", up ? "text-verdigris-deep" : "text-carob-deep")}>
                      {t("city.events.effect", { amount: formatMoney(e.effect_cents, locale, { sign: true }) })}
                    </p>
                  ) : null}
                </div>
                <p className="text-sm text-muted-foreground">
                  {t(`city.kind.${e.kind}`)} · {formatDate(e.start, locale)} – {formatDate(e.end, locale)}
                  {e.place && ` · ${e.place}`}
                </p>
                <p className="mt-0.5 text-sm text-muted-foreground">
                  {e.in_forecast && e.uplift !== null && e.footfall_index !== null
                    ? `${t("city.events.footfall", { index: e.footfall_index })} → ${t("city.events.uplift", { pct: pct(e.uplift) })} · `
                    : `${t("city.events.notInForecast")} · `}
                  {t("city.events.source", { source: e.source })}
                </p>
              </div>
            </li>
          );
        }}
      />
    </Panel>
  );
}
