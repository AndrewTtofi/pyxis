"use client";

import { useState } from "react";

import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { Button } from "@/components/ui/button";
import { ShowMore } from "@/components/ui/show-more";
import { decisionBtn, MoreDetails } from "@/components/ui/decision";
import type { Proposal } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useMediaQuery, SM_UP } from "@/lib/use-media-query";
import { cn } from "@/lib/utils";

type Props = {
  proposals: Proposal[] | undefined;
  error: Error | undefined;
  busy: Set<number>;
  /** The proposal executing right now (approvals run one after another). */
  current?: number;
  onApprove: (ids: number[]) => void;
  onReject: (id: number) => void;
  onRetry: () => void;
};

export function PlanPanel({ proposals, error, busy, current, onApprove, onReject, onRetry }: Props) {
  const { t } = useI18n();
  const [showHistory, setShowHistory] = useState(false);
  // One proposal at a time on a phone, three on wider screens ("Approve all" still approves every one).
  const pageSize = useMediaQuery(SM_UP) ? 3 : 1;
  const actions = (proposals ?? []).filter((p) => p.agent !== "financing");
  const pending = actions.filter((p) => p.status === "proposed");
  const done = actions.filter((p) => p.status !== "proposed");
  // A live B2B batch takes a few seconds (sign + POST /v1/massPayments + status), so say what's happening.
  const running = actions.find((p) => p.id === current);
  const busyIds = [...busy];
  const workingLabel =
    running?.kind === "payments.batch"
      ? t("plan.sendingBatch")
      : busyIds.length > 1 && current !== undefined
        ? t("plan.workingStep", { n: String(busyIds.indexOf(current) + 1), total: String(busyIds.length) })
        : t("plan.working");

  return (
    <Section
      title={t("plan.title")}
      subtitle={t("plan.subtitle")}
      action={
        pending.length > 1 ? (
          <Button onClick={() => onApprove(pending.map((p) => p.id))} disabled={busy.size > 0} aria-live="polite">
            {busy.size > 0 ? workingLabel : t("plan.approveAll", { count: pending.length })}
          </Button>
        ) : undefined
      }
    >
      {error && <LoadError error={error} onRetry={onRetry} />}
      {!proposals && !error && (
        <div className="space-y-3" aria-live="polite">
          <p className="text-sm text-muted-foreground">{t("plan.thinking")}</p>
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
        </div>
      )}
      {proposals && pending.length === 0 && done.length === 0 && (
        <p className="rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground">{t("plan.empty")}</p>
      )}
      {pending.length > 0 && (
        <ShowMore
          as="ol"
          items={pending}
          pageSize={pageSize}
          getKey={(p) => p.id}
          className="space-y-3"
          render={(p) => <ProposalCard p={p} busy={busy.has(p.id)} working={p.id === current ? workingLabel : undefined} onApprove={() => onApprove([p.id])} onReject={() => onReject(p.id)} />}
        />
      )}
      {done.length > 0 && (
        <div className="mt-4">
          {/* Approved moves stay one tap away, so the page stays short once everything is done. */}
          <button
            type="button"
            className="inline-flex min-h-11 items-center text-sm font-medium text-verdigris-deep underline-offset-2 hover:underline"
            onClick={() => setShowHistory((v) => !v)}
            aria-expanded={showHistory}
          >
            {t("plan.history", { count: done.length })}
          </button>
          {showHistory && (
            <ol className="mt-3 space-y-2">
              {done.map((p) => (
                <DoneRow key={p.id} p={p} />
              ))}
            </ol>
          )}
        </div>
      )}
    </Section>
  );
}

