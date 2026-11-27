"use client";

import { StatusPill, Suggestion, usePlural, type Tone } from "@/components/ledger/bits";
import { Paginated } from "@/components/ui/paginated";
import { formatDate, formatMoney } from "@/lib/format";
import type { InvoiceItem } from "@/lib/ledger-api";
import { useI18n } from "@/lib/i18n";

function useInvoiceStatus() {
  const { t, locale } = useI18n();
  const plural = usePlural();
  const d = (iso: string) => formatDate(iso, locale);
  return (i: InvoiceItem): { tone: Tone; label: string; detail: string } => {
    switch (i.state) {
      case "open":
        return {
          tone: "neutral",
          label: t("ledger.state.open"),
          detail: i.expected_date ? t("ledger.detail.expected", { date: d(i.expected_date) }) : "",
        };
      case "reminder_sent":
        return {
          tone: "done",
          label: t("ledger.state.reminder_sent"),
          detail: t("ledger.detail.reminder", {
            sent: d(i.reminder_sent_on ?? i.due_date),
            date: d(i.expected_date ?? i.due_date),
          }),
        };
      case "expected":
        return {
          tone: "neutral",
          label: t("ledger.state.expected", { date: d(i.expected_date ?? i.due_date) }),
          detail: t("ledger.detail.whatIf"),
        };
      default:
        return {
          tone: "late",
          label: plural("ledger.state.overdue", i.days_overdue),
          detail: i.expected_date
            ? t("ledger.detail.expected", { date: d(i.expected_date) })
            : t("ledger.detail.atRisk"),
        };
    }
  };
}

export function InvoiceList({ items }: { items: InvoiceItem[] }) {
  const { t, locale } = useI18n();
  const status = useInvoiceStatus();

  if (items.length === 0) {
    return <p className="rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground">{t("ledger.emptyInvoices")}</p>;
  }

  return (
    <Paginated items={items} pageSize={10}>
      {(page) => (
    <>
      {/* Wide screens: a table with fixed column widths */}
      <table className="hidden w-full table-fixed border-separate border-spacing-0 overflow-hidden rounded-lg border border-border bg-card text-sm xl:table">
        <caption className="sr-only">{t("ledger.tableInvoicesLabel")}</caption>
        <thead className="text-left text-muted-foreground">
          <tr>
            <th scope="col" className="px-4 py-2.5 font-medium">{t("ledger.col.customer")}</th>
            <th scope="col" className="w-24 px-3 py-2.5 font-medium">{t("ledger.col.invoice")}</th>
            <th scope="col" className="w-24 px-3 py-2.5 font-medium">{t("ledger.col.issued")}</th>
            <th scope="col" className="w-24 px-3 py-2.5 font-medium">{t("ledger.col.due")}</th>
            <th scope="col" className="w-28 px-3 py-2.5 text-right font-medium">{t("ledger.col.amount")}</th>
            <th scope="col" className="w-[34%] px-4 py-2.5 font-medium">{t("ledger.col.status")}</th>
          </tr>
        </thead>
        <tbody>
          {page.map((i) => {
            const s = status(i);
            return (
              <tr key={i.invoice_id} className="align-top [&>td]:border-t [&>td]:border-border">
                <td className="px-4 py-3 font-medium break-words text-ink">{i.customer_name}</td>
                <td className="px-3 py-3 text-ink tabular-nums">{i.number}</td>
                <td className="px-3 py-3 text-muted-foreground">{formatDate(i.issue_date, locale)}</td>
                <td className="px-3 py-3 text-ink">{formatDate(i.due_date, locale)}</td>
                <td className="px-3 py-3 text-right font-semibold text-ink tabular-nums">
                  {formatMoney(i.amount_cents, locale, { precise: true })}
                </td>
                <td className="px-4 py-3">
                  <StatusPill tone={s.tone}>{s.label}</StatusPill>
                  {s.detail && <p className="mt-1 text-sm text-muted-foreground">{s.detail}</p>}
                  {i.pending_proposal && <Suggestion proposal={i.pending_proposal} />}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      {/* Phones and tablets: stacked rows */}
      <ul aria-label={t("ledger.tableInvoicesLabel")} className="divide-y divide-border rounded-lg border border-border bg-card xl:hidden">
        {page.map((i) => {
          const s = status(i);
          return (
            <li key={i.invoice_id} className="px-4 py-3.5">
              <div className="flex items-start justify-between gap-3">
                <p className="min-w-0 font-medium break-words text-ink">{i.customer_name}</p>
                <p className="shrink-0 font-semibold text-ink tabular-nums">{formatMoney(i.amount_cents, locale, { precise: true })}</p>
              </div>
              <p className="mt-0.5 text-sm text-muted-foreground">
                {t("ledger.invoiceMeta", {
                  number: i.number,
                  issued: formatDate(i.issue_date, locale),
                  due: formatDate(i.due_date, locale),
                })}
              </p>
              <div className="mt-2">
                <StatusPill tone={s.tone}>{s.label}</StatusPill>
                {s.detail && <p className="mt-1 text-sm text-muted-foreground">{s.detail}</p>}
                {i.pending_proposal && <Suggestion proposal={i.pending_proposal} />}
              </div>
            </li>
          );
        })}
      </ul>
    </>
      )}
    </Paginated>
  );
}
