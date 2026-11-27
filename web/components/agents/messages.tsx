"use client";

import { useState } from "react";

import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { StatusBadge, TextButton } from "@/components/agents/shared";
import { ConfirmDialog, decisionBtn } from "@/components/ui/decision";
import type { AgentMessage } from "@/lib/agents-api";
import { formatDateTime, formatMoney } from "@/lib/format";
import { ShareBar } from "@/components/share/share-bar";
import { useI18n } from "@/lib/i18n";
import { ShowMore } from "@/components/ui/show-more";

type Props = {
  messages: AgentMessage[] | undefined;
  error: Error | undefined;
  onRetry: () => void;
  busy: Set<number>;
  onApprove: (id: number) => void;
  onReject: (id: number) => void;
};

export function Messages({ messages, error, onRetry, busy, onApprove, onReject }: Props) {
  const { t } = useI18n();
  return (
    <Section title={t("agents.messages.title")} subtitle={t("agents.messages.subtitle")}>
      {error && <LoadError error={error} onRetry={onRetry} />}
      {!messages && !error && <Skeleton className="h-56" />}
      {messages && messages.length === 0 && (
        <p className="rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground">{t("agents.messages.empty")}</p>
      )}
      {messages && messages.length > 0 && (
        <>
          <ShowMore
            items={messages}
            pageSize={2}
            getKey={(m) => m.proposal_id}
            className="grid gap-4 lg:grid-cols-2"
            render={(m) => (
              <MessageCard
                m={m}
                busy={busy.has(m.proposal_id)}
                onApprove={() => onApprove(m.proposal_id)}
                onReject={() => onReject(m.proposal_id)}
              />
            )}
          />
          <p className="mt-3 max-w-prose text-sm text-muted-foreground">{t("agents.messages.outboxNote")}</p>
        </>
      )}
    </Section>
  );
}

function MessageCard({ m, busy, onApprove, onReject }: { m: AgentMessage; busy: boolean; onApprove: () => void; onReject: () => void }) {
  const { t, locale } = useI18n();
  const [open, setOpen] = useState(false);
  const [asking, setAsking] = useState(false);
  const bodyId = `message-body-${m.proposal_id}`;
  const status = m.delivery === "outbox" ? "executed" : m.delivery === "draft" ? "proposed" : "rejected";
  const msgLang = m.language === "el" ? "el" : "en";

  return (
    <li
      id={`message-${m.proposal_id}`}
      aria-label={t("agents.messages.label", { customer: m.customer })}
      className="flex min-w-0 scroll-mt-6 flex-col overflow-hidden rounded-lg border border-border bg-card"
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 border-b border-border px-4 py-3 text-sm">
        <StatusBadge status={status} label={t(`agents.messages.delivery.${m.delivery}`)} />
        <span className="text-muted-foreground">{t(`agents.messages.lang.${msgLang}`)}</span>
      </div>

      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1 border-b border-border px-4 py-3 text-sm">
        <dt className="text-muted-foreground">{t("agents.messages.to")}</dt>
        <dd className="min-w-0 text-ink [overflow-wrap:anywhere]">
          <span className="font-medium">{m.customer}</span>
          {m.to && <span className="text-muted-foreground"> &lt;{m.to}&gt;</span>}
        </dd>
        <dt className="text-muted-foreground">{t("agents.messages.subject")}</dt>
        <dd lang={msgLang} className="min-w-0 font-medium break-words text-ink">
          {m.subject}
        </dd>
      </dl>

      <div className="flex flex-1 flex-col px-4 py-3">
        <p className="text-sm text-muted-foreground">
          {t("agents.messages.meta", {
            number: m.invoice_number,
            amount: formatMoney(m.amount_cents, locale),
            days: m.days_overdue,
          })}
        </p>
        <p
          id={bodyId}
          lang={msgLang}
          className={
            "mt-2 text-sm leading-relaxed whitespace-pre-line text-ink [overflow-wrap:anywhere]" + (open ? "" : " line-clamp-3")
          }
        >
          {m.body}
        </p>
        <TextButton aria-expanded={open} aria-controls={bodyId} onClick={() => setOpen((v) => !v)} className="mt-1 self-start">
          {open ? t("agents.messages.less") : t("agents.messages.more")}
        </TextButton>
        {m.delivery === "outbox" && <ShareBar className="mt-2" subject={m.subject} text={m.body} />}
        {m.pay_link.includes("/pay/") && (
          <a
            href={m.pay_link}
            target="_blank"
            rel="noopener"
            data-testid="pay-link"
            className="mt-2 inline-flex min-h-11 items-center self-start text-base font-semibold text-verdigris-deep underline-offset-4 hover:underline"
          >
            {t("pay.openReminderLink")}
          </a>
        )}

        <div className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-2">
          <p className="text-sm text-muted-foreground">
            {m.sent_at
              ? t("agents.messages.queued", { time: formatDateTime(m.sent_at, locale) })
              : t("agents.messages.drafted", { time: formatDateTime(m.created_at, locale) })}
          </p>
          {m.delivery === "draft" && m.status === "proposed" && (
            <div className="flex flex-wrap gap-3">
              <button type="button" className={decisionBtn.primary} onClick={() => setAsking(true)} disabled={busy}>
                {busy ? t("ui.working") : t("agents.messages.send")}
              </button>
              <button type="button" className={decisionBtn.secondary} onClick={onReject} disabled={busy}>
                {t("ui.notNow")}
              </button>
            </div>
          )}
        </div>
        {asking && (
          <ConfirmDialog
            body={t("agents.messages.confirm", { customer: m.customer })}
            confirmLabel={t("agents.messages.send")}
            busy={busy}
            onConfirm={() => {
              setAsking(false);
              onApprove();
            }}
            onCancel={() => setAsking(false)}
          />
        )}
      </div>
    </li>
  );
}
