"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { History, type AgentFilter, type StatusFilter } from "@/components/agents/history";
import { Messages } from "@/components/agents/messages";
import { TeamGrid, TeamStats } from "@/components/agents/team";
import { Button } from "@/components/ui/button";
import { PageTabs } from "@/components/ui/page-tabs";
import { agentsApi, type AgentMessage, type AgentName, type AgentsSummary } from "@/lib/agents-api";
import type { Proposal } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

export function AgentsView() {
  const { t } = useI18n();
  const summary = useApi<AgentsSummary>("/agents/summary");
  const history = useApi<Proposal[]>("/agents/history");
  const messages = useApi<AgentMessage[]>("/agents/messages");

  const [status, setStatus] = useState<StatusFilter>("all");
  const [agent, setAgent] = useState<AgentFilter>("all");
  const [busy, setBusy] = useState<Set<number>>(new Set());
  const [running, setRunning] = useState(false);
  const [notice, setNotice] = useState<string>();
  const [actionError, setActionError] = useState<string>();
  const historyRef = useRef<HTMLDivElement>(null);

  const { refresh: refreshSummary } = summary;
  const { refresh: refreshHistory } = history;
  const { refresh: refreshMessages } = messages;
  const refreshAll = useCallback(async () => {
    await Promise.all([refreshSummary(), refreshHistory(), refreshMessages()]);
  }, [refreshSummary, refreshHistory, refreshMessages]);

  useEffect(() => {
    const onReset = () => void refreshAll();
    window.addEventListener("pyxis:reset", onReset);
    return () => window.removeEventListener("pyxis:reset", onReset);
  }, [refreshAll]);

  const run = useCallback(async () => {
    setRunning(true);
    setNotice(undefined);
    setActionError(undefined);
    const before = new Set((history.data ?? []).map((p) => p.id));
    try {
      const after = await agentsApi.run();
      const fresh = after.filter((p) => !before.has(p.id)).length;
      setNotice(fresh === 0 ? t("agents.run.none") : fresh === 1 ? t("agents.run.one") : t("agents.run.many", { count: fresh }));
    } catch (e) {
      setActionError(t("agents.actionError", { reason: (e as Error).message }));
    }
    await refreshAll();
    setRunning(false);
  }, [history.data, refreshAll, t]);

  const decide = useCallback(
    async (id: number, action: "approve" | "reject") => {
      setBusy(new Set([id]));
      setNotice(undefined);
      setActionError(undefined);
      try {
        await agentsApi[action](id);
      } catch (e) {
        setActionError(t("agents.actionError", { reason: (e as Error).message }));
      }
      await refreshAll();
      setBusy(new Set());
    },
    [refreshAll, t],
  );

  const showAgentHistory = useCallback((a: AgentName) => {
    setAgent(a);
    setStatus("all");
    // Opens the "Suggestions" tab (PageTabs follows the hash), then moves focus there.
    window.location.hash = "suggestions";
    requestAnimationFrame(() => {
      historyRef.current?.scrollIntoView({ block: "start" });
      historyRef.current?.focus({ preventScroll: true });
    });
  }, []);

  return (
    <>
      <PageHeader
        title={t("agents.title")}
        subtitle={t("agents.subtitle")}
        action={
          <Button size="lg" className="px-4" onClick={run} disabled={running || busy.size > 0 || (!history.data && !history.error)}>
            {running ? t("agents.running") : t("agents.run")}
          </Button>
        }
      />

      <div aria-live="polite" className="empty:hidden -mt-4 mb-6 space-y-2">
        {notice && <p className="rounded-md bg-accent px-3 py-2 text-sm text-ink">{notice}</p>}
        {actionError && (
          <p role="alert" className="rounded-md border border-shortfall/30 bg-shortfall-soft px-3 py-2 text-sm text-ink">
            {actionError}
          </p>
        )}
      </div>

      <PageTabs
        label={t("agents.tabs")}
        tabs={[
          {
            id: "helpers",
            label: t("agents.tab.helpers"),
            content: (
              <div className="space-y-8">
                <TeamStats summary={summary.data} />
                <TeamGrid summary={summary.data} onShowHistory={showAgentHistory} />
              </div>
            ),
          },
          {
            id: "suggestions",
            label: t("agents.tab.suggestions"),
            count: summary.data?.totals.proposed || undefined,
            content: (
              <div ref={historyRef} className="scroll-mt-6 outline-none" tabIndex={-1}>
                <History
                  proposals={history.data}
                  error={history.error}
                  onRetry={history.refresh}
                  status={status}
                  agent={agent}
                  onStatus={setStatus}
                  onAgent={setAgent}
                  busy={busy}
                  onApprove={(id) => void decide(id, "approve")}
                  onReject={(id) => void decide(id, "reject")}
                />
              </div>
            ),
          },
          {
            id: "reminders",
            label: t("agents.tab.reminders"),
            content: (
              <Messages
                messages={messages.data}
                error={messages.error}
                onRetry={messages.refresh}
                busy={busy}
                onApprove={(id) => void decide(id, "approve")}
                onReject={(id) => void decide(id, "reject")}
              />
            ),
          },
        ]}
      />
    </>
  );
}
