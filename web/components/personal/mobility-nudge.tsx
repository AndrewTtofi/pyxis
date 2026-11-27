"use client";

import { Bike, Bus } from "lucide-react";

import { cityPaths, type Mobility } from "@/lib/city-api";
import { formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

import { Panel } from "./ui";

/** Bus and bike nudge for the household, from real bus stops and bike-share stations. */
export function MobilityNudge() {
  const { t, lang, locale } = useI18n();
  const m = useApi<Mobility>(cityPaths.mobility(lang)).data;
  if (!m) return null;
  const money = (c: number) => formatMoney(c, locale);
  return (
    <div className="mt-6 pb-10">
      <Panel title={t("city.mobility.title")} subtitle={t("city.mobility.subtitle")}>
        <div data-testid="mobility-nudge">
          <p className="inline-flex items-center gap-2 text-lg font-semibold text-ink">
            <Bus aria-hidden className="size-5 shrink-0" strokeWidth={1.8} />
            {m.headline}
          </p>
          <p className="mt-1 text-sm text-muted-foreground">
            {t("city.mobility.maths", {
              fuel: money(m.fuel_month_cents),
              parking: money(m.parking_month_cents),
              saved: money(m.saved_month_cents),
              fares: money(m.fares_month_cents),
              days: m.bus_days_per_week,
              fare: formatMoney(m.fare_cents, locale, { precise: true }),
            })}
          </p>
          <ul className="mt-3 space-y-1 text-sm text-ink">
            {m.stop_home && <li>{t("city.mobility.stopHome", { name: m.stop_home.name, m: m.stop_home.distance_m, home: m.home_label })}</li>}
            {m.stop_work && <li>{t("city.mobility.stopWork", { name: m.stop_work.name, m: m.stop_work.distance_m })}</li>}
            {m.bike_work && (
              <li className="inline-flex items-center gap-1.5">
                <Bike aria-hidden className="size-4" strokeWidth={1.8} />
                {t("city.mobility.bike", { name: m.bike_work.name, m: m.bike_work.distance_m, bikes: m.bike_work.bikes ?? 0 })}
              </li>
            )}
          </ul>
          <p className="mt-2 text-xs text-muted-foreground">{t("city.mobility.source")}</p>
        </div>
      </Panel>
    </div>
  );
}
