"use client";

import { Suspense } from "react";

import { AppShell, PageHeader } from "@/components/app-shell";
import { FundingView } from "@/components/funding/funding-view";
import { Skeleton } from "@/components/section";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("funding.title")} subtitle={t("funding.subtitle")} />
      <Suspense fallback={<Skeleton className="h-96" />}>
        <FundingView />
      </Suspense>
    </AppShell>
  );
}
