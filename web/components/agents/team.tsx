"use client";

import { Section, Skeleton } from "@/components/section";
import { TextButton } from "@/components/agents/shared";
import { MobileDisclosure } from "@/components/ui/mobile-disclosure";
import type { AgentName, AgentSummary, AgentsSummary, ProposalStatus } from "@/lib/agents-api";
import { formatDateTime, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** Three headline numbers: what the agents achieved, what waits for the owner, when they last acted. */
export function TeamStats({ summary }: { summary: AgentsSummary | undefined }) {
  const { t, locale } = useI18n();
  if (!summary) {
    return (
      <div className="grid gap-3 sm:grid-cols-3">
        <Skeleton className="h-28" />
        <Skeleton className="h-28" />
        <Skeleton className="h-28" />
      </div>
    );
  }
  const done = summary.totals.executed;
  const waiting = summary.totals.proposed;
  return (
    <dl className="grid gap-3 sm:grid-cols-3">
      <Stat
        label={t("agents.stat.added")}
        value={done > 0 ? formatMoney(summary.added_cents, locale, { sign: true }) : formatMoney(0, locale)}
        valueClass={done > 0 ? "text-verdigris-deep" : "text-ink"}
        hint={
          done === 0
            ? t("agents.stat.addedHint.none")
            : done === 1
              ? t("agents.stat.addedHint.one")
              : t("agents.stat.addedHint.many", { count: done })
        }
      />
      <Stat
        label={t("agents.stat.waiting")}
        value={
          waiting === 0
            ? t("agents.stat.waitingNone")
            : waiting === 1
              ? t("agents.stat.waitingValue.one")
              : t("agents.stat.waitingValue.many", { count: waiting })
        }
        valueClass="text-ink"
        hint={
          waiting === 0
            ? t("agents.stat.waitingNoneHint")
            : summary.waiting_cents > 0
              ? t("agents.stat.waitingHint", { amount: formatMoney(summary.waiting_cents, locale) })
              : undefined
        }
        accent={waiting > 0}
      />
      <Stat
        label={t("agents.stat.last")}
        value={summary.last_activity_at ? formatDateTime(summary.last_activity_at, locale) : t("agents.stat.never")}
        valueClass="text-ink"
        hint={t("agents.stat.lastHint")}
      />
    </dl>
  );
}

function Stat({
  label,
  value,
  valueClass,
  hint,
  accent,
}: {
  label: string;
  value: string;
  valueClass: string;
  hint?: string;
  accent?: boolean;
}) {
  return (
    <div className={cn("min-w-0 rounded-lg border bg-card p-4 sm:p-5", accent ? "border-carob/60" : "border-border")}>
      <dt className="text-sm font-medium text-muted-foreground">{label}</dt>
      <dd className={cn("mt-1 text-2xl font-semibold tracking-tight break-words", valueClass)}>{value}</dd>
      {hint && <dd className="mt-1 text-sm text-muted-foreground">{hint}</dd>}
    </div>
  );
}

const COUNT_ORDER: ProposalStatus[] = ["proposed", "approved", "executed", "rejected", "failed"];

export function TeamGrid({
  summary,
  onShowHistory,
}: {
  summary: AgentsSummary | undefined;
  onShowHistory: (agent: AgentName) => void;
}) {
  const { t } = useI18n();
  return (
    <Section title={t("agents.team.title")} subtitle={t("agents.team.subtitle")}>
      {!summary ? (
        <div className="grid gap-4 md:grid-cols-2">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-64" />
          ))}
        </div>
      ) : (
        <ul className="grid gap-4 md:grid-cols-2">
          {summary.agents.map((a) => (
            <AgentCard key={a.agent} a={a} onShowHistory={() => onShowHistory(a.agent)} />
          ))}
        </ul>
      )}
    </Section>
  );
}

function Scope({ agent }: { agent: AgentName }) {
  const { t } = useI18n();
  return (
    <ul className="mt-2 space-y-2 text-sm leading-relaxed text-ink sm:mt-4">
      <li>
        <span className="font-semibold">{t("agents.watchesLabel")}</span> {t(`agents.watches.${agent}`)}
      </li>
      <li>
        <span className="font-semibold">{t("agents.canLabel")}</span> {t(`agents.can.${agent}`)}
      </li>
      <li className="rounded-md bg-background px-3 py-2">
        <span className="font-semibold">{t("agents.neverLabel")}</span> {t(`agents.never.${agent}`)}
      </li>
    </ul>
  );
}

function AgentCard({ a, onShowHistory }: { a: AgentSummary; onShowHistory: () => void }) {
  const { t, locale } = useI18n();
  const name = t(`plan.agent.${a.agent}`);
  const total = COUNT_ORDER.reduce((n, s) => n + a.counts[s], 0);
  const counts = COUNT_ORDER.filter((s) => a.counts[s] > 0 || s === "executed" || s === "proposed");
  const headingId = `agent-${a.agent}`;

  return (
    <li className="flex min-w-0 flex-col rounded-lg border border-border bg-card p-4 sm:p-5">
      <div className="flex items-start gap-3">
        <span
          aria-hidden
          className="flex size-10 shrink-0 items-center justify-center rounded-full bg-accent text-base font-semibold text-verdigris-deep"
        >
          {name.charAt(0)}
        </span>
        <div className="min-w-0">
          <h3 id={headingId} className="text-lg leading-snug font-semibold text-ink">
            {name}
          </h3>
          <p className="text-sm text-muted-foreground">{t(`agents.role.${a.agent}`)}</p>
        </div>
      </div>

      {/* Phones: what the agent watches and may do sits behind a disclosure; wider screens: always shown */}
      <MobileDisclosure summary={t("agents.card.scope")} className="mt-3 sm:mt-0">
        <Scope agent={a.agent} />
      </MobileDisclosure>

      <div className="mt-auto pt-4">
        <dl className="flex flex-wrap gap-x-5 gap-y-2 border-t border-border pt-4">
          {counts.map((s) => (
            <div key={s} className="min-w-0">
              <dt className="text-xs text-muted-foreground">{t(`agents.count.${s}`)}</dt>
              <dd className="text-lg font-semibold text-ink">{a.counts[s]}</dd>
            </div>
          ))}
        </dl>
        <p className={cn("mt-3 text-sm font-medium", a.added_cents > 0 ? "text-verdigris-deep" : "text-muted-foreground")}>
          {a.added_cents > 0
            ? t("agents.card.added", { amount: formatMoney(a.added_cents, locale) })
            : t("agents.card.addedNone")}
        </p>
        <p className="mt-0.5 text-sm text-muted-foreground">
          {a.last_activity_at
            ? t("agents.card.last", { time: formatDateTime(a.last_activity_at, locale) })
            : t("agents.card.idle")}
        </p>
        {total > 0 && (
          <TextButton className="mt-1" onClick={onShowHistory}>
            {t("agents.card.history")}
          </TextButton>
        )}
      </div>
    </li>
  );
}
