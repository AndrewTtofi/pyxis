"use client";

import { AppShell, PageHeader } from "@/components/app-shell";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("financing.title")} />
    </AppShell>
  );
}
