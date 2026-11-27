"use client";

import { useEffect, useRef, useState } from "react";

import { LedgerActions } from "@/components/banking/ledger-actions";
import { AgeingBar } from "@/components/ledger/ageing-bar";
import { BillList } from "@/components/ledger/bill-list";
import { CAROB_TEXT } from "@/components/ledger/bits";
import { CustomerHabits } from "@/components/ledger/customer-habits";
import { InvoiceList } from "@/components/ledger/invoice-list";
import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { formatMoney } from "@/lib/format";
import { LEDGER_PATH, type Ledger } from "@/lib/ledger-api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

type Tab = "invoices" | "bills";
const TABS: Tab[] = ["invoices", "bills"];

export function LedgerView() {
  const { data, error, refresh } = useApi<Ledger>(LEDGER_PATH);
  const [tab, setTab] = useState<Tab>("invoices");

  useEffect(() => {
    const onReset = () => void refresh();
    window.addEventListener("pyxis:reset", onReset);
    return () => window.removeEventListener("pyxis:reset", onReset);
  }, [refresh]);

  if (error && !data) return <LoadError error={error} onRetry={refresh} />;
  if (!data) {
    return (
      <div className="space-y-4" aria-busy="true">
        <div className="grid gap-3 sm:grid-cols-2">
          <Skeleton className="h-36" />
          <Skeleton className="h-36" />
        </div>
        <Skeleton className="h-11 w-80 max-w-full" />
        <Skeleton className="h-72" />
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <Summary data={data} onPick={setTab} />
      <LedgerActions onDone={refresh} />
      <div>
        <Tabs tab={tab} onChange={setTab} counts={{ invoices: data.receivables.count, bills: data.payables.count }} />
        <div
          role="tabpanel"
          id={`ledger-panel-${tab}`}
          aria-labelledby={`ledger-tab-${tab}`}
          tabIndex={0}
          className="mt-6 rounded-md focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-verdigris"
        >
          {tab === "invoices" ? <InvoicesPanel data={data} /> : <BillsPanel data={data} />}
        </div>
      </div>
    </div>
  );
}

function Summary({ data, onPick }: { data: Ledger; onPick: (t: Tab) => void }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  const r = data.receivables;
  const p = data.payables;

  return (
    <div>
      <div className="grid gap-3 sm:grid-cols-2">
        <SummaryCard
          label={t("ledger.owedToYou")}
          amount={money(r.total_cents)}
          lines={[
            {
              text: r.overdue_cents > 0 ? t("ledger.overdueAmount", { amount: money(r.overdue_cents) }) : t("ledger.nothingOverdue"),
              tone: r.overdue_cents > 0 ? "late" : undefined,
            },
            { text: t("ledger.expected30", { amount: money(r.expected_30d_cents) }) },
          ]}
          onClick={() => onPick("invoices")}
        />
        <SummaryCard
          label={t("ledger.youOwe")}
          amount={money(p.total_cents)}
          lines={[
            { text: t("ledger.due14", { amount: money(p.due_14d_cents) }) },
            ...(p.scheduled_cents > 0 ? [{ text: t("ledger.scheduled", { amount: money(p.scheduled_cents) }), tone: "done" as const }] : []),
          ]}
          onClick={() => onPick("bills")}
        />
      </div>
      {data.sales.count > 0 && (
        <p className="mt-3 text-sm text-muted-foreground">
          {t("ledger.sales", { amount: money(data.sales.total_cents), count: data.sales.count, days: data.sales.days })}
        </p>
      )}
    </div>
  );
}

function SummaryCard({
  label,
  amount,
  lines,
  onClick,
}: {
  label: string;
  amount: string;
  lines: { text: string; tone?: "late" | "done" }[];
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="min-w-0 rounded-lg border border-border bg-card p-4 text-left transition-colors hover:border-ink/30 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris sm:p-5"
    >
      <span className="block text-sm text-muted-foreground">{label}</span>
      <span className="mt-1 block text-3xl font-semibold tracking-tight text-ink tabular-nums">{amount}</span>
      <span className="mt-2 block space-y-0.5">
        {lines.map((l) => (
          <span
            key={l.text}
            className={cn(
              "block text-sm",
              l.tone === "late" ? `font-medium ${CAROB_TEXT}` : l.tone === "done" ? "text-verdigris-deep" : "text-muted-foreground",
            )}
          >
            {l.text}
          </span>
        ))}
      </span>
    </button>
  );
}

function Tabs({ tab, onChange, counts }: { tab: Tab; onChange: (t: Tab) => void; counts: Record<Tab, number> }) {
  const { t } = useI18n();
  const refs = useRef<Record<Tab, HTMLButtonElement | null>>({ invoices: null, bills: null });

  const onKeyDown = (e: React.KeyboardEvent) => {
    const i = TABS.indexOf(tab);
    let next: Tab | undefined;
    if (e.key === "ArrowRight") next = TABS[(i + 1) % TABS.length];
    else if (e.key === "ArrowLeft") next = TABS[(i - 1 + TABS.length) % TABS.length];
    else if (e.key === "Home") next = TABS[0];
    else if (e.key === "End") next = TABS[TABS.length - 1];
    if (next) {
      e.preventDefault();
      onChange(next);
      refs.current[next]?.focus();
    }
  };

  return (
    <div
      role="tablist"
      aria-label={t("ledger.tabsLabel")}
      onKeyDown={onKeyDown}
      className="inline-flex max-w-full flex-wrap gap-1 rounded-lg border border-border bg-card p-1"
    >
      {TABS.map((key) => {
        const selected = key === tab;
        return (
          <button
            key={key}
            ref={(el) => {
              refs.current[key] = el;
            }}
            type="button"
            role="tab"
            id={`ledger-tab-${key}`}
            aria-selected={selected}
            aria-controls={`ledger-panel-${key}`}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(key)}
            className={cn(
              "inline-flex min-h-9 items-center gap-2 rounded-md px-3 text-sm font-medium transition-colors",
              "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris",
              selected ? "bg-ink text-white" : "text-ink/80 hover:bg-muted hover:text-ink",
            )}
          >
            {t(key === "invoices" ? "ledger.tabInvoices" : "ledger.tabBills")}
            <span
              className={cn(
                "rounded-full px-1.5 text-xs leading-5 font-semibold tabular-nums",
                selected ? "bg-white/20 text-white" : "bg-secondary text-ink/80",
              )}
            >
              {counts[key]}
            </span>
          </button>
        );
      })}
    </div>
  );
}

