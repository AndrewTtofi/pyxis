"use client";

import { Suspense } from "react";

import { AppShell, PageHeader } from "@/components/app-shell";
import { BigGoalsView } from "@/components/goals/big-goals";
import { Skeleton } from "@/components/section";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("goals.title")} subtitle={t("goals.subtitle")} />
      <Suspense fallback={<Skeleton className="h-96" />}>
        <BigGoalsView />
      </Suspense>
    </AppShell>
  );
}
