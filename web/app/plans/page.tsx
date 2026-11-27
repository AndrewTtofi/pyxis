"use client";

import { useState } from "react";

import { AppShell, PageHeader } from "@/components/app-shell";
import { GuidedPlan } from "@/components/guided/guided-plan";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import type { GuidedPlan as Plan } from "@/lib/funding-api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

export default function Page() {
  const { t } = useI18n();
  const { data, error, refresh } = useApi<{ plans: Plan[] }>("/plans?workspace=business");
  const [edited, setEdited] = useState<Record<number, Plan>>({});
  return (
    <AppShell>
      <PageHeader title={t("guided.title")} subtitle={t("guided.subtitle")} />
      {error ? (
        <LoadError error={error} onRetry={refresh} />
      ) : !data ? (
        <Skeleton className="h-96" />
      ) : data.plans.length === 0 ? (
        <p className="rounded-lg border border-border bg-card p-6 text-base text-ink">{t("guided.none")}</p>
      ) : (
        <div className="space-y-6">
          {data.plans.map((p) => (
            <GuidedPlan key={p.id} plan={edited[p.id] ?? p} onChange={(np) => setEdited((e) => ({ ...e, [np.id]: np }))} />
          ))}
        </div>
      )}
    </AppShell>
  );
}