function InvoicesPanel({ data }: { data: Ledger }) {
  const { t } = useI18n();
  const r = data.receivables;
  return (
    <div className="space-y-8">
      <AgeingBar title={t("ledger.ageingTitle")} buckets={r.ageing} total={r.total_cents} />
      <Section title={t("ledger.invoicesTitle")} subtitle={t("ledger.invoicesSubtitle")}>
        <InvoiceList items={r.items} />
      </Section>
      {r.customers.length > 0 && (
        <Section title={t("ledger.customersTitle")} subtitle={t("ledger.customersSubtitle")}>
          <CustomerHabits customers={r.customers} />
        </Section>
      )}
      <p className="text-sm text-muted-foreground">{t("ledger.approvalNote")}</p>
    </div>
  );
}

function BillsPanel({ data }: { data: Ledger }) {
  const { t } = useI18n();
  const p = data.payables;
  return (
    <div className="space-y-8">
      <AgeingBar title={t("ledger.dueTitle")} buckets={p.ageing} total={p.total_cents} />
      <Section title={t("ledger.billsTitle")} subtitle={t("ledger.billsSubtitle")}>
        <BillList items={p.items} />
      </Section>
      <p className="text-sm text-muted-foreground">{t("ledger.approvalNote")}</p>
    </div>
  );
}
