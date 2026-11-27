"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useState } from "react";

import { AppFooter } from "@/components/app-footer";
import { AlertsBell } from "@/components/alerts/alerts-bell";
import { AppHeader } from "@/components/app-header";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { api, type Connection } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

type Shell = {
  connection: Connection | undefined;
  refreshConnection: () => Promise<void>;
};

const ShellContext = createContext<Shell | null>(null);

/** Connection status shared by every page inside the shell. */
export function useShell(): Shell {
  const ctx = useContext(ShellContext);
  if (!ctx) throw new Error("useShell must be used inside AppShell");
  return ctx;
}

export const NAV: { href: string; label: keyof Messages }[] = [
  { href: "/", label: "nav.overview" },
  { href: "/cashflow", label: "nav.cashflow" },
  { href: "/invoices", label: "nav.ledger" },
  { href: "/agents", label: "nav.agents" },
  { href: "/afford", label: "nav.afford" },
  { href: "/reports", label: "nav.reports" },
  { href: "/financing", label: "nav.financing" },
  { href: "/brief", label: "nav.brief" },
  { href: "/settings", label: "nav.settings" },
];

function NavLinks({ onNavigate, className }: { onNavigate?: () => void; className?: string }) {
  const { t } = useI18n();
  const pathname = usePathname();
  return (
    <ul className={className}>
      {NAV.map((item) => {
        const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
        return (
          <li key={item.href}>
            <Link
              href={item.href}
              onClick={onNavigate}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex min-h-10 items-center rounded-md px-3 text-sm font-medium transition-colors",
                "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris",
                active ? "bg-ink text-white" : "text-ink/80 hover:bg-muted hover:text-ink",
              )}
            >
              {t(item.label)}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

/**
 * Page chrome: header, navigation (sidebar on large screens, a menu on small ones), footer.
 * `requireConnection` shows a "connect first" message instead of the page when no bank is linked.
 */
export function AppShell({
  children,
  requireConnection = true,
}: {
  children: React.ReactNode;
  requireConnection?: boolean;
}) {
  const { t } = useI18n();
  const router = useRouter();
  const status = useApi<Connection>("/bank/status");
  const conn = status.data;
  const connected = !!conn?.connected;
  const [menuOpen, setMenuOpen] = useState(false);

  const resetDemo = useCallback(async () => {
    await api.post("/demo/reset");
    await status.refresh();
    window.dispatchEvent(new Event("tameio:reset"));
    router.push("/");
    window.scrollTo({ top: 0 });
  }, [status, router]);

  const shell: Shell = { connection: conn, refreshConnection: status.refresh };

  let body: React.ReactNode;
  if (status.error && !conn) {
    body = (
      <div className="py-10">
        <LoadError error={status.error} onRetry={status.refresh} />
      </div>
    );
  } else if (!conn) {
    body = <Skeleton className="mt-10 h-64" />;
  } else if (requireConnection && !connected) {
    body = (
      <section className="mx-auto max-w-xl py-20 text-center">
        <h1 className="text-2xl font-semibold text-ink">{t("needsConnection.title")}</h1>
        <p className="mt-3 text-muted-foreground">{t("needsConnection.body")}</p>
        <Link
          href="/"
          className="mt-6 inline-flex min-h-10 items-center rounded-md bg-verdigris px-4 text-sm font-medium text-white hover:bg-verdigris-deep"
        >
          {t("needsConnection.cta")}
        </Link>
      </section>
    );
  } else {
    body = children;
  }

  return (
    <ShellContext.Provider value={shell}>
      <AppHeader
        mockMode={conn?.mock_mode}
        alerts={connected ? <AlertsBell /> : undefined}
        menu={
          connected ? (
            <button
              type="button"
              className="inline-flex min-h-9 items-center rounded-md border border-border px-3 text-sm font-medium text-ink lg:hidden"
              aria-expanded={menuOpen}
              aria-controls="mobile-nav"
              onClick={() => setMenuOpen((o) => !o)}
            >
              {menuOpen ? t("nav.close") : t("nav.menu")}
            </button>
          ) : undefined
        }
      />
      {connected && menuOpen && (
        <nav id="mobile-nav" aria-label={t("nav.label")} className="border-b border-border bg-card lg:hidden">
          <NavLinks onNavigate={() => setMenuOpen(false)} className="mx-auto grid max-w-7xl gap-1 px-4 py-3 sm:grid-cols-2 sm:px-6" />
        </nav>
      )}
      <div className="mx-auto flex w-full max-w-7xl flex-1 gap-10 px-4 sm:px-6">
        {connected && (
          <nav aria-label={t("nav.label")} className="hidden w-48 shrink-0 lg:block">
            <NavLinks className="sticky top-6 mt-10 flex flex-col gap-1" />
          </nav>
        )}
        <main className="min-w-0 flex-1 pb-20">{body}</main>
      </div>
      <AppFooter mockMode={conn?.mock_mode} onReset={resetDemo} />
    </ShellContext.Provider>
  );
}

/** Standard page heading for the inner pages. */
export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4 pt-10 pb-8">
      <div className="min-w-0 max-w-3xl">
        <h1 className="text-3xl font-semibold tracking-tight text-ink sm:text-4xl">{title}</h1>
        {subtitle && <p className="mt-2 text-muted-foreground">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}
