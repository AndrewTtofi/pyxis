"use client";

import { useEffect } from "react";

import { AppShell, PageHeader, useShell } from "@/components/app-shell";
import { LoadError } from "@/components/load-error";
import { KeyFigures } from "@/components/reports/key-figures";
import { MonthlyChart } from "@/components/reports/monthly-chart";
import { PdfButton } from "@/components/reports/pdf-button";
import { CustomersChart, SuppliersChart } from "@/components/reports/people-charts";
import { DailyChart, WeekdayChart } from "@/components/reports/sales-charts";
import { SpendingChart } from "@/components/reports/spending-chart";
import { Skeleton } from "@/components/section";
import { PageTabs } from "@/components/ui/page-tabs";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { type Reports, reportsApi } from "@/lib/reports-api";
import { useApi } from "@/lib/use-api";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("reports.title")} subtitle={t("reports.subtitle")} action={<PdfButton />} />
      <ReportsPage />
    </AppShell>
  );
}

function ReportsPage() {
  const { t, locale } = useI18n();
  const { connection } = useShell();
  const rep = useApi<Reports>(connection?.connected ? reportsApi.path : null);
  const { refresh } = rep;

  useEffect(() => {
    const onReset = () => void refresh();
    window.addEventListener("pyxis:reset", onReset);
    return () => window.removeEventListener("pyxis:reset", onReset);
  }, [refresh]);

  if (rep.error && !rep.data) return <LoadError error={rep.error} onRetry={refresh} />;
  const data = rep.data;
  if (!data) {
    return (
      <div className="space-y-6" aria-busy="true">
        <Skeleton className="h-40" />
        <Skeleton className="h-96" />
        <Skeleton className="h-72" />
      </div>
    );
  }

  const first = data.months[0];
  const last = data.months.at(-1);
  const since = first?.start ?? data.history_start;

  return (
    <PageTabs
      label={t("reports.tabs")}
      tabs={[
        {
          id: "summary",
          label: t("reports.tab.summary"),
          content: (
            <div className="space-y-4">
              <KeyFigures k={data.key} />
              {first && last && (
                <p className="text-sm text-muted-foreground">
                  {t("reports.basis", {
                    start: formatDate(first.start, locale, "long"),
                    end: formatDate(last.end, locale, "long"),
                  })}
                </p>
              )}
            </div>
          ),
        },
        { id: "months", label: t("reports.tab.months"), content: <MonthlyChart months={data.months} /> },
        { id: "spending", label: t("reports.tab.spending"), content: <SpendingChart periods={data.spending} /> },
        {
          id: "sales",
          label: t("reports.tab.sales"),
          content: (
            <div className="space-y-14">
              <WeekdayChart weekdays={data.weekdays} />
              <DailyChart daily={data.daily} />
            </div>
          ),
        },
        {
          id: "people",
          label: t("reports.tab.people"),
          content: (
            <div className="grid gap-14 xl:grid-cols-2 xl:gap-8">
              <CustomersChart customers={data.customers} since={since} terms={data.key.payment_terms_days} />
              <SuppliersChart suppliers={data.suppliers} since={since} />
            </div>
          ),
        },
      ]}
    />
  );
}
