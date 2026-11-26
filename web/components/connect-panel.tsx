"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { api, type Integrations } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

export function ConnectPanel() {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const integrations = useApi<Integrations>("/integrations");
  const jinius = integrations.data?.jinius;

  async function connect() {
    setBusy(true);
    setFailed(false);
    try {
      const { authorize_url } = await api.post<{ authorize_url: string }>("/bank/connect");
      window.location.assign(authorize_url);
    } catch {
      setFailed(true);
      setBusy(false);
    }
  }

  return (
    <section className="mx-auto max-w-2xl py-16 sm:py-24">
      <h1 className="headline-flair text-4xl font-bold text-ink sm:text-5xl">{t("connect.title")}</h1>
      <p className="mt-5 max-w-prose text-lg leading-relaxed text-muted-foreground">{t("connect.body")}</p>
      <ol className="mt-8 divide-y divide-border rounded-lg border border-border bg-card">
        <li className="flex flex-wrap items-center justify-between gap-4 p-4 sm:p-5">
          <div className="min-w-0">
            <p className="font-semibold text-ink">{t("connect.bankRow")}</p>
            <p className="text-sm text-muted-foreground">{t("connect.bankRowBody")}</p>
          </div>
          <Button size="lg" onClick={connect} disabled={busy} className="h-11 px-5 text-base">
            {busy ? t("connect.connecting") : t("connect.bank")}
          </Button>
        </li>
        <li className="flex flex-wrap items-center justify-between gap-4 p-4 sm:p-5">
          <div className="min-w-0">
            <p className="font-semibold text-ink">{t("connect.jinius")}</p>
            <p className="text-sm text-muted-foreground">
              {jinius === "api_key"
                ? t("connect.jiniusKey")
                : jinius === "missing"
                  ? t("connect.jiniusMissing")
                  : t("connect.jiniusDemo")}
            </p>
          </div>
          {jinius && jinius !== "missing" && (
            <span className="text-sm font-medium text-verdigris-deep">✓</span>
          )}
        </li>
      </ol>
      <p className="mt-3 text-sm text-muted-foreground">{t("connect.consentNote")}</p>
      {failed && (
        <p role="alert" className="mt-2 text-sm text-shortfall">
          {t("connect.failed")}
        </p>
      )}
    </section>
  );
}
