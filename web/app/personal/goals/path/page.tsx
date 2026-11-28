"use client";

import { Suspense } from "react";

import { AppShell, PageHeader } from "@/components/app-shell";
import { GoalPathPage } from "@/components/goals/goal-path";
import { Skeleton } from "@/components/section";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("goals.title")} subtitle={t("path.subtitle")} />
      <Suspense fallback={<Skeleton className="h-96" />}>
        <GoalPathPage />
      </Suspense>
    </AppShell>
  );
}
