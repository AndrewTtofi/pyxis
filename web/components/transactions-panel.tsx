"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { ShowMore } from "@/components/ui/show-more";
import type { Transaction } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

/** The latest bank transactions: a few at first, then "Show 5 more" (up to `limit`), and a link to all of them. */
export function TransactionsPanel({ limit = 40, pageSize = 6 }: { limit?: number; pageSize?: number }) {
  const { t, locale } = useI18n();
  const { data, error, loading, refresh } = useApi<Transaction[]>(`/bank/transactions?days=90&limit=${limit}`);

  return (
    <Section title={t("tx.title")}>
      {error && <LoadError error={error} onRetry={refresh} />}
      {loading && !data && <Skeleton className="h-48" />}
      {data && data.length === 0 && <p className="text-sm text-muted-foreground">{t("tx.empty")}</p>}
      {data && data.length > 0 && (
        <ShowMore
          items={data}
          pageSize={pageSize}
          getKey={(tx) => `${tx.account_id}-${tx.transaction_id}`}
          label={t("tx.title")}
          className="divide-y divide-border rounded-lg border border-border bg-card"
          render={(tx) => (
            <li className="flex items-center gap-4 px-4 py-2.5">
              <span className="w-14 shrink-0 text-xs text-muted-foreground">{formatDate(tx.posting_date, locale)}</span>
              <span className="min-w-0 flex-1 truncate text-sm text-ink">{tx.description}</span>
              <span
                className={cn(
                  "shrink-0 text-sm font-medium",
                  tx.amount_cents < 0 ? "text-ink" : "text-verdigris-deep",
                )}
              >
                {formatMoney(tx.amount_cents, locale, { sign: true, precise: true })}
              </span>
            </li>
          )}
        />
      )}
      {data && (
        <Link
          href="/transactions"
          className="mt-3 inline-flex min-h-11 items-center gap-1.5 rounded text-base font-semibold text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-verdigris"
        >
          {t("allTx.seeAll")}
          <ArrowRight aria-hidden className="size-4" />
          <span className="sr-only">. {t("allTx.seeAllHint")}</span>
        </Link>
      )}
    </Section>
  );
}
