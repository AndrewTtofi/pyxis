"use client";

import { useCallback, useEffect, useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { ExistingLoans } from "@/components/banking/existing-loans";
import { FinancingOffer } from "@/components/financing-offer";
import { Grow } from "@/components/financing/grow";
import { LenderView } from "@/components/financing/lender-view";
import { NoOfferYet, OfferDetails } from "@/components/financing/offer-details";
import { Options } from "@/components/financing/options";
import { Situation } from "@/components/financing/situation";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { api, type Proposal } from "@/lib/api";
import { applyOffer, FINANCING_PATH, type Financing } from "@/lib/financing-api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { MoreDetails } from "@/components/ui/decision";
import { PageTabs } from "@/components/ui/page-tabs";
import { cn } from "@/lib/utils";

export function FinancingView() {
  const { t } = useI18n();
  const [ready, setReady] = useState(false);
  const [proposals, setProposals] = useState<Proposal[]>();
  const [busy, setBusy] = useState(false);
  const [applyError, setApplyError] = useState<Error>();
  const fin = useApi<Financing>(ready ? FINANCING_PATH : null);

  // Like the overview, refresh the agents first so an offer appears as soon as the plan is decided.
  const sync = useCallback(async () => {
    try {
      setProposals(await api.post<Proposal[]>("/agents/run"));
    } catch {
      // The page still works without fresh proposals; the financing call reports real errors.
    }
    setReady(true);
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- load once on mount
    void sync();
  }, [sync]);

  const { refresh } = fin;
  useEffect(() => {
    const onReset = () => void sync().then(refresh);
    window.addEventListener("pyxis:reset", onReset);
    return () => window.removeEventListener("pyxis:reset", onReset);
  }, [sync, refresh]);

  const data = fin.data;
  const proposal = data?.offer ? proposals?.find((p) => p.id === data.offer?.proposal_id) : undefined;

  async function apply() {
    if (!data?.offer) return;
    setBusy(true);
    setApplyError(undefined);
    try {
      await applyOffer(data.offer.proposal_id);
    } catch (e) {
      setApplyError(e as Error);
    }
    try {
      setProposals(await api.get<Proposal[]>("/proposals"));
    } catch {
      // keep the previous list
    }
    await refresh();
    setBusy(false);
  }

  const loan = data?.options.find((o) => o.id === "loan");
  const defaultAmount = data?.offer?.amount_cents || loan?.amount_cents || data?.lender.indicative_limit_cents || 500_000;

  return (
    <>
      <PageHeader title={t("financing.title")} subtitle={t("financing.subtitle")} />

      {fin.error && !data && <LoadError error={fin.error} onRetry={fin.refresh} />}

      {!data && !fin.error && (
        <div aria-live="polite" className="space-y-4">
          <p className="text-sm text-muted-foreground">{t("financing.loading")}</p>
          <Skeleton className="h-8 w-full max-w-2xl" />
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-64 w-full" />
        </div>
      )}

      {data && (
        <div className={cn("min-w-0 transition-opacity", fin.loading && "opacity-70")} aria-busy={fin.loading}>
          <PageTabs
            label={t("financing.tabs.label")}
            tabs={[
              {
                id: "gap",
                label: t("financing.tabs.gap"),
                content: (
                  <div className="flex min-w-0 flex-col gap-8">
                    <Situation data={data} />
                    {proposal && (proposal.status === "proposed" || proposal.status === "executed") && (
                      <FinancingOffer offer={proposal} busy={busy} onApply={apply} />
                    )}
                    {applyError && <LoadError error={applyError} onRetry={apply} />}
                    {data.offer ? (
                      <OfferDetails offer={data.offer} today={data.today} />
                    ) : (
                      data.situation.gap_cents > 0 && <NoOfferYet s={data.situation} />
                    )}
                  </div>
                ),
              },
              { id: "grow", label: t("financing.tabs.grow"), content: <Grow /> },
              {
                id: "options",
                label: t("financing.tabs.options"),
                content: (
                  <div className="flex min-w-0 flex-col gap-8">
                    <Options options={data.options} gapCents={data.situation.gap_cents} defaultAmount={defaultAmount} covered={data.offer?.status === "executed"} />
                    <MoreDetails summary={t("financing.lender.title")}>
                      <LenderView lender={data.lender} noGap={data.situation.gap_cents === 0} />
                    </MoreDetails>
                    <ExistingLoans />
                  </div>
                ),
              },
            ]}
          />
          <MoreDetails summary={t("financing.notice.title")} className="mt-10">
            <p role="note" className="text-sm text-muted-foreground">
              {t("financing.notice")}
            </p>
          </MoreDetails>
        </div>
      )}
    </>
  );
}
