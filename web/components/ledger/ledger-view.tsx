"use client";

import { useEffect } from "react";

import { LedgerActions } from "@/components/banking/ledger-actions";
import { AgeingBar } from "@/components/ledger/ageing-bar";
import { BillList } from "@/components/ledger/bill-list";
import { StatusPill } from "@/components/ledger/bits";
import { CustomerHabits } from "@/components/ledger/customer-habits";
import { InvoiceList } from "@/components/ledger/invoice-list";
import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { MoreDetails } from "@/components/ui/decision";
import { formatMoney } from "@/lib/format";
import { LEDGER_PATH, type Ledger } from "@/lib/ledger-api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

export type LedgerTab = "owed" | "bills";

/** Ledger data shared by the /invoices tabs (one request, refreshed after a reset). */
export function useLedger() {
  const ledger = useApi<Ledger>(LEDGER_PATH);
  const { refresh } = ledger;
  useEffect(() => {
    const onReset = () => void refresh();
    window.addEventListener("pyxis:reset", onReset);
    return () => window.removeEventListener("pyxis:reset", onReset);
  }, [refresh]);
  return ledger;
}

/** One tab of /invoices: a big headline sentence, then the list, the rest behind "More details". */
export function LedgerView({ tab }: { tab: LedgerTab }) {
  const { data, error, refresh } = useLedger();

  if (error && !data) return <LoadError error={error} onRetry={refresh} />;
  if (!data) {
    return (
      <div className="space-y-4" aria-busy="true">
        <Skeleton className="h-24" />
        <Skeleton className="h-72" />
      </div>
    );
  }
  return tab === "owed" ? <InvoicesPanel data={data} /> : <BillsPanel data={data} />;
}

/** Banking suggestions (e-invoicing, payroll, holds) for the "Pyxis suggests" tab. */
export function LedgerSuggestions() {
  const { refresh } = useLedger();
  return <LedgerActions onDone={refresh} />;
}

function Headline({ amount, label, lines }: { amount: string; label: string; lines: { text: string; tone?: "late" | "done" }[] }) {
  return (
    <div className="min-w-0">
      <p className="text-lg text-ink">{label}</p>
      <p className="mt-1 text-4xl font-semibold tracking-tight text-ink tabular-nums">{amount}</p>
      <ul className="mt-3 flex flex-wrap gap-2">
        {lines.map((l) => (
          <li key={l.text}>
            {l.tone ? (
              <StatusPill tone={l.tone}>{l.text}</StatusPill>
            ) : (
              <span className="text-base text-muted-foreground">{l.text}</span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

function InvoicesPanel({ data }: { data: Ledger }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  const r = data.receivables;
  return (
    <div className="space-y-6">
      <Headline
        label={t("ledger.owedToYou")}
        amount={money(r.total_cents)}
        lines={[
          r.overdue_cents > 0
            ? { text: t("ledger.overdueAmount", { amount: money(r.overdue_cents) }), tone: "late" }
            : { text: t("ledger.nothingOverdue"), tone: "done" },
          { text: t("ledger.expected30", { amount: money(r.expected_30d_cents) }) },
        ]}
      />
      <section aria-labelledby="ledger-invoices" className="space-y-3">
        <h2 id="ledger-invoices" className="text-xl font-semibold text-ink">
          {t("ledger.invoicesTitle")}
        </h2>
        <InvoiceList items={r.items} />
      </section>
      <MoreDetails summary={t("ledger.moreOwed")}>
        <div className="space-y-6">
          <AgeingBar title={t("ledger.ageingTitle")} buckets={r.ageing} total={r.total_cents} />
          {r.customers.length > 0 && (
            <Section title={t("ledger.customersTitle")} subtitle={t("ledger.customersSubtitle")}>
              <CustomerHabits customers={r.customers} />
            </Section>
          )}
          {data.sales.count > 0 && (
            <p className="text-base text-muted-foreground">
              {t("ledger.sales", { amount: money(data.sales.total_cents), count: data.sales.count, days: data.sales.days })}
            </p>
          )}
          <p className="text-base text-muted-foreground">{t("ledger.approvalNote")}</p>
        </div>
      </MoreDetails>
    </div>
  );
}

function BillsPanel({ data }: { data: Ledger }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  const p = data.payables;
  return (
    <div className="space-y-6">
      <Headline
        label={t("ledger.youOwe")}
        amount={money(p.total_cents)}
        lines={[
          { text: t("ledger.due14", { amount: money(p.due_14d_cents) }) },
          ...(p.scheduled_cents > 0 ? [{ text: t("ledger.scheduled", { amount: money(p.scheduled_cents) }), tone: "done" as const }] : []),
        ]}
      />
      <section aria-labelledby="ledger-bills" className="space-y-3">
        <h2 id="ledger-bills" className="text-xl font-semibold text-ink">
          {t("ledger.billsTitle")}
        </h2>
        <BillList items={p.items} />
      </section>
      <MoreDetails summary={t("ledger.moreBills")}>
        <div className="space-y-4">
          <AgeingBar title={t("ledger.dueTitle")} buckets={p.ageing} total={p.total_cents} />
          <p className="text-base text-muted-foreground">{t("ledger.approvalNote")}</p>
        </div>
      </MoreDetails>
    </div>
  );
}
