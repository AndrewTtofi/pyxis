"use client";

import { useMoney } from "@/components/personal/ui";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { type Level, type NeedsResponse, tr } from "@/lib/inventory-api";
import { cn } from "@/lib/utils";

const DOT: Record<Level, string> = {
  now: "bg-shortfall ring-shortfall-soft",
  soon: "bg-copper-light ring-copper-soft",
  ok: "bg-verdigris ring-accent",
};

const day = (iso: string) => new Date(`${iso.slice(0, 10)}T12:00:00`).getTime();

/** The page's one strong element: the next 90 days as a single line, each need a dot on its date. */
export function Runway({ data }: { data: NeedsResponse }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const start = day(data.today);
  const span = Math.max(1, day(data.horizon_end) - start);
  const pos = (iso: string) => Math.min(100, Math.max(0, ((day(iso) - start) / span) * 100));
  const inside = data.needs.filter((n) => day(n.date) <= day(data.horizon_end));
  const now = data.needs.filter((n) => n.level === "now").length;
  const soon = data.needs.filter((n) => n.level === "soon").length;
  const cost = data.needs.filter((n) => n.level !== "ok").reduce((s, n) => s + n.cost_cents, 0);

  const headline =
    now === 0 && soon === 0 ? t("inv.summary.allOk") : now === 1 ? t("inv.summary.now1") : now > 1 ? t("inv.summary.now", { count: now }) : t("inv.summary.soon", { count: soon });
  const second = now > 0 && soon > 0 ? t("inv.summary.soon", { count: soon }) : null;

  return (
    <section aria-labelledby="inv-runway" className="min-w-0 rounded-3xl bg-ink p-5 text-white sm:p-8">
      <h2 id="inv-runway" className="text-2xl font-semibold text-balance sm:text-3xl">
        {headline}
      </h2>
      <p className="mt-1 text-lg text-white/85">
        {second ? `${second}. ` : ""}
        {cost > 0 ? t("inv.runway.cost", { amount: money(cost), count: now + soon }) : t("inv.runway.none")}
      </p>

      <div className="relative mt-8 mb-2 h-14" aria-hidden>
        <div className="absolute top-6 right-0 left-0 h-1 rounded-full bg-white/20" />
        <div
          className="absolute top-3 h-7 border-l-2 border-dashed border-shortfall-soft"
          style={{ left: `${pos(data.lowest_date)}%` }}
        />
        {inside.map((n) => (
          <span
            key={n.id}
            className={cn("absolute top-4 size-5 -translate-x-1/2 rounded-full ring-4", DOT[n.level])}
            style={{ left: `${pos(n.date)}%` }}
          />
        ))}
        <span className="absolute top-10 left-0 text-xs text-white/70">{t("inv.runway.today")}</span>
        <span className="absolute top-10 right-0 text-xs text-white/70">{formatDate(data.horizon_end, locale)}</span>
      </div>
      <p className="sr-only">
        {inside
          .map((n) => t("inv.runway.marker", { title: tr(n.title, n.title_el, lang), date: formatDate(n.date, locale), amount: money(n.cost_cents) }))
          .join(". ")}
      </p>
      <p className="mt-4 text-sm text-white/80">
        {t("inv.runway.lowest", { amount: money(data.lowest_cents), date: formatDate(data.lowest_date, locale) })}
      </p>
    </section>
  );
}
