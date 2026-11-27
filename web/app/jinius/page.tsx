"use client";

import { AppShell, PageHeader } from "@/components/app-shell";
import { JiniusActivityView } from "@/components/jinius/activity";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("jinius.page.title")} subtitle={t("jinius.page.subtitle")} />
      <JiniusActivityView />
    </AppShell>
  );
}
