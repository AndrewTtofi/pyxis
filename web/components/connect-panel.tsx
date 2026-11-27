"use client";

import { Briefcase, Layers, Upload, Wallet, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { useAccountType } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { type AccountType, saveAccountType } from "@/lib/account-type";
import { api, type Integrations } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const CHOICES: { value: AccountType; label: keyof Messages; note: keyof Messages; icon: LucideIcon }[] = [
  { value: "business", label: "connect.manage.business", note: "connect.manage.businessNote", icon: Briefcase },
  { value: "personal", label: "connect.manage.personal", note: "connect.manage.personalNote", icon: Wallet },
  { value: "both", label: "connect.manage.both", note: "connect.manage.bothNote", icon: Layers },
];

/** "What do you want to manage?": optional, "Both" is preselected so Connect works straight away. */
function ManageChoice({ value, onChange, disabled }: { value: AccountType; onChange: (v: AccountType) => void; disabled: boolean }) {
  const { t } = useI18n();
  return (
    <fieldset className="mt-8 min-w-0" disabled={disabled}>
      <legend className="text-sm font-semibold text-ink">{t("connect.manage.title")}</legend>
      <div className="mt-2 grid gap-2 sm:grid-cols-3">
        {CHOICES.map(({ value: v, label, note, icon: Icon }) => {
          const on = v === value;
          return (
            <label
              key={v}
              className={cn(
                "relative flex min-w-0 cursor-pointer items-start gap-3 rounded-lg border bg-card p-3 transition-colors",
                "has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-verdigris",
                on ? "border-verdigris-deep ring-1 ring-verdigris-deep" : "border-border hover:bg-muted",
              )}
            >
              <input
                type="radio"
                name="account-type"
                value={v}
                checked={on}
                onChange={() => onChange(v)}
                className="sr-only"
              />
              <Icon aria-hidden className={cn("mt-0.5 size-4.5 shrink-0", on ? "text-verdigris-deep" : "text-muted-foreground")} strokeWidth={1.8} />
              <span className="min-w-0">
                <span className="block text-sm font-semibold break-words text-ink">{t(label)}</span>
                <span className="block text-xs break-words text-muted-foreground">{t(note)}</span>
              </span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

export function ConnectPanel() {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const integrations = useApi<Integrations>("/integrations");
  const jinius = integrations.data?.jinius;
  const saved = useAccountType();
  const [picked, setPicked] = useState<AccountType | null>(null);
  const choice = picked ?? saved;

  async function connect() {
    setBusy(true);
    setFailed(false);
    try {
      // Only write the profile when the choice differs from what is stored (the demo keeps "both").
      if (choice !== saved) await saveAccountType(choice);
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
      <ManageChoice value={choice} onChange={setPicked} disabled={busy} />
      <ol className="mt-6 divide-y divide-border rounded-lg border border-border bg-card">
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
        <li className="flex flex-wrap items-center justify-between gap-4 p-4 sm:p-5">
          <div className="min-w-0">
            <p className="font-semibold text-ink">{t("connect.statementRow")}</p>
            <p className="text-sm text-muted-foreground">{t("connect.statementRowBody")}</p>
          </div>
          <Link
            href={choice === "personal" ? "/import?workspace=personal" : "/import"}
            className="inline-flex h-11 items-center gap-2 rounded-md border border-border bg-card px-4 text-sm font-semibold text-ink hover:bg-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
          >
            <Upload aria-hidden className="size-4" />
            {t("connect.statement")}
          </Link>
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
