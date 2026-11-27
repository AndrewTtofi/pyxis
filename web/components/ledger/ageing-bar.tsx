"use client";

import type { Bucket } from "@/lib/ledger-api";
import { formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { cn } from "@/lib/utils";

// Overdue in carob shades (deadlines), not-yet-due in quiet ink. Red stays reserved for a cash gap.
const COLOURS: Record<string, string> = {
  not_due: "bg-ink/20",
  d1_30: "bg-carob",
  d31_60: "bg-[#a06d12]",
  d60_plus: "bg-carob-deep",
  overdue: "bg-carob-deep",
  due_7: "bg-carob",
  due_30: "bg-ink/40",
  later: "bg-ink/20",
};

export function AgeingBar({ title, buckets, total }: { title: string; buckets: Bucket[]; total: number }) {
  const { t, locale } = useI18n();
  const shown = buckets.filter((b) => b.amount_cents > 0);

  return (
    <div className="rounded-lg border border-border bg-card p-4 sm:p-5">
      <h3 className="text-sm font-semibold text-ink">{title}</h3>
      <div aria-hidden className="mt-3 flex h-3 w-full gap-0.5 overflow-hidden rounded-full bg-muted">
        {total > 0 &&
          shown.map((b) => (
            <span
              key={b.key}
              className={cn("h-full first:rounded-l-full last:rounded-r-full", COLOURS[b.key])}
              style={{ width: `${Math.max(2, (b.amount_cents / total) * 100)}%` }}
            />
          ))}
      </div>
      <dl
        aria-label={t("ledger.ageingLabel", { total: formatMoney(total, locale) })}
        className="mt-4 grid grid-cols-1 gap-x-6 gap-y-3 min-[420px]:grid-cols-2 xl:grid-cols-4"
      >
        {buckets.map((b) => (
          <div key={b.key} className="min-w-0">
            <dt className="flex items-start gap-2 text-sm text-muted-foreground">
              <span aria-hidden className={cn("mt-1.5 size-2.5 shrink-0 rounded-sm", COLOURS[b.key], b.amount_cents === 0 && "opacity-40")} />
              <span className="min-w-0 break-words">{t(`ledger.bucket.${b.key}` as keyof Messages)}</span>
            </dt>
            <dd className={cn("mt-0.5 pl-4.5 text-base font-semibold", b.amount_cents === 0 ? "text-muted-foreground" : "text-ink")}>
              {formatMoney(b.amount_cents, locale)}
              {b.count > 0 && <span className="ml-1.5 text-sm font-normal text-muted-foreground">({b.count})</span>}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
