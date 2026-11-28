"use client";

import { ArrowRight, MapPin, Package, Truck, UsersRound, type LucideIcon } from "lucide-react";
import Link from "next/link";

import { btn } from "@/components/personal/ui";
import { ShowMore } from "@/components/ui/show-more";
import type { Signal } from "@/lib/api";
import { type CityPrep, cityLifePaths, type PrepTip } from "@/lib/city-life-api";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const TIP_ICON: Record<PrepTip["kind"], LucideIcon> = { stock: Package, staff: UsersRound, delivery: Truck };

const pct = (u: number) => `${u > 0 ? "+" : "−"}${Math.round(Math.abs(u) * 100)}%`;

/** Business Home: one plain line on the next city event and what to do about it, with a link to /city. */
export function CityHomeLine({ className }: { className?: string }) {
  const { t, lang } = useI18n();
  const prep = useApi<CityPrep>(cityLifePaths.prep(lang));
  const line = prep.data?.headline;
  if (!line) return null;
  return (
    <p
      data-testid="home-city-line"
      className={cn(
        "flex flex-wrap items-start gap-x-2 gap-y-1 rounded-2xl border border-border bg-accent/60 px-4 py-3 text-base leading-relaxed text-ink",
        className,
      )}
    >
      <MapPin aria-hidden className="mt-1 size-4 shrink-0 text-verdigris-deep" strokeWidth={1.8} />
      <span className="min-w-0 flex-1">{line}</span>
      <Link href="/city" className={cn(btn.link, "min-h-0 py-0.5")}>
        {t("cityLife.home.link")}
        <ArrowRight aria-hidden className="size-4" />
      </Link>
    </p>
  );
}

/** Inventory / Staff: the city tips of one kind (stock, staff, deliveries), soonest first, with a link to /city. */
export function CityPrepTips({
  kinds,
  title,
  shown = 3,
  className,
  testId,
}: {
  kinds: PrepTip["kind"][];
  title: string;
  shown?: number;
  className?: string;
  testId?: string;
}) {
  const { t, lang } = useI18n();
  const prep = useApi<CityPrep>(cityLifePaths.prep(lang));
  const tips = (prep.data?.tips ?? []).filter((tip) => kinds.includes(tip.kind));
  if (!tips.length) return null;
  return (
    <section
      aria-labelledby={`${testId ?? "city-prep"}-title`}
      data-testid={testId}
      className={cn("min-w-0 rounded-2xl border border-border bg-card p-5", className)}
    >
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
        <div className="min-w-0">
          <h2 id={`${testId ?? "city-prep"}-title`} className="inline-flex items-center gap-2 text-base font-semibold text-ink">
            <MapPin aria-hidden className="size-4 text-verdigris-deep" strokeWidth={1.8} />
            {title}
          </h2>
          <p className="mt-0.5 text-sm text-muted-foreground">{t("cityLife.prep.subtitle")}</p>
        </div>
        <Link href="/city" className={btn.link}>
          {t("cityLife.prep.why")}
        </Link>
      </div>
      <ShowMore
        items={tips}
        pageSize={shown}
        getKey={(tip) => tip.id}
        className="mt-3 divide-y divide-border"
        label={title}
        render={(tip) => {
          const Icon = TIP_ICON[tip.kind];
          return (
            <li className="flex items-start gap-3 py-2.5 first:pt-0 last:pb-0">
              <span aria-hidden className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg bg-limestone-deep text-ink">
                <Icon className="size-4" strokeWidth={1.8} />
              </span>
              <p className="min-w-0 text-base text-ink">
                <span className="sr-only">{t(`cityLife.prep.kind.${tip.kind}`)}: </span>
                {tip.text}
              </p>
            </li>
          );
        }}
      />
    </section>
  );
}

/** Cash flow: under the chart, one line naming the next city events that move the forecast (the rest on /city). */
export function CityForecastNote({ signals, shown = 2 }: { signals: Signal[]; shown?: number }) {
  const { t, lang, locale } = useI18n();
  if (!signals.length) return null;
  const sorted = [...signals].sort((a, b) => a.start.localeCompare(b.start));
  const items = sorted.slice(0, shown);
  const more = sorted.length - items.length;
  return (
    <p data-testid="forecast-city-note" className="hidden flex-wrap items-baseline gap-x-2 gap-y-1 px-2 pt-1 pb-1 text-sm text-muted-foreground sm:flex">
      <MapPin aria-hidden className="size-3.5 translate-y-0.5 text-verdigris-deep" strokeWidth={1.8} />
      <span>{t("cityLife.chart.note")}</span>
      {items.map((s, i) => (
        <span key={s.id} className={cn(s.uplift >= 0 ? "text-verdigris-deep" : "text-carob-deep")}>
          {t("cityLife.chart.item", {
            name: lang === "el" ? s.name_el : s.name,
            pct: pct(s.uplift),
            dates: `${formatDate(s.start, locale)}–${formatDate(s.end, locale)}`,
          })}
          {i < items.length - 1 ? " ·" : ""}
        </span>
      ))}
      <Link href="/city" className="font-semibold text-verdigris-deep underline-offset-2 hover:underline">
        {more > 0 ? t("cityLife.chart.more", { count: more }) : t("cityLife.chart.link")}
      </Link>
    </p>
  );
}

export { pct as cityPct };
