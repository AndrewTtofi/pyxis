"use client";

import { StatusPill, Suggestion, usePlural, type Tone } from "@/components/ledger/bits";
import { Paginated } from "@/components/ui/paginated";
import { formatDate, formatMoney } from "@/lib/format";
import type { BillItem } from "@/lib/ledger-api";
import { useI18n } from "@/lib/i18n";

function useBillStatus() {
  const { t, locale } = useI18n();
  const plural = usePlural();
  const d = (iso: string) => formatDate(iso, locale);
  return (b: BillItem): { tone: Tone; label: string; detail: string } => {
    switch (b.state) {
      case "scheduled":
        return {
          tone: "done",
          label: t("ledger.state.scheduled"),
          detail: t("ledger.detail.goesOut", { date: d(b.pay_date) }),
        };
      case "moved":
        return {
          tone: "done",
          label: t("ledger.state.moved", { date: d(b.pay_date) }),
          detail: t("ledger.detail.moved", { date: d(b.due_date) }),
        };
      case "overdue":
        return {
          tone: "late",
          label: plural("ledger.state.overdue", b.days_overdue),
          detail: t("ledger.detail.payBy", { date: d(b.latest_date) }),
        };
      default:
        return {
          tone: "neutral",
          label: t("ledger.state.due"),
          detail: t("ledger.detail.payBy", { date: d(b.latest_date) }),
        };
    }
  };
}

export function BillList({ items }: { items: BillItem[] }) {
  const { t, locale } = useI18n();
  const status = useBillStatus();

  if (items.length === 0) {
    return <p className="rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground">{t("ledger.emptyBills")}</p>;
  }

  return (
    <Paginated items={items} pageSize={10}>
      {(page) => (
    <>
      <table className="hidden w-full table-fixed border-separate border-spacing-0 overflow-hidden rounded-lg border border-border bg-card text-sm xl:table">
        <caption className="sr-only">{t("ledger.tableBillsLabel")}</caption>
        <thead className="text-left text-muted-foreground">
          <tr>
            <th scope="col" className="w-[24%] px-4 py-2.5 font-medium">{t("ledger.col.supplier")}</th>
            <th scope="col" className="px-3 py-2.5 font-medium">{t("ledger.col.for")}</th>
            <th scope="col" className="w-24 px-3 py-2.5 font-medium">{t("ledger.col.due")}</th>
            <th scope="col" className="w-28 px-3 py-2.5 text-right font-medium">{t("ledger.col.amount")}</th>
            <th scope="col" className="w-[34%] px-4 py-2.5 font-medium">{t("ledger.col.status")}</th>
          </tr>
        </thead>
        <tbody>
          {page.map((b) => {
            const s = status(b);
            return (
              <tr key={b.bill_id} className="align-top [&>td]:border-t [&>td]:border-border">
                <td className="px-4 py-3 font-medium break-words text-ink">{b.supplier_name}</td>
                <td className="px-3 py-3 break-words text-ink">{b.description}</td>
                <td className="px-3 py-3 text-ink">{formatDate(b.due_date, locale)}</td>
                <td className="px-3 py-3 text-right font-semibold text-ink tabular-nums">
                  {formatMoney(b.amount_cents, locale, { precise: true })}
                </td>
                <td className="px-4 py-3">
                  <StatusPill tone={s.tone}>{s.label}</StatusPill>
                  <p className="mt-1 text-sm text-muted-foreground">{s.detail}</p>
                  {b.pending_proposal && <Suggestion proposal={b.pending_proposal} />}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <ul aria-label={t("ledger.tableBillsLabel")} className="divide-y divide-border rounded-lg border border-border bg-card xl:hidden">
        {page.map((b) => {
          const s = status(b);
          return (
            <li key={b.bill_id} className="px-4 py-3.5">
              <div className="flex items-start justify-between gap-3">
                <p className="min-w-0 font-medium break-words text-ink">{b.supplier_name}</p>
                <p className="shrink-0 font-semibold text-ink tabular-nums">{formatMoney(b.amount_cents, locale, { precise: true })}</p>
              </div>
              <p className="mt-0.5 text-sm break-words text-muted-foreground">
                {t("ledger.billMeta", { description: b.description, due: formatDate(b.due_date, locale) })}
              </p>
              <div className="mt-2">
                <StatusPill tone={s.tone}>{s.label}</StatusPill>
                <p className="mt-1 text-sm text-muted-foreground">{s.detail}</p>
                {b.pending_proposal && <Suggestion proposal={b.pending_proposal} />}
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
