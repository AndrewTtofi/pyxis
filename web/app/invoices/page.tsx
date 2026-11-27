"use client";

import { AppShell, PageHeader } from "@/components/app-shell";
import { LedgerView } from "@/components/ledger/ledger-view";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("ledger.title")} subtitle={t("ledger.subtitle")} />
      <LedgerView />
    </AppShell>
  );
}
