"use client";

import { Zap } from "lucide-react";

import { ConfirmAction } from "@/components/banking/confirm-action";
import { Panel } from "@/components/personal/ui";
import { HOUSEHOLD_BILLS_PATH, type HouseholdBill } from "@/lib/banking-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

/** B2: household bills due in the next 30 days, paid with Bank of Cyprus after a tap. */
export function HouseholdBills() {
  const { t, locale } = useI18n();
  const { data, refresh } = useApi<HouseholdBill[]>(HOUSEHOLD_BILLS_PATH);
  if (!data || data.length === 0) return null;
  const el = locale === "el";
  return (
    <Panel title={t("banking.bills.title")} subtitle={t("banking.bills.subtitle")}>
      <ul className="divide-y divide-border">
        {data.map((b) => (
          <li key={b.bill_id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <div className="flex min-w-0 items-center gap-2">
              <Zap aria-hidden className="size-4 shrink-0 text-muted-foreground" />
              <div className="min-w-0">
                <p className="text-sm font-medium text-ink">{el ? b.label_el : b.label}</p>
                <p className="text-xs text-muted-foreground">
                  {b.status === "paid" ? t("banking.bills.paid") : t("banking.bills.due", { date: formatDate(b.due_date, locale) })}
                </p>
              </div>
            </div>
            {b.status === "paid" ? (
              <span className="text-sm font-semibold text-verdigris-deep tabular-nums">{formatMoney(b.amount_cents, locale)}</span>
            ) : (
              <ConfirmAction
                label={t("banking.bills.pay", { amount: formatMoney(b.amount_cents, locale) })}
                confirmLabel={`${el ? b.label_el : b.label} · ${b.biller_name} · ${b.bill_number}`}
                path={`/personal/bills/${b.bill_id}/pay`}
                amountCents={b.amount_cents}
                onDone={() => void refresh()}
              />
            )}
          </li>
        ))}
      </ul>
    </Panel>
  );
}
