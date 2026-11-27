"use client";

import { CloudRain, Sun } from "lucide-react";

import { MoreDetails } from "@/components/ui/decision";
import { Panel } from "@/components/personal/ui";
import { type CityWeather, cityPaths } from "@/lib/city-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

/** The Met Department's real 5-day forecast for Lefkosia as a weather risk on takings. A separate
 * what-if: the base forecast never includes the weather. */
export function WeatherRisk() {
  const { t, lang, locale } = useI18n();
  const w = useApi<CityWeather>(cityPaths.weather(lang)).data;
  if (!w) return null;
  return (
    <Panel title={t("city.weather.title")} subtitle={t("city.weather.subtitle")}>
      <p className="font-semibold text-ink" data-testid="weather-summary">
        {w.summary}
      </p>
      <MoreDetails summary={t("city.weather.days")} className="mt-3">
      <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
        {w.days.map((d) => {
          const wet = d.effect_cents < 0;
          const Icon = d.rain_mm >= 0.5 ? CloudRain : Sun;
          return (
            <li key={d.date} className={cn("min-w-0 rounded-xl border p-3 text-sm", wet ? "border-carob-deep/30 bg-carob-soft" : "border-border bg-card")}>
              <p className="flex items-center gap-1.5 font-semibold text-ink">
                <Icon aria-hidden className="size-4" strokeWidth={1.8} />
                {formatDate(d.date, locale)}
              </p>
              <p className="text-muted-foreground">
                {t("city.weather.rain", { mm: d.rain_mm.toLocaleString(locale) })} · {Math.round(d.temp_max_c)}°C
                {d.market_day && ` · ${t("city.weather.market")}`}
              </p>
              {wet && (
                <p className="font-semibold text-carob-deep tabular-nums">
                  {formatMoney(d.effect_cents, locale, { sign: true })} ({d.impact_pct}%)
                </p>
              )}
            </li>
          );
        })}
      </ul>
      <p className="mt-2 text-xs text-muted-foreground">
        {t("city.weather.source", { licence: w.source.licence, date: formatDate(w.source.fetched, locale, "long") })}
      </p>
      </MoreDetails>
    </Panel>
  );
}
