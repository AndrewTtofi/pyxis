"use client";

import { useEffect } from "react";

import { AppShell, useShell } from "@/components/app-shell";
import { CashflowSummaryView } from "@/components/cashflow/cashflow-summary";
import { EventsList } from "@/components/cashflow/events-list";
import { ForecastOverview } from "@/components/cashflow/forecast-overview";
import { WeeklyView } from "@/components/cashflow/weekly-view";
import { WhatIfPanel } from "@/components/cashflow/what-if-panel";
import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { TransactionsPanel } from "@/components/transactions-panel";
import { type Cashflow, cashflowApi } from "@/lib/cashflow-api";
import { useI18n } from "@/lib/i18n";
import { DATA_CHANGED_EVENT, useApi } from "@/lib/use-api";

// The forecast headline (ForecastOverview) is this page's h1: it answers "how is my cash?" before the detail.
export default function Page() {
  return (
    <AppShell>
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
    window.addEventListener("pyxis:reset", onReset);
    return () => window.removeEventListener("pyxis:reset", onReset);
  }, [refresh]);

  return (
    <>
      <ForecastOverview onChanged={refresh} />
      <div className="mt-16 border-t border-border pt-10">
        <h2 className="text-2xl font-semibold tracking-tight text-ink">{t("cashflow.title")}</h2>
        <p className="mt-1.5 max-w-3xl text-muted-foreground">{t("cashflow.subtitle")}</p>
        <div className="mt-8">
          <CashflowDetail cf={cf} />
        </div>
      </div>
    </>
  );
}

function CashflowDetail({ cf }: { cf: ReturnType<typeof useApi<Cashflow>> }) {
  const { t } = useI18n();
  const { refresh } = cf;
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
            {/* A what-if moves the forecast on top of the page too: refetch everything. */}
            <WhatIfPanel data={data} onChanged={async () => void window.dispatchEvent(new Event(DATA_CHANGED_EVENT))} />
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
      <TransactionsPanel />
    </div>
  );
}
