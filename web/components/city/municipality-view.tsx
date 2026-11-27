"use client";

import { Building2, ShieldCheck, TrendingDown, TrendingUp } from "lucide-react";

import { TableFrame } from "@/components/reports/shared";
import { MobileDisclosure } from "@/components/ui/mobile-disclosure";
import type { Level, Municipality } from "@/lib/city-api";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

// Heat colours by level; text stays dark ink on every cell for contrast.
const CELL: Record<Level, string> = {
  ok: "bg-accent text-ink",
  watch: "bg-carob-soft text-carob-deep",
  squeezed: "bg-[#f3d29a] text-ink font-semibold",
};

export function MunicipalityView({ data, children }: { data: Municipality; children?: React.ReactNode }) {
  const { t, locale } = useI18n();
  const levels: Level[] = ["ok", "watch", "squeezed"];
  return (
    <section aria-labelledby="muni-title" className="min-w-0 rounded-2xl border-2 border-ink/80 bg-card p-5 sm:p-6">
      <p className="inline-flex items-center gap-1.5 text-sm font-semibold tracking-wide text-verdigris-deep uppercase">
        <Building2 aria-hidden className="size-4" strokeWidth={1.8} />
        {t("city.muni.eyebrow")}
      </p>
      <h2 id="muni-title" className="mt-1 text-xl font-semibold text-ink sm:text-2xl">
        {t("city.muni.title")}
      </h2>
      <p className="mt-1.5 max-w-3xl text-muted-foreground">
        {t("city.muni.subtitle", { businesses: data.businesses, streets: data.streets_shown })}
      </p>
      <div className="mt-3 flex flex-wrap gap-2 text-sm">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-accent px-3 py-1 font-medium text-verdigris-deep">
          <ShieldCheck aria-hidden className="size-4" strokeWidth={1.8} />
          {t("city.muni.privacy", { k: data.k_min })}
        </span>
        <span className="inline-flex items-center rounded-full bg-muted px-3 py-1 text-muted-foreground">
          {t("city.muni.sample")} · {data.source_label}
        </span>
      </div>

      <h3 className="mt-6 text-base font-semibold text-ink">{t("city.muni.heatTitle")}</h3>
      <div className="mt-2">
        <TableFrame label={t("city.muni.heatLabel")}>
          <table className="w-full min-w-[46rem] border-separate border-spacing-0.5 text-xs">
            <caption className="sr-only">{t("city.muni.heatLabel")}</caption>
            <thead>
              <tr>
                <th scope="col" className="sticky left-0 z-10 bg-card px-2 py-1.5 text-left font-medium text-muted-foreground">
                  {t("city.muni.street")}
                </th>
                {data.week_starts.map((w) => (
                  <th key={w} scope="col" className="px-1 py-1.5 text-center font-medium whitespace-nowrap text-muted-foreground">
                    {formatDate(w, locale)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.streets.map((s) => (
                <tr key={s.id}>
                  <th scope="row" className="sticky left-0 z-10 bg-card px-2 py-1.5 text-left align-middle">
                    <span className="block text-sm font-semibold text-ink">{s.name}</span>
                    <span className="block font-normal text-muted-foreground">
                      {t("city.muni.businesses", { n: s.businesses })}
                      {s.is_your_street && (
                        <span className="mt-0.5 block w-fit rounded bg-ink px-1.5 py-0.5 font-semibold whitespace-nowrap text-white">{t("city.muni.yours")}</span>
                      )}
                    </span>
                  </th>
                  {s.weeks.map((w) => (
                    <td
                      key={w.start}
                      title={t("city.muni.cell", {
                        street: s.name,
                        week: formatDate(w.start, locale),
                        pct: w.tight_pct,
                        count: w.tight_count,
                        n: s.businesses,
                        index: w.footfall_index,
                      })}
                      className={cn("rounded px-1 py-2 text-center tabular-nums", CELL[w.level])}
                    >
                      {w.tight_pct}%
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </TableFrame>
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted-foreground">
        {levels.map((l) => (
          <li key={l} className="flex items-center gap-2">
            <span aria-hidden className={cn("inline-block size-3 rounded-sm", CELL[l].split(" ")[0])} />
            {t(`city.muni.level.${l}`)}
          </li>
        ))}
      </ul>
      {data.groups_hidden > 0 && (
        <p className="mt-2 text-sm text-muted-foreground">
          {t(data.groups_hidden === 1 ? "city.muni.hidden" : "city.muni.hiddenMany", { count: data.groups_hidden, k: data.k_min })}
        </p>
      )}

      <div className="mt-8 grid gap-8 lg:grid-cols-2">
        <MobileDisclosure
          summary={t("city.muni.insightsTitle")}
          desktopTitle={<h3 className="text-base font-semibold text-ink">{t("city.muni.insightsTitle")}</h3>}
        >
          <ul className="mt-3 space-y-3">
            {data.insights.map((i) => (
              <li key={i.id} className="border-l-2 border-verdigris pl-3 text-ink">
                {i.text}
              </li>
            ))}
          </ul>
        </MobileDisclosure>
        <div className="min-w-0">
          <h3 className="text-base font-semibold text-ink">{t("city.muni.reachTitle")}</h3>
          <ul className="mt-3 divide-y divide-border">
            {data.events.map((e) => {
              const Icon = e.direction === "up" ? TrendingUp : TrendingDown;
              return (
                <li key={e.id} className="flex items-start gap-3 py-2.5">
                  <Icon
                    aria-hidden
                    className={cn("mt-0.5 size-4 shrink-0", e.direction === "up" ? "text-verdigris-deep" : "text-carob-deep")}
                  />
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-ink">
                      <span className="sr-only">{t(e.direction === "up" ? "city.muni.up" : "city.muni.down")}: </span>
                      {e.name}
                    </p>
                    <p className="text-sm text-muted-foreground">
                      {formatDate(e.start, locale)} – {formatDate(e.end, locale)} ·{" "}
                      {t("city.muni.reach", { businesses: e.businesses, streets: e.streets })}
                    </p>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      </div>
      {children}
    </section>
  );
}
