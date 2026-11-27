"use client";

import { ShowMore } from "@/components/ui/show-more";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { pick, type Category, type PersonalTransaction } from "@/lib/personal-api";
import { cn } from "@/lib/utils";

import { CategoryIcon, useMoney } from "./ui";

function prettify(key: string) {
  const s = key.replace(/_/g, " ");
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/** Bank-statement style list: icon, merchant, category, date, amount. */
export function TransactionList({
  transactions,
  categories,
  pageSize = 10,
}: {
  transactions: PersonalTransaction[];
  categories: Category[];
  /** Rows before "Show more". */
  pageSize?: number;
}) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const labels = new Map(categories.map((c) => [c.key, pick(c, "label", lang)]));
  if (transactions.length === 0) return <p className="text-sm text-muted-foreground">{t("p.tx.empty")}</p>;
  return (
    <ShowMore
      items={transactions}
      pageSize={pageSize}
      getKey={(tx) => tx.id}
      className="divide-y divide-border"
      render={(tx) => (
        <li className="flex items-center gap-3 py-3">
          <CategoryIcon category={tx.category} />
          <div className="min-w-0 flex-1">
            <p className="truncate text-base font-medium text-ink">{tx.merchant}</p>
            <p className="truncate text-sm text-muted-foreground">
              {labels.get(tx.category) ?? prettify(tx.category)}, {formatDate(tx.date, locale)}
            </p>
          </div>
          <span
            className={cn(
              "shrink-0 text-base font-semibold tabular-nums",
              tx.amount_cents > 0 ? "text-verdigris-deep" : "text-ink",
            )}
          >
            {money(tx.amount_cents, { sign: tx.amount_cents > 0, precise: true })}
          </span>
        </li>
      )}
    />
  );
}
