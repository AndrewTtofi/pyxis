"use client";

import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import type { AuditEntry } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

/** Styled as a till receipt: the trust layer made visible. */
export function AuditPanel({ refreshKey = 0 }: { refreshKey?: number }) {
  const { t, lang, locale } = useI18n();
  const { data, error, loading, refresh } = useApi<AuditEntry[]>(`/audit?limit=30&k=${refreshKey}`);

  const actorLabel = (actor: string) =>
    actor === "user" ? t("audit.actor.user") : actor === "system" ? t("audit.actor.system") : t(`plan.agent.${actor.replace("agent:", "")}` as "plan.agent.collections");

  return (
    <Section title={t("audit.title")} subtitle={t("audit.subtitle")}>
      {error && <LoadError error={error} onRetry={refresh} />}
      {loading && !data && <Skeleton className="h-40" />}
      {data && data.length === 0 && <p className="text-sm text-muted-foreground">{t("audit.empty")}</p>}
      {data && data.length > 0 && (
        <ol tabIndex={0} aria-label={t("audit.title")} className="receipt max-h-96 overflow-y-auto rounded-sm bg-card px-4 py-3 text-sm shadow-[0_1px_0_var(--border)] focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none">
          {data.map((e) => (
            <li key={e.id} className="flex gap-3 border-b border-dashed border-border py-2 last:border-b-0">
              <span className="w-24 shrink-0 text-xs text-muted-foreground">{formatDateTime(e.created_at, locale)}</span>
              <span className="min-w-0 flex-1 text-ink">
                <span className="block text-xs font-medium text-muted-foreground">{actorLabel(e.actor)}</span>
                <span className="break-words">
                  {lang === "el" && typeof e.details?.summary_el === "string" ? e.details.summary_el : e.summary}
                </span>
              </span>
            </li>
          ))}
        </ol>
      )}
    </Section>
  );
}
