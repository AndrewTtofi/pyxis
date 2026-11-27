"use client";

import { useId, useState } from "react";

import { CAROB_TEXT, usePlural } from "@/components/ledger/bits";
import { formatDate, formatMoney } from "@/lib/format";
import type { LedgerCustomer } from "@/lib/ledger-api";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const LATE_AFTER_DAYS = 1; // any habitual delay is a deadline signal (carob)

export function CustomerHabits({ customers }: { customers: LedgerCustomer[] }) {
  return (
    <ul className="grid gap-3 md:grid-cols-2">
      {customers.map((c) => (
        <CustomerCard key={c.customer_id} c={c} />
      ))}
    </ul>
  );
}

function CustomerCard({ c }: { c: LedgerCustomer }) {
  const { t, locale } = useI18n();
  const plural = usePlural();
  const [open, setOpen] = useState(false);
  const historyId = useId();
  const delay = c.usual_delay_days;
  const late = delay !== null && delay >= LATE_AFTER_DAYS;
  // Oldest to newest, left to right, for the small bar strip.
  const strip = [...c.history].reverse();
  const maxLate = Math.max(30, ...strip.map((h) => h.days_late));

  return (
    <li className="min-w-0 rounded-lg border border-border bg-card p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="font-semibold break-words text-ink">{c.name}</h3>
          <p className={cn("mt-0.5 text-sm font-medium", late ? CAROB_TEXT : delay === null ? "text-muted-foreground" : "text-verdigris-deep")}>
            {delay === null
              ? t("ledger.usualUnknown")
              : delay === 0
                ? t("ledger.usualOnTime")
                : plural("ledger.usualLate", delay)}
          </p>
        </div>
        {strip.length > 0 && (
          <div aria-hidden className="flex h-10 shrink-0 items-end gap-1">
            {strip.map((h) => (
              <span
                key={h.number}
                className={cn("w-2 rounded-sm", h.days_late > 0 ? "bg-carob" : "bg-verdigris")}
                style={{ height: `${h.days_late > 0 ? Math.max(15, (h.days_late / maxLate) * 100) : 12}%` }}
              />
            ))}
          </div>
        )}
      </div>
      <p className="mt-2 text-sm text-muted-foreground">
        {c.paid_count > 0 && t("ledger.onTimeShare", { onTime: c.on_time_count, total: c.paid_count })}
        {c.paid_count > 0 && c.open_cents > 0 && ". "}
        {c.open_cents > 0 && t("ledger.openNow", { amount: formatMoney(c.open_cents, locale) })}
        {(c.paid_count > 0 || c.open_cents > 0) && "."}
      </p>
      {c.history.length > 0 && (
        <>
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-controls={historyId}
            className="mt-1 inline-flex min-h-11 items-center text-sm font-medium text-verdigris-deep underline-offset-2 hover:underline"
          >
            {open ? t("ledger.hideHistory") : t("ledger.showHistory")}
          </button>
          {open && (
            <ul id={historyId} aria-label={t("ledger.historyLabel", { name: c.name })} className="mt-2 divide-y divide-border rounded-md border border-border text-sm">
              {c.history.map((h) => (
                <li key={h.number} className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-0.5 px-3 py-2">
                  <span className="min-w-0 text-ink">{t("ledger.invoiceMeta", { number: h.number, issued: formatDate(h.issue_date, locale), due: formatDate(h.due_date, locale) })}</span>
                  <span className="text-right font-medium text-ink tabular-nums">{formatMoney(h.amount_cents, locale, { precise: true })}</span>
                  <span className="text-muted-foreground">{t("ledger.paidOn", { date: formatDate(h.paid_date, locale) })}</span>
                  <span className={cn("text-right", h.days_late > 0 ? CAROB_TEXT : "text-verdigris-deep")}>
                    {h.days_late > 0 ? plural("ledger.daysLate", h.days_late) : t("ledger.onTime")}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </li>
  );
}
