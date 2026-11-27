"use client";

import { useEffect } from "react";

import { AppShell, PageHeader, useShell } from "@/components/app-shell";
import { CashflowSummaryView } from "@/components/cashflow/cashflow-summary";
import { EventsList } from "@/components/cashflow/events-list";
import { WeeklyView } from "@/components/cashflow/weekly-view";
import { WhatIfPanel } from "@/components/cashflow/what-if-panel";
import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { type Cashflow, cashflowApi } from "@/lib/cashflow-api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("cashflow.title")} subtitle={t("cashflow.subtitle")} />
      <CashflowPage />
    </AppShell>
  );
}

function CashflowPage() {
  const { t } = useI18n();
  const { connection } = useShell();
  const cf = useApi<Cashflow>(connection?.connected ? cashflowApi.path : null);
  const { refresh } = cf;

  useEffect(() => {
    const onReset = () => void refresh();
    window.addEventListener("tameio:reset", onReset);
    return () => window.removeEventListener("tameio:reset", onReset);
  }, [refresh]);

  if (cf.error && !cf.data) return <LoadError error={cf.error} onRetry={refresh} />;
  const data = cf.data;
  if (!data) {
    return (
      <div className="space-y-6" aria-busy="true">
        <Skeleton className="h-28" />
        <Skeleton className="h-72" />
        <Skeleton className="h-96" />
      </div>
    );
  }

  return (
    <div className="space-y-12">
      <CashflowSummaryView s={data.summary} />

      <Section title={t("cashflow.weeks.title")} subtitle={t("cashflow.weeks.subtitle")}>
        <WeeklyView weeks={data.weeks} />
      </Section>

      <div className="grid gap-12 xl:grid-cols-[minmax(0,1fr)_22rem] xl:gap-8">
        <div className="min-w-0 xl:col-start-2 xl:row-start-1">
          <div className="xl:sticky xl:top-6">
            <WhatIfPanel data={data} onChanged={refresh} />
          </div>
        </div>
        <Section
          title={t("cashflow.events.title")}
          subtitle={t("cashflow.events.subtitle")}
          className="xl:col-start-1 xl:row-start-1"
        >
          <EventsList events={data.events} plan={data.adjustments} />
        </Section>
      </div>
    </div>
  );
}
