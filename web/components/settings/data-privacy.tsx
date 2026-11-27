"use client";

import Link from "next/link";
import { useState } from "react";

import { Section } from "@/components/section";
import { CheckIcon, CrossIcon, Panel, linkButton } from "@/components/settings/parts";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { downloadMyData } from "@/lib/settings-api";
import { cn } from "@/lib/utils";

const KEEPS: (keyof Messages)[] = ["prefs.privacy.keeps1", "prefs.privacy.keeps2", "prefs.privacy.keeps3", "prefs.privacy.keeps4"];
const NEVER: (keyof Messages)[] = ["prefs.privacy.never1", "prefs.privacy.never2", "prefs.privacy.never3"];

export function DataPrivacy() {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  async function download() {
    setBusy(true);
    setError(undefined);
    try {
      await downloadMyData();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section title={t("prefs.privacy.title")} subtitle={t("prefs.privacy.subtitle")}>
      <Panel className="p-0 sm:p-0">
        <div className="grid gap-6 p-4 sm:p-6 md:grid-cols-2">
          <div className="min-w-0">
            <h3 className="text-sm font-semibold text-ink">{t("prefs.privacy.keeps")}</h3>
            <ul className="mt-3 space-y-2.5 text-sm text-ink">
              {KEEPS.map((k) => (
                <li key={k} className="flex gap-2.5">
                  <CheckIcon className="mt-0.5 text-verdigris" />
                  <span>{t(k)}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="min-w-0">
            <h3 className="text-sm font-semibold text-ink">{t("prefs.privacy.never")}</h3>
            <ul className="mt-3 space-y-2.5 text-sm text-ink">
              {NEVER.map((k) => (
                <li key={k} className="flex gap-2.5">
                  <CrossIcon className="mt-0.5 text-muted-foreground" />
                  <span>{t(k)}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border p-4 sm:px-6">
          <p className="min-w-0 max-w-md text-sm text-muted-foreground">{t("prefs.privacy.downloadHint")}</p>
          <div className="flex flex-wrap gap-2">
            <Link href="/cashflow#activity" className={cn(linkButton, "text-verdigris-deep underline-offset-2 hover:underline")}>
              {t("prefs.privacy.activity")}
            </Link>
            <button
              type="button"
              onClick={download}
              disabled={busy}
              className={cn(linkButton, "border border-border bg-card text-ink hover:bg-muted")}
            >
              {busy ? t("prefs.privacy.downloading") : t("prefs.privacy.download")}
            </button>
          </div>
          {error && (
            <p role="alert" className="w-full text-sm text-ink">
              {t("prefs.privacy.downloadFailed", { reason: error })}
            </p>
          )}
        </div>
      </Panel>
    </Section>
  );
}
