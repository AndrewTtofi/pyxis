"use client";

import { NextMoves } from "@/components/actions/next-moves";
import { AppShell, PageHeader } from "@/components/app-shell";
import { JiniusSupplierInvites } from "@/components/jinius/supplier-invites";
import { LedgerSuggestions, LedgerView, useLedger } from "@/components/ledger/ledger-view";
import { GetPaid } from "@/components/pay/get-paid";
import { PageTabs } from "@/components/ui/page-tabs";
import { useI18n } from "@/lib/i18n";

function InvoicesTabs() {
  const { t } = useI18n();
  const { data } = useLedger();
  return (
    <PageTabs
      label={t("ledger.tabsLabel")}
      tabs={[
        { id: "owed", label: t("ledger.tabInvoices"), count: data?.receivables.count, content: <LedgerView tab="owed" /> },
        { id: "bills", label: t("ledger.tabBills"), count: data?.payables.count, content: <LedgerView tab="bills" /> },
        {
          id: "suggests",
          label: t("ledger.tabSuggests"),
          content: (
            <div className="space-y-10">
              <NextMoves
                workspace="business"
                filter={(a) => a.kind === "batch"}
                title={t("moves.here")}
                subtitle=""
                shown={2}
                hideWhenEmpty
                testId="invoices-next-moves"
              />
              <LedgerSuggestions />
              <JiniusSupplierInvites />
            </div>
          ),
        },
        { id: "get-paid", label: t("ledger.tabGetPaid"), content: <GetPaid /> },
      ]}
    />
  );
}

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("ledger.title")} subtitle={t("ledger.subtitle")} />
      <InvoicesTabs />
    </AppShell>
  );
}
