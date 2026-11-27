"use client";

import { CalendarDays, Construction, Radio } from "lucide-react";

import { Panel } from "@/components/personal/ui";
import { ShowMore } from "@/components/ui/show-more";
import { type CityLive, cityPaths } from "@/lib/city-api";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

/** Real Nicosia data around the shop: the Municipality's events calendar and Waze road closures. */
export function LiveCity() {
  const { t, lang, locale } = useI18n();
  const live = useApi<CityLive>(cityPaths.live(lang));
  const d = live.data;
  if (!d) return null;
  const when = (s: string, e: string) => (s === e ? formatDate(s, locale) : `${formatDate(s, locale)} – ${formatDate(e, locale)}`);
  return (
    <Panel title={t("city.live.title")} subtitle={t("city.live.subtitle")}>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]" data-testid="city-live">
        <div className="min-w-0">
          <h3 className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink">
            <CalendarDays aria-hidden className="size-4" strokeWidth={1.8} />
            {t("city.live.events")}
          </h3>
          <ShowMore
            items={d.events}
            pageSize={3}
            getKey={(e) => e.url}
            className="mt-2 divide-y divide-border"
            label={t("city.live.events")}
            render={(e) => (
              <li className="py-2 text-sm">
                <a href={e.url} target="_blank" rel="noreferrer" lang="el" className="font-medium text-ink underline-offset-2 hover:underline">
                  {e.name}
                </a>
                <span className="block text-muted-foreground">
                  {when(e.start, e.end)} · {e.time} · <span lang="el">{e.venue}</span>
                </span>
              </li>
            )}
          />
          <p className="mt-2 text-xs text-muted-foreground">
            {t("city.live.eventsSource", { licence: d.events_source.licence, date: formatDate(d.events_source.fetched, locale, "long") })}
          </p>
        </div>
        <div className="min-w-0">
          <h3 className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink">
            <Construction aria-hidden className="size-4" strokeWidth={1.8} />
            {t("city.live.closures", { n: d.closures_total })}
          </h3>
          {d.closures_near_shop.length ? (
            <ul className="mt-2 space-y-1 text-sm text-ink">
              {d.closures_near_shop.map((c) => (
                <li key={c.street}>
                  {c.street} · {t("city.sim.metres", { m: c.distance_m })}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-sm text-muted-foreground">{t("city.live.noneNear")}</p>
          )}
          <p className="mt-2 text-xs text-muted-foreground">
            {t("city.live.closuresSource", { licence: d.closures_source.licence, date: formatDate(d.closures_source.fetched, locale, "long") })}
          </p>
          <p className="mt-3 inline-flex items-center gap-1.5 text-xs text-muted-foreground">
            <Radio aria-hidden className="size-3.5" />
            {d.live ? t("city.live.isLive") : t("city.live.snapshot")}
          </p>
        </div>
      </div>
    </Panel>
  );
}
