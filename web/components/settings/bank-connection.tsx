"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { useShell } from "@/components/app-shell";
import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { MoreDetails } from "@/components/ui/decision";
import { CheckIcon, CrossIcon, Panel, StatusPill, linkButton, type Tone } from "@/components/settings/parts";
import { api, type AccountWithBalance } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { ConsentDetails } from "@/lib/settings-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const STATUS: Record<string, { key: "active" | "revoked" | "pending" | "expired"; tone: Tone }> = {
  active: { key: "active", tone: "positive" },
  revoked: { key: "revoked", tone: "neutral" },
  pending: { key: "pending", tone: "warning" },
  expired: { key: "expired", tone: "warning" },
};

function maskIban(iban: string | null, id: string) {
  const raw = iban ?? id;
  return `•••• ${raw.slice(-4)}`;
}

export function BankConnection() {
  const { t, locale } = useI18n();
  const { refreshConnection } = useShell();
  const consent = useApi<ConsentDetails>("/profile/consent");
  const c = consent.data;
  const accounts = useApi<AccountWithBalance[]>(c?.connected ? "/bank/accounts" : null);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [done, setDone] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (confirming) confirmRef.current?.focus();
  }, [confirming]);

  async function disconnect() {
    setBusy(true);
    setError(undefined);
    try {
      await api.delete("/bank/connection");
      setConfirming(false);
      setDone(true);
      await Promise.all([consent.refresh(), refreshConnection()]);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const status = c?.status ? STATUS[c.status] ?? { key: "pending", tone: "warning" } : undefined;
  const soon = c?.connected && c.days_left !== null && c.days_left <= 30;

  return (
    <Section title={t("prefs.bank.title")} subtitle={t("prefs.bank.subtitle")}>
      <p aria-live="polite" className="sr-only">
        {done ? t("settings.disconnected") : ""}
      </p>
      {consent.error && !c && <LoadError error={consent.error} onRetry={consent.refresh} />}
      {!c && !consent.error && <Skeleton className="h-72" />}
      {c && !c.status && (
        <Panel>
          <p className="font-medium text-ink">{t("prefs.bank.none")}</p>
          <p className="mt-1 text-sm text-muted-foreground">{t("prefs.bank.noneBody")}</p>
          <Link href="/" className={cn(linkButton, "mt-4 bg-verdigris-deep text-white hover:bg-verdigris")}>
            {t("prefs.bank.connect")}
          </Link>
        </Panel>
      )}
      {c && c.status && status && (
        <Panel className="p-0 sm:p-0">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border p-4 sm:px-6">
            <div className="min-w-0">
              <p className="font-semibold text-ink">{t("prefs.bank.provider")}</p>
              <p className="text-sm text-muted-foreground">{t("prefs.bank.providerNote")}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <StatusPill tone={status.tone}>{t(`prefs.bank.status.${status.key}`)}</StatusPill>
              {c.mock_mode && <StatusPill tone="neutral">{t("prefs.bank.demo")}</StatusPill>}
            </div>
          </div>

          {done && (
            <p className="mx-4 mt-4 rounded-md bg-muted px-3 py-2 text-sm text-ink sm:mx-6">
              {t("settings.disconnected")}
            </p>
          )}

          <div className="px-4 pt-2 pb-2 sm:px-6">
          <MoreDetails summary={t("prefs.bank.more")}>
          <dl className="grid gap-x-6 gap-y-4 py-2 text-sm sm:grid-cols-2">
            <div className="min-w-0">
              <dt className="text-muted-foreground">{t("prefs.bank.subscription")}</dt>
              <dd className="mt-0.5 font-mono text-ink break-all">{c.subscription_id_masked}</dd>
            </div>
            {c.granted_at && (
              <div className="min-w-0">
                <dt className="text-muted-foreground">{t("prefs.bank.granted")}</dt>
                <dd className="mt-0.5 text-ink">{formatDate(c.granted_at, locale, "long")}</dd>
              </div>
            )}
            {c.connected && c.expires_at && (
              <div className="min-w-0">
                <dt className="text-muted-foreground">{t("prefs.bank.expires")}</dt>
                <dd className={cn("mt-0.5", soon ? "font-medium text-carob-deep" : "text-ink")}>
                  {t("prefs.bank.daysLeft", {
                    date: formatDate(c.expires_at, locale, "long"),
                    days: c.days_left ?? 0,
                  })}
                </dd>
              </div>
            )}
            <div className="min-w-0">
              <dt className="text-muted-foreground">{t("prefs.bank.accounts")}</dt>
              <dd className="mt-0.5 text-ink">
                {c.connected && accounts.data ? (
                  <ul className="space-y-0.5">
                    {accounts.data.map(({ account }) => (
                      <li key={account.account_id} className="flex flex-wrap gap-x-2">
                        <span>{account.name}</span>
                        <span className="font-mono text-muted-foreground">
                          {maskIban(account.iban, account.account_id)}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  t("prefs.bank.accountsCount", { count: c.account_ids.length })
                )}
              </dd>
            </div>
          </dl>

          <div className="border-t border-border py-4">
            <h3 className="text-sm font-semibold text-ink">{t("prefs.bank.scopeTitle")}</h3>
            <ScopeList c={c} />
          </div>
          </MoreDetails>
          </div>

          {soon && c.expires_at && (
            <p className="mx-4 mb-4 rounded-md bg-carob-soft px-3 py-2 text-sm text-ink sm:mx-6">
              {t("prefs.bank.expiresSoon", { date: formatDate(c.expires_at, locale, "long") })}
            </p>
          )}

          {c.connected && (
            <div className="border-t border-border p-4 sm:px-6">
              {!confirming ? (
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="min-w-0 max-w-md text-sm text-muted-foreground">{t("prefs.bank.disconnectHint")}</p>
                  <button
                    type="button"
                    onClick={() => setConfirming(true)}
                    className={cn(linkButton, "border border-border bg-card text-ink hover:bg-muted")}
                  >
                    {t("settings.revoke")}
                  </button>
                </div>
              ) : (
                <div role="group" aria-labelledby="disconnect-q" className="rounded-lg bg-muted p-4">
                  <p id="disconnect-q" className="text-sm font-medium text-ink">
                    {t("settings.revokeConfirm")}
                  </p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button
                      ref={confirmRef}
                      type="button"
                      disabled={busy}
                      onClick={disconnect}
                      className={cn(linkButton, "bg-ink text-white hover:bg-ink/85")}
                    >
                      {busy ? t("prefs.bank.disconnecting") : t("prefs.bank.confirmYes")}
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => setConfirming(false)}
                      className={cn(linkButton, "border border-border bg-card text-ink hover:bg-limestone")}
                    >
                      {t("prefs.bank.confirmNo")}
                    </button>
                  </div>
                  {error && (
                    <p role="alert" className="mt-3 text-sm text-ink">
                      {t("prefs.bank.disconnectFailed", { reason: error })}
                    </p>
                  )}
                </div>
              )}
            </div>
          )}
        </Panel>
      )}
    </Section>
  );
}

function ScopeList({ c }: { c: { max_payments: number; max_amount_cents: number } }) {
  const { t, locale } = useI18n();
  return (
    <ul className="mt-3 space-y-2.5 text-sm text-ink">
      <li className="flex gap-2.5">
        <CheckIcon className="mt-0.5 text-verdigris" />
        <span>{t("prefs.bank.scopeRead")}</span>
      </li>
      <li className="flex gap-2.5">
        <CheckIcon className="mt-0.5 text-verdigris" />
        <span>{t("prefs.bank.scopePay")}</span>
      </li>
      <li className="flex gap-2.5">
        <CheckIcon className="mt-0.5 text-verdigris" />
        <span>
          {t("prefs.bank.scopeCap", {
            count: c.max_payments,
            amount: formatMoney(c.max_amount_cents, locale),
          })}
        </span>
      </li>
      <li className="flex gap-2.5">
        <CrossIcon className="mt-0.5 text-muted-foreground" />
        <span>{t("prefs.bank.scopeNever")}</span>
      </li>
    </ul>
  );
}
