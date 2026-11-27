"use client";

import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import type { AccountWithBalance } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

export function AccountsPanel({ onDisconnect }: { onDisconnect?: () => void }) {
  const { t, locale } = useI18n();
  const { data, error, loading, refresh } = useApi<AccountWithBalance[]>("/bank/accounts");

  return (
    <Section
      title={t("accounts.title")}
      action={
        onDisconnect ? (
          <button
            type="button"
            onClick={() => window.confirm(t("settings.revokeConfirm")) && onDisconnect()}
            className="inline-flex min-h-11 items-center text-sm font-medium text-muted-foreground underline-offset-2 hover:text-ink hover:underline"
          >
            {t("settings.revoke")}
          </button>
        ) : undefined
      }
    >
      {error && <LoadError error={error} onRetry={refresh} />}
      {loading && !data && <Skeleton className="h-24" />}
      {data && data.length === 0 && <p className="text-sm text-muted-foreground">{t("accounts.empty")}</p>}
      {data && data.length > 0 && (
        <ul className="divide-y divide-border rounded-lg border border-border bg-card">
          {data.map(({ account, balance }) => (
            <li key={account.account_id} className="flex items-center justify-between gap-4 px-4 py-3">
              <div className="min-w-0">
                <p className="truncate font-medium text-ink">{account.name}</p>
                <p className="truncate text-xs text-muted-foreground">{account.iban ?? account.account_id}</p>
              </div>
              <div className="shrink-0 text-right">
                <p className="font-semibold text-ink">{formatMoney(balance.available_cents, locale)}</p>
                <p className="text-xs text-muted-foreground">{t("accounts.available")}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}
