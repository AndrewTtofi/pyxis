"use client";

import { AccountsPanel } from "@/components/accounts-panel";
import { AppHeader } from "@/components/app-header";
import { AuditPanel } from "@/components/audit-panel";
import { ConnectPanel } from "@/components/connect-panel";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { TransactionsPanel } from "@/components/transactions-panel";
import type { Connection } from "@/lib/api";
import { useApi } from "@/lib/use-api";

export function Dashboard() {
  const status = useApi<Connection>("/bank/status");
  const conn = status.data;

  return (
    <>
      <AppHeader mockMode={conn?.mock_mode} />
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 pb-16 sm:px-6">
        {status.error && (
          <div className="py-10">
            <LoadError error={status.error} onRetry={status.refresh} />
          </div>
        )}
        {status.loading && !conn && <Skeleton className="mt-10 h-64" />}
        {conn && !conn.connected && <ConnectPanel />}
        {conn?.connected && (
          <div className="grid gap-10 pt-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
            <div className="flex min-w-0 flex-col gap-10">
              <TransactionsPanel />
            </div>
            <div className="flex min-w-0 flex-col gap-10">
              <AccountsPanel />
              <AuditPanel />
            </div>
          </div>
        )}
      </main>
    </>
  );
}
