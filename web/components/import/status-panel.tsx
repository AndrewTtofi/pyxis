"use client";

import Link from "next/link";
import { useState } from "react";

import { btn, Panel } from "@/components/personal/ui";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { ImportStatus, ImportWorkspace } from "@/lib/import-api";
import { cn } from "@/lib/utils";

const HOME: Record<ImportWorkspace, string> = { business: "/", personal: "/personal" };

/** What each side shows now, and the control to delete an import (back to demo data). */
export function StatusPanel({
  status,
  onDelete,
}: {
  status: ImportStatus;
  onDelete: (workspace: ImportWorkspace) => Promise<void>;
}) {
  const { t, locale } = useI18n();
  const [confirming, setConfirming] = useState<ImportWorkspace | null>(null);
  const [busy, setBusy] = useState<ImportWorkspace | null>(null);
  const [done, setDone] = useState<ImportWorkspace | null>(null);

  const sides: ImportWorkspace[] = ["business", "personal"];
  return (
    <Panel title={t("import.status.title")}>
      <ul className="space-y-4">
        {sides.map((w) => {
          const s = status[w];
          const imported = s.source === "import";
          const sideLabel = t(w === "business" ? "import.side.business" : "import.side.personal");
          return (
            <li key={w} className="min-w-0 border-t border-border pt-4 first:border-t-0 first:pt-0" data-testid={`import-status-${w}`}>
              <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                <p className="font-medium text-ink">{sideLabel}</p>
                <span
                  className={cn(
                    "rounded-full px-2 py-0.5 text-xs font-semibold",
                    imported ? "bg-verdigris/15 text-verdigris-deep" : "bg-muted text-muted-foreground",
                  )}
                >
                  {t(imported ? "import.status.import" : s.source === "boc" ? "import.status.bank" : "import.status.demo")}
                </span>
              </div>
              {imported && s.date_from && s.date_to ? (
                <>
                  <p className="mt-1 text-sm text-muted-foreground">
                    {t("import.status.rows", {
                      rows: s.rows.toLocaleString(locale),
                      from: formatDate(s.date_from, locale),
                      to: formatDate(s.date_to, locale),
                    })}
                  </p>
                  {confirming === w ? (
                    <div className="mt-3 rounded-xl border border-shortfall/30 bg-shortfall-soft p-3">
                      <p className="text-sm text-ink">{t("import.deleteConfirm", { side: sideLabel.toLowerCase() })}</p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        <button
                          type="button"
                          className={cn(btn.primary, "bg-shortfall hover:bg-ink")}
                          disabled={busy === w}
                          onClick={async () => {
                            setBusy(w);
                            try {
                              await onDelete(w);
                              setDone(w);
                              setConfirming(null);
                            } finally {
                              setBusy(null);
                            }
                          }}
                        >
                          {busy === w ? t("import.deleting") : t("import.backToDemo")}
                        </button>
                        <button type="button" className={btn.ghost} onClick={() => setConfirming(null)}>
                          {t("import.cancel")}
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
                      <Link href={HOME[w]} className={btn.link}>
                        {t("import.status.open")}
                      </Link>
                      <button type="button" className={cn(btn.link, "text-shortfall")} onClick={() => setConfirming(w)}>
                        {t("import.delete")}
                      </button>
                    </div>
                  )}
                </>
              ) : (
                <p className="mt-1 text-sm text-muted-foreground" role={done === w ? "status" : undefined}>
                  {done === w ? t("import.deleted") : t("import.status.none")}
                </p>
              )}
            </li>
          );
        })}
      </ul>
    </Panel>
  );
}
