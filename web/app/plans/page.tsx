"use client";

import { useState } from "react";

import { AppShell, PageHeader } from "@/components/app-shell";
import { GuidedPlan } from "@/components/guided/guided-plan";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { MoreDetails } from "@/components/ui/decision";
import type { GuidedPlan as Plan } from "@/lib/funding-api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

/** Running plans first; finished and stopped ones wait behind "Finished plans" so the page stays short. */
function PlanList({ plans, onChange }: { plans: Plan[]; onChange: (p: Plan) => void }) {
  const { t } = useI18n();
  const active = plans.filter((p) => p.status === "active");
  const past = plans.filter((p) => p.status !== "active");
  const list = (ps: Plan[]) => (
    <div className="space-y-6">
      {ps.map((p) => (
        <GuidedPlan key={p.id} plan={p} onChange={onChange} />
      ))}
    </div>
  );
  if (!active.length) return list(past);
  return (
    <div className="space-y-6">
      {list(active)}
      {past.length > 0 && <MoreDetails summary={t("guided.past", { count: past.length })}>{list(past)}</MoreDetails>}
    </div>
  );
}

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
        <PlanList plans={data.plans.map((p) => edited[p.id] ?? p)} onChange={(np) => setEdited((e) => ({ ...e, [np.id]: np }))} />
      )}
    </AppShell>
  );
}