function ProposalCard({ p, busy, working, onApprove, onReject }: { p: Proposal; busy: boolean; working?: string; onApprove: () => void; onReject: () => void }) {
  const { t, lang, locale } = useI18n();
  const [preview, setPreview] = useState(false);
  const [payments, setPayments] = useState(false);
  const email = p.payload?.email as { subject: string; body: string } | undefined;

  return (
    <li className="rounded-2xl border border-border bg-card p-5">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
        <span className="font-medium text-muted-foreground">{t(`plan.agent.${p.agent}` as "plan.agent.collections")}</span>
        <span
          className={cn(
            "rounded-full px-2 py-0.5 text-sm font-semibold",
            p.impact_cents > 0 ? "bg-accent text-verdigris-deep" : "bg-secondary text-muted-foreground",
          )}
        >
          {p.impact_cents > 0 ? t("plan.impact", { amount: formatMoney(p.impact_cents, locale) }) : t("plan.noImpact")}
        </span>
      </div>
      <h3 className="mt-2 text-lg leading-snug font-semibold text-ink">{lang === "el" ? p.title_el : p.title}</h3>

      <div className="mt-3 flex flex-wrap gap-3">
        <button type="button" className={decisionBtn.primary} onClick={onApprove} disabled={busy}>
          {busy ? (working ?? t("plan.working")) : t("plan.approve")}
        </button>
        <button type="button" className={decisionBtn.secondary} onClick={onReject} disabled={busy}>
          {t("plan.dismiss")}
        </button>
      </div>

      <MoreDetails className="mt-2">
      <p className="max-w-prose text-base leading-relaxed text-ink/85">
        {lang === "el" ? p.rationale_el : p.rationale}
      </p>

      {p.kind === "payments.batch" && Array.isArray(p.payload.payments) && (
        <button
          type="button"
          className="mt-2 inline-flex min-h-11 items-center text-sm font-medium text-verdigris-deep underline-offset-2 hover:underline"
          onClick={() => setPayments((v) => !v)}
          aria-expanded={payments}
        >
          {payments ? t("cashflow.planCard.hidePayments") : t("cashflow.planCard.showPayments", { count: p.payload.payments.length })}
        </button>
      )}
      {payments && p.kind === "payments.batch" && Array.isArray(p.payload.payments) && (
        <ul className="mt-2 divide-y divide-border rounded-md border border-border text-sm">
          {p.payload.payments.map((x: { bill_id: string; supplier: string; amount_cents: number; execution_date: string }) => (
            <li key={x.bill_id} className="flex items-center gap-3 px-3 py-2">
              <span className="w-14 shrink-0 text-xs text-muted-foreground">{formatDate(x.execution_date, locale)}</span>
              <span className="min-w-0 flex-1 truncate text-ink">{x.supplier}</span>
              <span className="shrink-0 font-medium text-ink">{formatMoney(x.amount_cents, locale, { precise: true })}</span>
            </li>
          ))}
        </ul>
      )}

      {email && (
        <div className="mt-2">
          <button
            type="button"
            className="inline-flex min-h-11 items-center text-sm font-medium text-verdigris-deep underline-offset-2 hover:underline"
            onClick={() => setPreview((v) => !v)}
            aria-expanded={preview}
          >
            {preview ? t("plan.hidePreview") : t("plan.preview")}
          </button>
          {preview && (
            <div className="mt-2 rounded-md border border-border bg-background p-3 text-sm">
              <p className="font-medium text-ink">{email.subject}</p>
              <p className="mt-2 break-words whitespace-pre-line text-ink">{email.body}</p>
            </div>
          )}
        </div>
      )}
      </MoreDetails>
    </li>
  );
}

function DoneRow({ p }: { p: Proposal }) {
  const { t, lang, locale } = useI18n();
  const r = p.result ?? {};
  let detail = "";
  if (p.status === "failed") detail = t("plan.result.failed", { reason: String(r.error ?? "") });
  else if (p.status === "executed") {
    if (p.kind === "collections.reminder") detail = t("plan.result.outbox", { to: String(r.to ?? "") });
    else if (p.kind === "payments.batch")
      detail = t("plan.result.batch", {
        batch: String(r.batch_id ?? ""),
        count: String(r.payment_count ?? ""),
        amount: formatMoney(Number(r.total_cents ?? 0), locale, { precise: true }),
        status: String(r.raw_status ?? r.bank_status ?? ""),
      });
    else if (p.kind === "payments.reschedule") detail = t("plan.result.reschedule", { date: formatDate(String(r.scheduled_for), locale) });
    else if (p.kind === "compliance.vat_reserve")
      detail = t("plan.result.vat", { amount: formatMoney(Number(r.reserved_cents ?? 0), locale), date: formatDate(String(r.reminder_on), locale) });
  }
  const tone = p.status === "executed" ? "text-verdigris-deep" : p.status === "failed" ? "text-shortfall" : "text-muted-foreground";
  return (
    <li className="flex gap-3 rounded-md bg-card px-4 py-3 text-sm">
      <span aria-hidden className={cn("mt-0.5 font-bold", tone)}>
        {p.status === "executed" ? "✓" : p.status === "failed" ? "!" : "–"}
      </span>
      <div className="min-w-0">
        <p className="font-medium text-ink">
          {lang === "el" ? p.title_el : p.title}{" "}
          <span className={cn("font-normal", tone)}>({t(`plan.status.${p.status}` as "plan.status.executed")})</span>
        </p>
        {detail && <p className="mt-0.5 break-words text-muted-foreground">{detail}</p>}
      </div>
    </li>
  );
}
