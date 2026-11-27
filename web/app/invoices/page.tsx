"use client";

import { AppShell, PageHeader } from "@/components/app-shell";
import { JiniusSupplierInvites } from "@/components/jinius/supplier-invites";
import { LedgerView } from "@/components/ledger/ledger-view";
import { GetPaid } from "@/components/pay/get-paid";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("ledger.title")} subtitle={t("ledger.subtitle")} />
      <LedgerView />
      <JiniusSupplierInvites className="mt-10" />
      <div className="mt-10">
        <GetPaid />
      </div>
    </AppShell>
  );
}
