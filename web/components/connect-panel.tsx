"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export function ConnectPanel() {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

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
      <div className="mt-8 flex flex-col items-start gap-3">
        <Button size="lg" onClick={connect} disabled={busy} className="h-12 px-6 text-base">
          {busy ? t("connect.connecting") : t("connect.bank")}
        </Button>
        <p className="text-sm text-muted-foreground">{t("connect.consentNote")}</p>
        {failed && (
          <p role="alert" className="text-sm text-shortfall">
            {t("connect.failed")}
          </p>
        )}
      </div>
    </section>
  );
}
