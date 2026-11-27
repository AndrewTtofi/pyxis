"use client";

import { ChevronDown } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";

import { AppShell, useShell } from "@/components/app-shell";
import { CashflowTotals } from "@/components/cashflow/cashflow-summary";
import { EventsList } from "@/components/cashflow/events-list";
import { ForecastOverview } from "@/components/cashflow/forecast-overview";
import { WeeklyView } from "@/components/cashflow/weekly-view";
import { WhatIfPanel } from "@/components/cashflow/what-if-panel";
import { LoadError } from "@/components/load-error";
import { MobileDisclosure } from "@/components/ui/mobile-disclosure";
import { Section, Skeleton } from "@/components/section";
import { TransactionsPanel } from "@/components/transactions-panel";
import { type Cashflow, cashflowApi } from "@/lib/cashflow-api";
import { useI18n } from "@/lib/i18n";
import { DATA_CHANGED_EVENT, useApi } from "@/lib/use-api";

// The forecast headline (ForecastOverview) is this page's h1: it answers "how is my cash?" before the detail,
// and the tabs under it hold the plan, the growth plan, the expected payments (with the what-ifs) and the activity.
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

  // A what-if moves the forecast on top of the page too: refetch everything.
  const changed = async () => void window.dispatchEvent(new Event(DATA_CHANGED_EVENT));

  return (
    <ForecastOverview
      onChanged={refresh}
      payments={
        <Loaded cf={cf}>
          {(data) => (
            <div className="space-y-6 sm:space-y-10">
              <CashflowTotals s={data.summary} />
              <ScenarioDisclosure>
                <WhatIfPanel data={data} onChanged={changed} />
              </ScenarioDisclosure>
              <div className="grid gap-6 sm:gap-10 xl:grid-cols-[minmax(0,1fr)_minmax(0,26rem)] xl:gap-8">
                <Section title={t("cashflow.events.title")} subtitle={t("cashflow.events.subtitle")}>
                  <EventsList events={data.events} plan={data.adjustments} />
                </Section>
                <MobileDisclosure
                  summary={t("cashflow.weeks.title")}
                  desktopTitle={<SectionHeading title={t("cashflow.weeks.title")} subtitle={t("cashflow.weeks.subtitle")} />}
                >
                  <WeeklyView weeks={data.weeks} />
                </MobileDisclosure>
              </div>
            </div>
          )}
        </Loaded>
      }
      transactions={<TransactionsPanel />}
    />
  );
}

/** The what-ifs, secondary to the expected payments: closed unless a link asked for them (#whatifs). */
function ScenarioDisclosure({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(() => /what-?ifs?/i.test(window.location.hash + window.location.search));
  return (
    <details
      open={open}
      onToggle={(e) => setOpen(e.currentTarget.open)}
      className="group rounded-lg border border-border bg-card px-4 py-1 open:pb-4"
      data-testid="scenario-disclosure"
    >
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 rounded font-semibold text-ink focus-visible:outline-2 focus-visible:outline-verdigris [&::-webkit-details-marker]:hidden">
        <ChevronDown aria-hidden className="size-4 shrink-0 transition-transform group-open:rotate-180" />
        {t("cashflow.whatif.disclosure")}
      </summary>
      <div className="mt-3">{children}</div>
    </details>
  );
}

function SectionHeading({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div className="mb-3">
      <h2 className="text-lg font-semibold text-ink">{title}</h2>
      <p className="text-sm text-muted-foreground">{subtitle}</p>
    </div>
  );
}

function Loaded({ cf, children }: { cf: ReturnType<typeof useApi<Cashflow>>; children: (data: Cashflow) => ReactNode }) {
  if (cf.error && !cf.data) return <LoadError error={cf.error} onRetry={cf.refresh} />;
  if (!cf.data) {
    return (
      <div className="space-y-6" aria-busy="true">
        <Skeleton className="h-28" />
        <Skeleton className="h-72" />
      </div>
    );
  }
  return children(cf.data);
}
