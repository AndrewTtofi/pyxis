"use client";

import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { ShowMore } from "@/components/ui/show-more";
import type { AuditEntry } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

const AGENTS = new Set(["collections", "payments", "compliance", "financing", "procurement", "funding"]);

/** Styled as a till receipt: the trust layer made visible. */
export function AuditPanel({ refreshKey = 0 }: { refreshKey?: number }) {
  const { t, lang, locale } = useI18n();
  const { data, error, loading, refresh } = useApi<AuditEntry[]>(`/audit?limit=30&k=${refreshKey}`);

  // Every actor the API writes (user, system, agent:<name>, assistant, partner:boc|jinius, customer, staff:<id>,
  // the personal agents); anything unknown reads as Pyxis rather than a raw message key.
  const actorLabel = (actor: string) => {
    if (actor === "user") return t("audit.actor.user");
    if (actor === "assistant") return t("audit.actor.assistant");
    if (actor === "partner:boc") return t("audit.actor.bank");
    if (actor === "partner:jinius") return "Jinius";
    if (actor === "customer") return t("audit.actor.customer");
    if (actor.startsWith("staff:")) return t("audit.actor.staff");
    const agent = actor.startsWith("agent:") ? actor.slice("agent:".length) : "";
    if (AGENTS.has(agent)) return t(`plan.agent.${agent}` as "plan.agent.collections");
    return t("audit.actor.system");
  };
  // The assistant's entries carry its intent ("afford"); show the question that was asked instead.
  const summary = (e: AuditEntry) => {
    if (e.action === "assistant.answer" && typeof e.details?.question === "string") return `“${e.details.question}”`;
    return lang === "el" && typeof e.details?.summary_el === "string" ? e.details.summary_el : e.summary;
  };

  return (
    <Section title={t("audit.title")} subtitle={t("audit.subtitle")}>
      {error && <LoadError error={error} onRetry={refresh} />}
      {loading && !data && <Skeleton className="h-40" />}
      {data && data.length === 0 && <p className="text-sm text-muted-foreground">{t("audit.empty")}</p>}
      {data && data.length > 0 && (
        <ShowMore
          as="ol"
          items={data}
          pageSize={3}
          getKey={(e) => e.id}
          label={t("audit.title")}
          className="receipt rounded-sm bg-card px-4 py-3 text-sm shadow-[0_1px_0_var(--border)]"
          render={(e) => (
            <li className="flex gap-3 border-b border-dashed border-border py-2 last:border-b-0">
              <span className="w-24 shrink-0 text-xs text-muted-foreground">{formatDateTime(e.created_at, locale)}</span>
              <span className="min-w-0 flex-1 text-ink">
                <span className="block text-xs font-medium text-muted-foreground">{actorLabel(e.actor)}</span>
                <span className="break-words">
                  {summary(e)}
                </span>
              </span>
            </li>
          )}
        />
      )}
    </Section>
  );
}
