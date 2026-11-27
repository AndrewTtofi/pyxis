"use client";

import { useState } from "react";

import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { StatusBadge, TextButton } from "@/components/agents/shared";
import { ConfirmDialog, decisionBtn, MoreDetails } from "@/components/ui/decision";
import { AGENT_NAMES, type AgentName, type ProposalStatus } from "@/lib/agents-api";
import type { Proposal } from "@/lib/api";
import { formatDate, formatDateTime, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { ShowMore } from "@/components/ui/show-more";

export type StatusFilter = "all" | ProposalStatus;
export type AgentFilter = "all" | AgentName;

const STATUS_OPTIONS: ProposalStatus[] = ["proposed", "approved", "executed", "rejected", "failed"];

type Props = {
  proposals: Proposal[] | undefined;
  error: Error | undefined;
  onRetry: () => void;
  status: StatusFilter;
  agent: AgentFilter;
  onStatus: (s: StatusFilter) => void;
  onAgent: (a: AgentFilter) => void;
  busy: Set<number>;
  onApprove: (id: number) => void;
  onReject: (id: number) => void;
};

export function History({ proposals, error, onRetry, status, agent, onStatus, onAgent, busy, onApprove, onReject }: Props) {
  const { t } = useI18n();
  const all = proposals ?? [];
  const byAgent = all.filter((p) => agent === "all" || p.agent === agent);
  const filtered = byAgent.filter((p) => status === "all" || p.status === status);
  // Suggestions that still wait for a decision come first, so "Show more" never hides one.
  const shown = [...filtered.filter((p) => p.status === "proposed"), ...filtered.filter((p) => p.status !== "proposed")];
  // Only offer statuses that exist (plus the common ones), so the filter row stays short.
  const statuses = STATUS_OPTIONS.filter((s) => s === "proposed" || s === "executed" || s === "rejected" || all.some((p) => p.status === s));

  return (
    <Section title={t("agents.history.title")} subtitle={t("agents.history.subtitle")}>
      <div className="space-y-3">
        <FilterGroup label={t("agents.filter.status")}>
          <Chip pressed={status === "all"} onClick={() => onStatus("all")}>
            {t("agents.filter.all")} <Count n={byAgent.length} />
          </Chip>
          {statuses.map((s) => (
            <Chip key={s} pressed={status === s} onClick={() => onStatus(s)}>
              {t(`agents.status.${s}`)} <Count n={byAgent.filter((p) => p.status === s).length} />
            </Chip>
          ))}
        </FilterGroup>
        <label className="flex flex-wrap items-center gap-2 text-base font-medium text-ink">
          {t("agents.filter.agent")}
          <select
            value={agent}
            onChange={(e) => onAgent(e.target.value as AgentFilter)}
            className="min-h-11 rounded-xl border border-input bg-card px-3 text-base text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris"
          >
            <option value="all">{t("agents.filter.allAgents")}</option>
            {AGENT_NAMES.map((a) => (
              <option key={a} value={a}>
                {t(`plan.agent.${a}`)}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="mt-4" aria-live="polite">
        {error && <LoadError error={error} onRetry={onRetry} />}
        {!proposals && !error && (
          <div className="space-y-3">
            <Skeleton className="h-36" />
            <Skeleton className="h-36" />
          </div>
        )}
        {proposals && all.length === 0 && (
          <p className="rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground">{t("agents.history.empty")}</p>
        )}
        {proposals && all.length > 0 && shown.length === 0 && (
          <div className="rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground">
            <p>{t("agents.history.emptyFiltered")}</p>
            <TextButton
              onClick={() => {
                onStatus("all");
                onAgent("all");
              }}
            >
              {t("agents.filter.clear")}
            </TextButton>
          </div>
        )}
        {shown.length > 0 && (
          <ShowMore
            key={`${status}-${agent}`}
            as="ol"
            items={shown}
            pageSize={3}
            getKey={(p) => p.id}
            className="space-y-3"
            render={(p) => <HistoryItem p={p} busy={busy.has(p.id)} onApprove={() => onApprove(p.id)} onReject={() => onReject(p.id)} />}
          />
        )}
      </div>
    </Section>
  );
}

function FilterGroup({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-1.5">
      {children}
    </div>
  );
}

function Chip({ pressed, onClick, children }: { pressed: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={onClick}
      className={cn(
        "inline-flex min-h-11 items-center gap-1 rounded-xl border px-3 text-base font-medium transition-colors",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris",
        pressed ? "border-ink bg-ink text-white" : "border-border bg-card text-ink hover:bg-muted",
      )}
    >
      {children}
    </button>
  );
}

function Count({ n }: { n: number }) {
  return <span className="tabular-nums opacity-75">({n})</span>;
}

function HistoryItem({ p, busy, onApprove, onReject }: { p: Proposal; busy: boolean; onApprove: () => void; onReject: () => void }) {
  const { t, lang, locale } = useI18n();
  const [asking, setAsking] = useState(false);
  const when = (iso: string | null) => (iso ? formatDateTime(iso, locale) : "");
  const title = lang === "el" ? p.title_el : p.title;

  return (
    <li className={cn("rounded-2xl border bg-card p-4 sm:p-5", p.status === "proposed" ? "border-carob/60" : "border-border")}>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-sm">
        <StatusBadge status={p.status} />
        <span className="font-medium text-muted-foreground">{t(`plan.agent.${p.agent}`)}</span>
      </div>
      <h3 className="mt-2 text-lg leading-snug font-semibold break-words text-ink">{title}</h3>
      <Impact p={p} />

      {p.status === "proposed" && (
        <div className="mt-3 flex flex-wrap gap-3">
          <button type="button" className={decisionBtn.primary} onClick={() => setAsking(true)} disabled={busy}>
            {busy ? t("ui.working") : t("ui.yes")}
          </button>
          <button type="button" className={decisionBtn.secondary} onClick={onReject} disabled={busy}>
            {t("ui.notNow")}
          </button>
        </div>
      )}
      {asking && (
        <ConfirmDialog
          body={title}
          busy={busy}
          onConfirm={() => {
            setAsking(false);
            onApprove();
          }}
          onCancel={() => setAsking(false)}
        />
      )}

      <MoreDetails className="mt-2">
        <p className="max-w-prose text-base leading-relaxed text-ink">{lang === "el" ? p.rationale_el : p.rationale}</p>

        {p.kind === "payments.batch" && Array.isArray(p.payload.payments) && <BatchPayments payments={p.payload.payments} />}

        {(p.status === "executed" || p.status === "failed") && <Result p={p} />}

        <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted-foreground">
          <li>{t("agents.time.created", { time: when(p.created_at) })}</li>
          {p.decided_at && (
            <li>
              {p.status === "rejected"
                ? t("agents.time.rejected", { time: when(p.decided_at) })
                : t("agents.time.approved", { time: when(p.decided_at) })}
            </li>
          )}
          {p.executed_at && <li>{t("agents.time.executed", { time: when(p.executed_at) })}</li>}
        </ul>

        {p.kind === "collections.reminder" && (
          <a
            href="#reminders"
            className="mt-1 inline-flex min-h-11 items-center rounded-sm text-base font-semibold text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
          >
            {t("plan.preview")}
          </a>
        )}
      </MoreDetails>
    </li>
  );
}

function Impact({ p }: { p: Proposal }) {
  const { t, locale } = useI18n();
  if (p.status === "rejected" || p.status === "failed") return null;
  const positive = p.impact_cents > 0;
  return (
    <p className={cn("mt-1 text-base", positive ? "font-semibold text-verdigris-deep tabular-nums" : "text-muted-foreground")}>
      {positive ? t("agents.impact", { amount: formatMoney(p.impact_cents, locale) }) : t("plan.noImpact")}
    </p>
  );
}

type BatchLine = { bill_id: string; supplier: string; amount_cents: number; execution_date: string };

function BatchPayments({ payments }: { payments: BatchLine[] }) {
  const { t, locale } = useI18n();
  return (
    <div className="mt-3">
      <p className="text-sm font-medium text-muted-foreground">{t("agents.payments.title")}</p>
      <ul className="mt-1 divide-y divide-border rounded-md border border-border text-sm">
        {payments.map((x) => (
          <li key={x.bill_id} className="flex items-start gap-3 px-3 py-2">
            <span className="hidden w-14 shrink-0 pt-0.5 text-xs text-muted-foreground sm:block">
              {formatDate(x.execution_date, locale)}
            </span>
            <span className="min-w-0 flex-1 text-ink">
              <span className="block break-words">{x.supplier}</span>
              <span className="block text-xs text-muted-foreground sm:hidden">{formatDate(x.execution_date, locale)}</span>
            </span>
            <span className="shrink-0 font-medium text-ink">{formatMoney(x.amount_cents, locale, { precise: true })}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Result({ p }: { p: Proposal }) {
  const { t, locale } = useI18n();
  const r = p.result ?? {};
  const lines: string[] = [];
  if (p.status === "failed") {
    lines.push(t("plan.result.failed", { reason: String(r.error ?? "") }));
  } else if (p.kind === "collections.reminder") {
    lines.push(t("plan.result.outbox", { to: String(r.to ?? "") }));
  } else if (p.kind === "payments.batch") {
    lines.push(
      t("plan.result.batch", {
        batch: String(r.batch_id ?? ""),
        count: String(r.payment_count ?? ""),
        amount: formatMoney(Number(r.total_cents ?? 0), locale, { precise: true }),
        status: String(r.raw_status ?? r.bank_status ?? ""),
      }),
    );
    if (r.bank_reference) lines.push(t("agents.result.bankRef", { ref: String(r.bank_reference) }));
  } else if (p.kind === "payments.reschedule" && r.scheduled_for) {
    lines.push(t("plan.result.reschedule", { date: formatDate(String(r.scheduled_for), locale) }));
  } else if (p.kind === "compliance.vat_reserve") {
    lines.push(
      t("plan.result.vat", {
        amount: formatMoney(Number(r.reserved_cents ?? 0), locale),
        date: formatDate(String(r.reminder_on), locale),
      }),
    );
  } else if (p.kind === "financing.offer") {
    lines.push(
      t("agents.result.loan", {
        ref: String(r.application_ref ?? ""),
        amount: formatMoney(Number(r.amount_cents ?? 0), locale),
        date: formatDate(String(r.payout_date), locale),
        monthly: formatMoney(Number(r.monthly_cents ?? 0), locale, { precise: true }),
      }),
    );
    lines.push(t("agents.result.mock"));
  }
  if (lines.length === 0) return null;
  return (
    <div className={cn("mt-3 rounded-md px-3 py-2 text-sm", p.status === "failed" ? "bg-shortfall-soft" : "bg-accent/60")}>
      <p className="text-sm font-medium text-muted-foreground">{t("agents.result.title")}</p>
      {lines.map((l) => (
        <p key={l} className="mt-0.5 text-ink [overflow-wrap:anywhere]">
          {l}
        </p>
      ))}
    </div>
  );
}
