"use client";

import { useCallback, useEffect, useState } from "react";

import { AccountsPanel } from "@/components/accounts-panel";
import { ALERTS_REFRESH_EVENT } from "@/components/alerts/types";
import { useShell } from "@/components/app-shell";
import { AuditPanel } from "@/components/audit-panel";
import { ConnectPanel } from "@/components/connect-panel";
import { FinancingOffer } from "@/components/financing-offer";
import { ForecastHero, HERO_CHART_ID } from "@/components/forecast-hero";
import { NowGrow } from "@/components/growth/now-grow";
import { PlanPanel } from "@/components/plan-panel";
import { TransactionsPanel } from "@/components/transactions-panel";
import { api, type Forecast, type Proposal } from "@/lib/api";
import { GROWTH_TRAJECTORY_PATH, type GrowthTrajectory } from "@/lib/growth-api";
import { DATA_CHANGED_EVENT, useApi } from "@/lib/use-api";

export function Dashboard() {
  const { connection: conn, refreshConnection } = useShell();
  const connected = !!conn?.connected;
  const forecast = useApi<Forecast>(connected ? "/forecast" : null);
  const path = useApi<GrowthTrajectory>(connected ? GROWTH_TRAJECTORY_PATH : null);

  const [proposals, setProposals] = useState<Proposal[]>();
  const [planError, setPlanError] = useState<Error>();
  const [busy, setBusy] = useState<Set<number>>(new Set());
  const [auditKey, setAuditKey] = useState(0);

  const runAgents = useCallback(async () => {
    setPlanError(undefined);
    try {
      setProposals(await api.post<Proposal[]>("/agents/run"));
    } catch (e) {
      setPlanError(e as Error);
    }
    setAuditKey((k) => k + 1);
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- start the agents once connected
    if (connected) void runAgents();
  }, [connected, runAgents]);

  const afterChange = useCallback(async () => {
    await Promise.all([forecast.refresh(), path.refresh()]);
    try {
      setProposals(await api.get<Proposal[]>("/proposals"));
    } catch (e) {
      setPlanError(e as Error);
    }
    setAuditKey((k) => k + 1);
    window.dispatchEvent(new Event(ALERTS_REFRESH_EVENT));
  }, [forecast, path]);

  const approve = useCallback(
    async (ids: number[]) => {
      setBusy(new Set(ids));
      for (const id of ids) {
        try {
          await api.post(`/proposals/${id}/approve`);
        } catch (e) {
          setPlanError(e as Error);
          break;
        }
      }
      setBusy(new Set());
      await afterChange();
    },
    [afterChange],
  );

  const reject = useCallback(
    async (id: number) => {
      setBusy(new Set([id]));
      try {
        await api.post(`/proposals/${id}/reject`);
      } catch (e) {
        setPlanError(e as Error);
      }
      setBusy(new Set());
      await afterChange();
    },
    [afterChange],
  );

  const disconnect = useCallback(async () => {
    try {
      await api.delete("/bank/connection");
    } catch (e) {
      setPlanError(e as Error);
    }
    setProposals(undefined);
    await refreshConnection();
  }, [refreshConnection]);

  // The assistant approved something: show the new plan state.
  useEffect(() => {
    const onChange = () => {
      api.get<Proposal[]>("/proposals").then(setProposals, setPlanError);
      setAuditKey((k) => k + 1);
    };
    window.addEventListener(DATA_CHANGED_EVENT, onChange);
    return () => window.removeEventListener(DATA_CHANGED_EVENT, onChange);
  }, []);

  useEffect(() => {
    const onReset = () => setProposals(undefined);
    window.addEventListener("pyxis:reset", onReset);
    return () => window.removeEventListener("pyxis:reset", onReset);
  }, []);

  const offer = proposals?.find((p) => p.agent === "financing" && (p.status === "proposed" || p.status === "executed"));

  return (
    <>
      {conn && !conn.connected && <ConnectPanel />}
      {connected && (
        <>
          <ForecastHero forecast={forecast.data} error={forecast.error} onRetry={forecast.refresh} path={path.data} />
          {offer && (
            <div className="mt-8">
              <FinancingOffer offer={offer} busy={busy.has(offer.id)} onApply={() => approve([offer.id])} />
            </div>
          )}
          {/* After the bridge: the growth package the bank funds (the demo's last beat). */}
          {path.data && (offer?.status === "executed" || path.data.application) && path.data.loan.amount_cents > 0 && (
            <div className="mt-6">
              <NowGrow data={path.data} chartId={HERO_CHART_ID} />
            </div>
          )}
          <div className="grid gap-10 pt-12 xl:grid-cols-[minmax(0,1fr)_minmax(0,20rem)]">
            <div className="flex min-w-0 flex-col gap-12">
              <div id="plan" className="scroll-mt-6">
              <PlanPanel
                proposals={proposals}
                error={planError}
                busy={busy}
                onApprove={approve}
                onReject={reject}
                onRetry={runAgents}
              />
              </div>
              <TransactionsPanel />
            </div>
            <div className="flex min-w-0 flex-col gap-12">
              <AccountsPanel onDisconnect={disconnect} />
              <div id="activity" className="scroll-mt-6">
                <AuditPanel refreshKey={auditKey} />
              </div>
            </div>
          </div>
        </>
      )}
    </>
  );
}
