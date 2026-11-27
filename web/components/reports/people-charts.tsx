"use client";

import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { ReportCustomer, ReportSupplier } from "@/lib/reports-api";
import { cn } from "@/lib/utils";

import { ChartCard, OUT_DEEP, pct, TableFrame, td, th, VERDIGRIS } from "./shared";

const LATE_DAYS = 10; // more than this past the due date on average reads as "pays late"

function Bar({ share, max, color }: { share: number; max: number; color: string }) {
  return (
    <div aria-hidden className="mt-1 h-2.5 w-full rounded-full bg-muted">
      <div className="h-full rounded-full" style={{ width: `${Math.max(1.5, (share / (max || 1)) * 100)}%`, background: color }} />
    </div>
  );
}

export function CustomersChart({ customers, since, terms }: { customers: ReportCustomer[]; since: string; terms: number }) {
  const { t, locale } = useI18n();
  const top = customers[0];
  const max = top?.share ?? 1;
  const days = (n: number | null) => (n == null ? "" : Math.round(n));

  const takeaway = !top
    ? t("reports.customers.empty")
    : (top.avg_days_late ?? 0) > LATE_DAYS
      ? t("reports.customers.takeawayLate", { name: top.name, share: pct(top.share, locale), late: days(top.avg_days_late) })
      : t("reports.customers.takeaway", { name: top.name, share: pct(top.share, locale) });

  const table = (
    <TableFrame label={t("reports.customers.tableLabel")}>
      <table className="w-full text-xs sm:text-sm">
        <caption className="sr-only">{t("reports.customers.tableLabel")}</caption>
        <thead className="bg-muted/60 text-left text-muted-foreground">
          <tr>
            <th scope="col" className={th}>{t("reports.customers.customer")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.customers.invoiced")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.customers.daysToPay")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.customers.overdue")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {customers.map((c) => (
            <tr key={c.name}>
              <th scope="row" className={cn(td, "text-left font-medium text-ink")}>{c.name}</th>
              <td className={cn(td, "text-right text-ink")}>
                {formatMoney(c.invoiced_cents, locale)}
                <span className="block text-xs text-muted-foreground">{pct(c.share, locale)}</span>
              </td>
              <td className={cn(td, "text-right text-ink")}>{c.avg_days_to_pay == null ? "" : days(c.avg_days_to_pay)}</td>
              <td className={cn(td, "text-right", c.overdue_cents ? "text-carob-deep" : "text-muted-foreground")}>
                {formatMoney(c.overdue_cents, locale)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableFrame>
  );

  return (
    <ChartCard
      id="customers"
      title={t("reports.customers.title")}
      takeaway={takeaway}
      note={t("reports.customers.note", { date: formatDate(since, locale, "long"), terms })}
      table={table}
    >
      <ul className="space-y-4">
        {customers.map((c) => {
          const late = (c.avg_days_late ?? 0) > LATE_DAYS;
          return (
            <li key={c.name} className="min-w-0">
              <div className="flex flex-wrap items-baseline justify-between gap-x-3 text-sm">
                <span className="min-w-0 font-medium text-ink">{c.name}</span>
                <span className="tabular-nums text-ink">
                  <span className="font-semibold">{formatMoney(c.invoiced_cents, locale)}</span>
                  <span className="ml-2 inline-block min-w-[2.75rem] text-right text-muted-foreground">{pct(c.share, locale)}</span>
                </span>
              </div>
              <Bar share={c.share} max={max} color={VERDIGRIS} />
              <p className="mt-1 flex flex-wrap gap-x-4 text-sm">
                {c.avg_days_to_pay != null && (
                  <span className={late ? "text-carob-deep" : "text-muted-foreground"}>
                    {t(late ? "reports.customers.paysLate" : "reports.customers.pays", {
                      days: days(c.avg_days_to_pay),
                      late: days(c.avg_days_late),
                    })}
                  </span>
                )}
                {c.overdue_cents > 0 && (
                  <span className="font-medium text-carob-deep">
                    {t("reports.customers.overdueNow", { amount: formatMoney(c.overdue_cents, locale) })}
                  </span>
                )}
              </p>
            </li>
          );
        })}
      </ul>
    </ChartCard>
  );
}

export function SuppliersChart({ suppliers, since }: { suppliers: ReportSupplier[]; since: string }) {
  const { t, locale } = useI18n();
  const top = suppliers[0];
  const max = top?.share ?? 1;
  const date = formatDate(since, locale, "long");
  const total = suppliers.reduce((s, x) => s + x.spent_cents, 0);

  const takeaway = top
    ? t("reports.suppliers.takeaway", { name: top.name, share: pct(top.share, locale), amount: formatMoney(top.spent_cents, locale), date })
    : t("reports.suppliers.empty");

  const table = (
    <TableFrame label={t("reports.suppliers.tableLabel")}>
      <table className="w-full text-xs sm:text-sm">
        <caption className="sr-only">{t("reports.suppliers.tableLabel")}</caption>
        <thead className="bg-muted/60 text-left text-muted-foreground">
          <tr>
            <th scope="col" className={th}>{t("reports.suppliers.supplier")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.suppliers.paid")}</th>
            <th scope="col" className={cn(th, "text-right")}>{t("reports.suppliers.payments")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {suppliers.map((s) => (
            <tr key={s.name}>
              <th scope="row" className={cn(td, "text-left font-medium text-ink")}>{s.name}</th>
              <td className={cn(td, "text-right text-ink")}>
                {formatMoney(s.spent_cents, locale)}
                <span className="block text-xs text-muted-foreground">{pct(s.share, locale)}</span>
              </td>
              <td className={cn(td, "text-right text-ink")}>{s.payments}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableFrame>
  );

  return (
    <ChartCard
      id="suppliers"
      title={t("reports.suppliers.title")}
      takeaway={takeaway}
      note={t("reports.suppliers.note", { amount: formatMoney(total, locale), date })}
      table={table}
    >
      <ul className="space-y-4">
        {suppliers.map((s) => (
          <li key={s.name} className="min-w-0">
            <div className="flex flex-wrap items-baseline justify-between gap-x-3 text-sm">
              <span className="min-w-0 font-medium text-ink">{s.name}</span>
              <span className="tabular-nums text-ink">
                <span className="font-semibold">{formatMoney(s.spent_cents, locale)}</span>
                <span className="ml-2 inline-block min-w-[2.75rem] text-right text-muted-foreground">{pct(s.share, locale)}</span>
              </span>
            </div>
            <Bar share={s.share} max={max} color={OUT_DEEP} />
            <p className="mt-1 text-sm text-muted-foreground">{t("reports.suppliers.paymentsCount", { count: s.payments })}</p>
          </li>
        ))}
      </ul>
    </ChartCard>
  );
}
