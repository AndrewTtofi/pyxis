"use client";

import { useCallback, useEffect, useState } from "react";

import { AccountsPanel } from "@/components/accounts-panel";
import { AppFooter } from "@/components/app-footer";
import { AppHeader } from "@/components/app-header";
import { AuditPanel } from "@/components/audit-panel";
import { ConnectPanel } from "@/components/connect-panel";
import { FinancingOffer } from "@/components/financing-offer";
import { ForecastHero } from "@/components/forecast-hero";
import { LoadError } from "@/components/load-error";
import { PlanPanel } from "@/components/plan-panel";
import { Skeleton } from "@/components/section";
import { TransactionsPanel } from "@/components/transactions-panel";
import { api, type Connection, type Forecast, type Proposal } from "@/lib/api";
import { useApi } from "@/lib/use-api";

export function Dashboard() {
  const status = useApi<Connection>("/bank/status");
  const conn = status.data;
  const connected = !!conn?.connected;
  const forecast = useApi<Forecast>(connected ? "/forecast" : null);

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
    await forecast.refresh();
    try {
      setProposals(await api.get<Proposal[]>("/proposals"));
    } catch (e) {
      setPlanError(e as Error);
    }
    setAuditKey((k) => k + 1);
  }, [forecast]);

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
    await status.refresh();
  }, [status]);

  const resetDemo = useCallback(async () => {
    await api.post("/demo/reset");
    setProposals(undefined);
    await status.refresh();
    window.scrollTo({ top: 0 });
  }, [status]);

  const offer = proposals?.find((p) => p.agent === "financing" && (p.status === "proposed" || p.status === "executed"));

  return (
    <>
      <AppHeader mockMode={conn?.mock_mode} />
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 pb-20 sm:px-6">
        {status.error && (
          <div className="py-10">
            <LoadError error={status.error} onRetry={status.refresh} />
          </div>
        )}
        {status.loading && !conn && <Skeleton className="mt-10 h-64" />}
        {conn && !conn.connected && <ConnectPanel />}
        {connected && (
          <>
            <ForecastHero forecast={forecast.data} error={forecast.error} onRetry={forecast.refresh} />
            {offer && (
              <div className="mt-8">
                <FinancingOffer offer={offer} busy={busy.has(offer.id)} onApply={() => approve([offer.id])} />
              </div>
            )}
            <div className="grid gap-10 pt-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
              <div className="flex min-w-0 flex-col gap-12">
                <PlanPanel
                  proposals={proposals}
                  error={planError}
                  busy={busy}
                  onApprove={approve}
                  onReject={reject}
                  onRetry={runAgents}
                />
                <TransactionsPanel />
              </div>
              <div className="flex min-w-0 flex-col gap-12">
                <AccountsPanel onDisconnect={disconnect} />
                <AuditPanel refreshKey={auditKey} />
              </div>
            </div>
          </>
        )}
      </main>
      <AppFooter mockMode={conn?.mock_mode} onReset={resetDemo} />
    </>
  );
}
