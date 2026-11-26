"use client";

import type { Signal } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export function SignalStrip({ signals }: { signals: Signal[] }) {
  const { t, lang, locale } = useI18n();
  if (!signals.length) return null;
  const pct = (u: number) => `${u > 0 ? "+" : "−"}${Math.round(Math.abs(u) * 100)}%`;
  return (
    <section aria-labelledby="signal-title" className="mt-6 border-l-2 border-verdigris pl-4">
      <h2 id="signal-title" className="text-sm font-semibold text-ink">
        {t("signal.title")}
      </h2>
      <p className="text-sm text-muted-foreground">
        {t("signal.body")} {t("signal.sample")}
      </p>
      <ul className="mt-2 flex flex-wrap gap-2">
        {signals.map((s) => (
          <li
            key={s.id}
            className={cn(
              "rounded-full px-3 py-1 text-sm",
              s.uplift >= 0 ? "bg-accent text-verdigris-deep" : "bg-carob-soft text-[#7a520c]",
            )}
          >
            {t("signal.item", {
              name: lang === "el" ? s.name_el : s.name,
              dates: `${formatDate(s.start, locale)}–${formatDate(s.end, locale)}`,
              uplift: pct(s.uplift),
            })}
          </li>
        ))}
      </ul>
    </section>
  );
}
