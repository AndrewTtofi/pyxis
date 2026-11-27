"use client";

import { useId } from "react";

import { VerdictChip } from "@/components/afford/afford-answer";
import { Button } from "@/components/ui/button";
import type { AffordQuery, Verdict } from "@/lib/afford-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";

export type HistoryItem = { id: number; query: AffordQuery; verdict: Verdict };

/** The checks done during this visit (client-side only). */
export function AffordHistory({ items, onCheck, busy }: { items: HistoryItem[]; onCheck: (q: AffordQuery) => void; busy: boolean }) {
  const { t, locale } = useI18n();
  const id = useId();
  if (items.length === 0) return null;
  return (
    <section aria-labelledby={id}>
      <h2 id={id} className="text-base font-semibold text-ink">
        {t("afford.history.title")}
      </h2>
      <p className="text-sm text-muted-foreground">{t("afford.history.subtitle")}</p>
      <ul className="mt-2 divide-y divide-border rounded-lg border border-border bg-card">
        {items.map(({ id: key, query: q, verdict }) => {
          const amount = formatMoney(q.amount_cents, locale);
          const date = formatDate(q.start_date, locale);
          return (
            <li key={key} className="flex flex-wrap items-center gap-x-3 gap-y-2 px-3 py-2.5">
              <div className="min-w-0 flex-1 basis-40">
                <p className="text-sm font-medium break-words text-ink">{q.label}</p>
                <p className="text-sm text-muted-foreground">
                  {q.instalments > 1
                    ? t("afford.history.split", { amount, n: q.instalments, date })
                    : t("afford.history.once", { amount, date })}
                </p>
              </div>
              <VerdictChip verdict={verdict} />
              <Button
                variant="ghost"
                disabled={busy}
                onClick={() => onCheck(q)}
                className="text-verdigris-deep"
                aria-label={t("afford.history.againLabel", { label: q.label })}
              >
                {t("afford.history.again")}
              </Button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
