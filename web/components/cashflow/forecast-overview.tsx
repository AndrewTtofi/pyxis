"use client";

import { type ReactNode, useCallback, useEffect, useState } from "react";

import { ALERTS_REFRESH_EVENT } from "@/components/alerts/types";
import { useShell } from "@/components/app-shell";
import { AuditPanel } from "@/components/audit-panel";
import { CashflowTabs } from "@/components/cashflow/cashflow-tabs";
import { Grow } from "@/components/financing/grow";
import { FinancingOffer } from "@/components/financing-offer";
import { ForecastHero, HERO_CHART_ID } from "@/components/forecast-hero";
import { NowGrow } from "@/components/growth/now-grow";
import { WinWinStrip } from "@/components/growth/win-win-strip";
import { PlanPanel } from "@/components/plan-panel";
import { SignalStrip } from "@/components/signal-strip";
import { MoreDetails } from "@/components/ui/decision";
import { api, type Forecast, type Proposal } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { GROWTH_TRAJECTORY_PATH, type GrowthTrajectory } from "@/lib/growth-api";
import { DATA_CHANGED_EVENT, useApi } from "@/lib/use-api";

/**
 * /cashflow: the forecast hero (headline + chart, 90 days / 12 months, with the win-win under the 12-month view)
 * always on top, then tabs. Plan (default) holds the bridge ("Apply in one tap"), "Now grow" and the agents'
 * plan with "Approve all"; Grow is the growth plan; Expected payments (with the what-ifs) and Activity get their
 * content from the page. `onChanged` runs
 * after the owner approves or rejects something, so the rest of the page can refetch.
 */
export function ForecastOverview({
  onChanged,
  payments,
  transactions,
}: {
  onChanged?: () => void;
  payments: ReactNode;
  transactions: ReactNode;
}) {
  const { t } = useI18n();
  const { connection: conn } = useShell();
  const connected = !!conn?.connected;
  const forecast = useApi<Forecast>(connected ? "/forecast" : null);
  const path = useApi<GrowthTrajectory>(connected ? GROWTH_TRAJECTORY_PATH : null);

  const [proposals, setProposals] = useState<Proposal[]>();
  const [planError, setPlanError] = useState<Error>();
  const [busy, setBusy] = useState<Set<number>>(new Set());
  // The proposal being executed right now, so a multi-second live approval says what it's doing.
  const [current, setCurrent] = useState<number>();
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
    onChanged?.();
  }, [forecast, path, onChanged]);

  const approve = useCallback(
    async (ids: number[]) => {
      setBusy(new Set(ids));
      for (const id of ids) {
        setCurrent(id);
        try {
          await api.post(`/proposals/${id}/approve`);
        } catch (e) {
          setPlanError(e as Error);
          break;
        }
      }
      setCurrent(undefined);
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

  const pending = (proposals ?? []).filter((p) => p.agent !== "financing" && p.status === "proposed").length;

  if (!connected) return null;
  return (
    <>
      <ForecastHero forecast={forecast.data} error={forecast.error} onRetry={forecast.refresh} path={path.data} />
      <CashflowTabs
        ready={!!forecast.data}
        badges={{ plan: pending }}
        panels={{
          plan: (
            <div className="flex min-w-0 flex-col gap-6">
              {offer && <FinancingOffer offer={offer} busy={busy.has(offer.id)} onApply={() => approve([offer.id])} />}
              {/* After the bridge: the growth package the bank funds (the demo's last beat). */}
              {path.data && (offer?.status === "executed" || path.data.application) && path.data.loan.amount_cents > 0 && (
                <>
                  <NowGrow data={path.data} chartId={HERO_CHART_ID} />
                  <WinWinStrip data={path.data} />
                </>
              )}
              <PlanPanel
                proposals={proposals}
                error={planError}
                busy={busy}
                current={current}
                onApprove={approve}
                onReject={reject}
                onRetry={runAgents}
              />
            </div>
          ),
          payments: (
            <div className="space-y-4 sm:space-y-10">
              {payments}
              {!!forecast.data?.signals?.length && (
                <MoreDetails summary={t("signal.title")}>
                  <SignalStrip signals={forecast.data.signals} />
                </MoreDetails>
              )}
            </div>
          ),
          grow: <Grow compact />,
          activity: (
            <div className="grid gap-8 lg:grid-cols-2">
              <AuditPanel refreshKey={auditKey} />
              {transactions}
            </div>
          ),
        }}
      />
    </>
  );
}
