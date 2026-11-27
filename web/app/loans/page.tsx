"use client";

import { Suspense } from "react";

import { AppShell, PageHeader } from "@/components/app-shell";
import { LoansView } from "@/components/loans/loan-flow";
import { Skeleton } from "@/components/section";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("loans.title")} subtitle={t("loans.subtitle.business")} />
      <Suspense fallback={<Skeleton className="h-96" />}>
        <LoansView workspace="business" />
      </Suspense>
    </AppShell>
  );
}
