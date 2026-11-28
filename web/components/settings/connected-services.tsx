"use client";

import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { Panel, StatusPill, type Tone } from "@/components/settings/parts";
import type { Integrations } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { useApi } from "@/lib/use-api";

type Row = { name: keyof Messages; note: keyof Messages; status: keyof Messages; tone: Tone };

function rows(i: Integrations): Row[] {
  return [
    {
      name: "prefs.services.boc",
      note: "prefs.services.bocNote",
      status: i.bank === "demo" ? "prefs.services.demo" : i.story === "overlay" ? "prefs.services.overlay" : "prefs.services.live",
      tone: i.bank === "demo" ? "neutral" : "positive",
    },
    {
      name: "prefs.services.jinius",
      note: "prefs.services.jiniusNote",
      // /integrations: demo | overlay (live calls, demo story on top) | live | missing.
      status:
        i.jinius === "live"
          ? "prefs.services.live"
          : i.jinius === "overlay"
            ? "prefs.services.overlay"
            : i.jinius === "demo"
              ? "prefs.services.demo"
              : "prefs.services.missing",
      tone: i.jinius === "live" || i.jinius === "overlay" ? "positive" : i.jinius === "demo" ? "neutral" : "warning",
    },
    { name: "prefs.services.jcc", note: "prefs.services.jccNote", status: "prefs.services.test", tone: "neutral" },
    {
      name: "prefs.services.nicosia",
      note: "prefs.services.nicosiaNote",
      status: i.smart_city_signal ? "prefs.services.sample" : "prefs.services.off",
      tone: "neutral",
    },
  ];
}

export function ConnectedServices() {
  const { t } = useI18n();
  const { data, error, refresh } = useApi<Integrations>("/integrations");
  return (
    <Section title={t("prefs.services.title")} subtitle={t("prefs.services.subtitle")}>
      {error && !data && <LoadError error={error} onRetry={refresh} />}
      {!data && !error && <Skeleton className="h-56" />}
      {data && (
        <Panel className="p-0 sm:p-0">
          <ul className="divide-y divide-border">
            {rows(data).map((r) => (
              <li key={r.name} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3.5 sm:px-6">
                <div className="min-w-0">
                  <p className="font-medium text-ink">{t(r.name)}</p>
                  <p className="text-sm text-muted-foreground">{t(r.note)}</p>
                </div>
                <StatusPill tone={r.tone}>{t(r.status)}</StatusPill>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </Section>
  );
}
