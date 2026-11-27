"use client";

import { AppShell, PageHeader } from "@/components/app-shell";
import { StaffView } from "@/components/staff/staff-view";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("staff.title")} subtitle={t("staff.subtitle")} />
      <StaffView />
    </AppShell>
  );
}
