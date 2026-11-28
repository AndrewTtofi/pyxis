"use client";

import {
  ArrowLeftRight,
  BadgePercent,
  Bot,
  ChevronDown,
  Ellipsis,
  Calculator,
  ChartColumn,
  ChartLine,
  FileText,
  House,
  Landmark,
  MapPin,
  Upload,
  LayoutDashboard,
  Mail,
  Menu,
  Package,
  PiggyBank,
  Receipt,
  Settings,
  Sparkles,
  Tags,
  TrendingUp,
  Wallet,
  Waypoints,
  X,
  type LucideIcon,
  Target,
  UsersRound,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState } from "react";

import { AlertsBell } from "@/components/alerts/alerts-bell";
import { Logo } from "@/components/brand/logo";
import { AssistantPanel } from "@/components/assistant/assistant-panel";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { type AccountType, isAccountType } from "@/lib/account-type";
import { api, type Connection } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import type { Profile } from "@/lib/settings-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

type Shell = {
  connection: Connection | undefined;
  refreshConnection: () => Promise<void>;
  /** What the user manages (GET /profile `account_type`); "both" until the profile loads. */
  accountType: AccountType;
};

const ShellContext = createContext<Shell | null>(null);

/** Dispatch on window to open the assistant panel from inside a page. */
export const ASK_EVENT = "pyxis:ask";

/** Connection status shared by every page inside the shell. */
export function useShell(): Shell {
  const ctx = useContext(ShellContext);
  if (!ctx) throw new Error("useShell must be used inside AppShell");
  return ctx;
}

/** Business only, personal only, or both. Refetched whenever DATA_CHANGED_EVENT fires. */
export function useAccountType(): AccountType {
  return useShell().accountType;
}

type NavItem = { href: string; label: keyof Messages; icon: LucideIcon; also?: string[] };
type NavGroup = { label: keyof Messages; items: NavItem[]; more?: boolean };
export type Workspace = "business" | "personal";

/**
 * Navigation for owners with little computer experience: the few places they need every day at the top,
 * everything else under one "More" group (opened automatically when you are on one of its pages).
 * `also` lists other routes that count as being on that item (e.g. /loans under Loans & growth).
 */
const BUSINESS: NavGroup[] = [
  {
    label: "nav.groupDaily",
    items: [
      { href: "/", label: "nav.overview", icon: House },
      { href: "/cashflow", label: "nav.cashflow", icon: ChartLine },
      { href: "/transactions", label: "nav.transactions", icon: ArrowLeftRight },
      { href: "/invoices", label: "nav.ledger", icon: FileText },
      { href: "/offers", label: "nav.offers", icon: Tags },
      { href: "/financing", label: "nav.loansGrowth", icon: Landmark, also: ["/funding", "/plans", "/loans"] },
      { href: "/inventory", label: "nav.inventory", icon: Package },
    ],
  },
  {
    label: "nav.groupMore",
    more: true,
    items: [
      { href: "/agents", label: "nav.agents", icon: Bot },
      { href: "/jinius", label: "nav.jinius", icon: Waypoints },
      { href: "/city", label: "nav.city", icon: MapPin },
      { href: "/reports", label: "nav.reports", icon: ChartColumn },
      { href: "/brief", label: "nav.brief", icon: Mail },
      { href: "/afford", label: "nav.afford", icon: Calculator },
      { href: "/staff", label: "nav.staff", icon: UsersRound },
      { href: "/import", label: "nav.import", icon: Upload },
      { href: "/settings", label: "nav.settings", icon: Settings },
    ],
  },
];

const PERSONAL: NavGroup[] = [
  {
    label: "nav.groupMoney",
    items: [
      { href: "/personal", label: "nav.p.overview", icon: House },
      { href: "/personal/spending", label: "nav.p.spending", icon: Receipt },
      { href: "/personal/transactions", label: "nav.transactions", icon: ArrowLeftRight },
      { href: "/personal/save", label: "nav.p.save", icon: PiggyBank },
      { href: "/personal/goals", label: "nav.p.goals", icon: Target },
      { href: "/personal/offers", label: "nav.p.offers", icon: BadgePercent },
      { href: "/personal/city", label: "nav.p.city", icon: MapPin },
    ],
  },
  {
    label: "nav.groupMore",
    more: true,
    items: [
      { href: "/personal/invest", label: "nav.p.invest", icon: TrendingUp },
      { href: "/personal/loans", label: "nav.p.loans", icon: Landmark },
      { href: "/import", label: "nav.import", icon: Upload },
      { href: "/settings", label: "nav.settings", icon: Settings },
    ],
  },
];

const HOME: Record<Workspace, string> = { business: "/", personal: "/personal" };

/** Kept for pages and tests that list every business route. */
export const NAV = BUSINESS.flatMap((g) => g.items).map(({ href, label }) => ({ href, label }));

function isActive(href: string, pathname: string, also: string[] = []) {
  if (href === "/" || href === "/personal") return pathname === href;
  return [href, ...also].some((h) => pathname === h || pathname.startsWith(`${h}/`));
}

export function workspaceOf(pathname: string): Workspace {
  return pathname === "/personal" || pathname.startsWith("/personal/") ? "personal" : "business";
}

const WORKSPACE_KEY = "pyxis.workspace";

/** The workspace the user is in. Settings belongs to both, so it remembers the last one. */
function useWorkspace(accountType: AccountType): Workspace {
  const pathname = usePathname();
  const fromPath = workspaceOf(pathname);
  const shared = pathname.startsWith("/settings");
  const [remembered, setRemembered] = useState<Workspace>("business");
  useEffect(() => {
    if (shared) {
      const saved = window.sessionStorage.getItem(WORKSPACE_KEY);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- restore the last workspace once
      if (saved === "personal" || saved === "business") setRemembered(saved);
    } else {
      window.sessionStorage.setItem(WORKSPACE_KEY, fromPath);
    }
  }, [shared, fromPath]);
  // Only one side enabled: that side's navigation everywhere.
  if (accountType !== "both") return accountType;
  return shared ? remembered : fromPath;
}

/** A business page for a personal-only user (or the reverse): point to Settings instead of the page. */
function OtherSide({ side }: { side: Workspace }) {
  const { t } = useI18n();
  const business = side === "business";
  return (
    <section className="mx-auto max-w-xl py-20 text-center">
      <h1 className="text-2xl font-semibold text-balance break-words text-ink">
        {t(business ? "side.business.title" : "side.personal.title")}
      </h1>
      <p className="mt-3 text-muted-foreground">{t(business ? "side.business.body" : "side.personal.body")}</p>
      <div className="mt-6 flex flex-wrap justify-center gap-2">
        <Link
          href="/settings#account-type"
          className="inline-flex min-h-11 items-center rounded-lg bg-verdigris-deep px-4 text-sm font-medium text-white hover:bg-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
        >
          {t("side.settings")}
        </Link>
        <Link
          href={business ? HOME.personal : HOME.business}
          className="inline-flex min-h-11 items-center rounded-lg border border-border bg-card px-4 text-sm font-medium text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
        >
          {t(business ? "side.toPersonal" : "side.toBusiness")}
        </Link>
      </div>
    </section>
  );
}

function NavLink({ item, onNavigate, dark }: { item: NavItem; onNavigate?: () => void; dark: boolean }) {
  const { t } = useI18n();
  const pathname = usePathname();
  const active = isActive(item.href, pathname, item.also);
  const Icon = item.icon;
  return (
    <li>
      <Link
        href={item.href}
        onClick={onNavigate}
        aria-current={active ? "page" : undefined}
        className={cn(
          "group relative flex min-h-11 items-center gap-3 rounded-lg px-3 text-base font-medium transition-colors",
          "focus-visible:outline-2 focus-visible:outline-offset-2",
          dark
            ? active
              ? "bg-white/12 text-white focus-visible:outline-white"
              : "text-white/72 hover:bg-white/6 hover:text-white focus-visible:outline-white"
            : active
              ? "bg-ink text-white focus-visible:outline-verdigris"
              : "text-ink/80 hover:bg-muted hover:text-ink focus-visible:outline-verdigris",
        )}
      >
        {dark && active && <span aria-hidden className="absolute inset-y-2 left-0 w-0.75 rounded-full bg-sea" />}
        <Icon aria-hidden className="size-5 shrink-0" strokeWidth={1.8} />
        <span className="truncate">{t(item.label)}</span>
      </Link>
    </li>
  );
}

/** Business ⇄ Personal, the way a banking app switches between profiles. */
function WorkspaceSwitch({ workspace, dark, onNavigate }: { workspace: Workspace; dark: boolean; onNavigate?: () => void }) {
  const { t } = useI18n();
  const items: { ws: Workspace; label: keyof Messages; icon: LucideIcon }[] = [
    { ws: "business", label: "nav.business", icon: LayoutDashboard },
    { ws: "personal", label: "nav.personal", icon: Wallet },
  ];
  return (
    <div
      role="group"
      aria-label={t("nav.workspace")}
      className={cn("grid grid-cols-2 gap-1 rounded-xl p-1", dark ? "bg-black/25" : "bg-muted")}
    >
      {items.map(({ ws, label }) => {
        const on = ws === workspace;
        return (
          <Link
            key={ws}
            href={HOME[ws]}
            onClick={onNavigate}
            aria-current={on ? "true" : undefined}
            className={cn(
              "flex min-h-11 items-center justify-center rounded-lg px-2 text-sm font-semibold transition-colors",
              "focus-visible:outline-2 focus-visible:outline-offset-2",
              dark
                ? on
                  ? "bg-white text-ink focus-visible:outline-white"
                  : "text-white/70 hover:text-white focus-visible:outline-white"
                : on
                  ? "bg-card text-ink shadow-sm focus-visible:outline-verdigris"
                  : "text-muted-foreground hover:text-ink focus-visible:outline-verdigris",
            )}
          >
            {t(label)}
          </Link>
        );
      })}
    </div>
  );
}

function NavTree({ workspace, dark, onNavigate }: { workspace: Workspace; dark: boolean; onNavigate?: () => void }) {
  const { t } = useI18n();
  const pathname = usePathname();
  const groups = workspace === "personal" ? PERSONAL : BUSINESS;
  const main = groups.filter((g) => !g.more);
  const more = groups.find((g) => g.more);
  const inMore = !!more?.items.some((i) => isActive(i.href, pathname, i.also));
  const [moreOpen, setMoreOpen] = useState(inMore);
  const open = moreOpen || inMore;
  const askPyxis = () => {
    onNavigate?.();
    window.dispatchEvent(new Event(ASK_EVENT));
  };
  // Every page mounts its own AppShell, so the menu would jump back to the top on each click:
  // remember where it was scrolled (per workspace, sidebar vs phone sheet) and put it back before paint.
  const navRef = useRef<HTMLElement>(null);
  const scrollKey = `pyxis:nav-scroll:${workspace}:${onNavigate ? "sheet" : "side"}`; // the phone menu sheet passes onNavigate
  useLayoutEffect(() => {
    const el = navRef.current;
    if (!el) return;
    const saved = Number(sessionStorage.getItem(scrollKey) ?? 0);
    if (saved > 0) el.scrollTop = saved;
  }, [scrollKey]);
  const rememberScroll = () => {
    if (navRef.current) sessionStorage.setItem(scrollKey, String(navRef.current.scrollTop));
  };
  return (
    <nav
      ref={navRef}
      onScroll={rememberScroll}
      aria-label={t("nav.label")}
      className={cn("-mx-1 flex min-h-0 flex-1 flex-col overflow-y-auto px-1", dark ? "scrollbar-dark" : "scrollbar-light")}
    >
      <div className="flex flex-col gap-4">
        {main.map((g) => (
          <ul key={g.label} aria-label={t(g.label)} className="flex flex-col gap-0.5">
            {g.items.map((item) => (
              <NavLink key={item.href} item={item} dark={dark} onNavigate={onNavigate} />
            ))}
            <li>
              <button
                type="button"
                onClick={askPyxis}
                className={cn(
                  "flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-base font-medium transition-colors",
                  "focus-visible:outline-2 focus-visible:outline-offset-2",
                  dark ? "text-sea hover:bg-white/6 focus-visible:outline-white" : "text-verdigris-deep hover:bg-muted focus-visible:outline-verdigris",
                )}
              >
                <Sparkles aria-hidden className="size-5 shrink-0" strokeWidth={1.8} />
                <span className="truncate">{t("assistant.open")}</span>
              </button>
            </li>
          </ul>
        ))}
        {more && (
          <div>
            <button
              type="button"
              aria-expanded={open}
              aria-controls={`nav-more-${workspace}`}
              onClick={() => setMoreOpen(!open)}
              className={cn(
                "flex min-h-11 w-full items-center justify-between gap-3 rounded-lg px-3 text-base font-semibold transition-colors",
                "focus-visible:outline-2 focus-visible:outline-offset-2",
                dark ? "text-white/80 hover:bg-white/6 hover:text-white focus-visible:outline-white" : "text-ink hover:bg-muted focus-visible:outline-verdigris",
              )}
            >
              <span className="flex items-center gap-3">
                <Ellipsis aria-hidden className="size-5 shrink-0" strokeWidth={1.8} />
                {t(more.label)}
              </span>
              <ChevronDown aria-hidden className={cn("size-5 shrink-0 transition-transform", open && "rotate-180")} />
            </button>
            {open && (
              <ul id={`nav-more-${workspace}`} className="mt-0.5 flex flex-col gap-0.5">
                {more.items.map((item) => (
                  <NavLink key={item.href} item={item} dark={dark} onNavigate={onNavigate} />
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </nav>
  );
}

function initialsOf(name: string): string {
  const parts = name.split(/\s+/).filter(Boolean);
  return (parts.length > 1 ? parts[0][0] + parts[parts.length - 1][0] : (parts[0] ?? "?").slice(0, 2)).toUpperCase();
}

function Identity({ workspace, compact, own }: { workspace: Workspace; compact?: boolean; own?: string }) {
  const { t } = useI18n();
  // Demo data shows Maria; an imported statement shows the owner's own name (or a neutral label).
  const name =
    own !== undefined
      ? own || t(workspace === "personal" ? "shell.ownPerson" : "shell.ownBusiness")
      : t(workspace === "personal" ? "shell.personName" : "shell.businessName");
  const kind = t(workspace === "personal" ? "shell.personKind" : "shell.businessKind");
  const initials = own !== undefined ? initialsOf(name) : workspace === "personal" ? "MG" : "MB";
  return (
    <div className="flex min-w-0 items-center gap-3">
      <span
        aria-hidden
        className={cn(
          "grid size-9 shrink-0 place-items-center rounded-full text-xs font-bold",
          workspace === "personal" ? "bg-copper-soft text-copper-deep" : "bg-accent text-verdigris-deep",
        )}
      >
        {initials}
      </span>
      {!compact && (
        <span className="hidden min-w-0 leading-tight sm:block">
          <span className="block truncate text-sm font-semibold text-ink">{name}</span>
          <span className="block truncate text-xs text-muted-foreground">{kind}</span>
        </span>
      )}
    </div>
  );
}

function SidebarFooter({ mockMode, onReset }: { mockMode?: boolean; onReset: () => void }) {
  const { t } = useI18n();
  const link = "inline-flex min-h-11 items-center rounded hover:text-white focus-visible:outline-2 focus-visible:outline-white";
  return (
    <div className="mt-6 border-t border-white/10 pt-4 text-xs text-white/65">
      <div className="flex flex-wrap gap-x-4">
        <Link href="/pitch" className={link}>
          {t("footer.pitch")}
        </Link>
        {mockMode && (
          <button type="button" className={link} onClick={() => window.confirm(t("footer.resetConfirm")) && onReset()}>
            {t("footer.reset")}
          </button>
        )}
      </div>
      <p className="mt-1">{t("footer.licence")}</p>
    </div>
  );
}

/** Mobile: the four places people go most, always one tap away (like a banking app's tab bar). */
function TabBar({ workspace }: { workspace: Workspace }) {
  const { t } = useI18n();
  const pathname = usePathname();
  const items = (workspace === "personal" ? PERSONAL : BUSINESS)[0].items.slice(0, 4);
  return (
    <nav
      aria-label={t("nav.shortcuts")}
      className="fixed inset-x-0 bottom-0 z-30 border-t border-border bg-card/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden"
    >
      <ul className="grid grid-cols-4">
        {items.map((item) => {
          const active = isActive(item.href, pathname, item.also);
          const Icon = item.icon;
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex min-h-15 flex-col items-center justify-center gap-1 px-1 text-xs font-medium",
                  "focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-verdigris",
                  active ? "text-verdigris-deep" : "text-muted-foreground",
                )}
              >
                <Icon aria-hidden className="size-5" strokeWidth={active ? 2.2 : 1.8} />
                <span className="line-clamp-2 max-w-full text-center leading-tight break-words">{t(item.label)}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

/**
 * App chrome, laid out like a banking app: a fixed navy sidebar with the Business / Personal switch,
 * a slim top bar, and the page using the full width. On phones: a top bar, a tab bar and a menu sheet.
 * `requireConnection` shows a "connect first" message instead of the page when no bank is linked.
 */
export function AppShell({
  children,
  requireConnection = true,
}: {
  children: React.ReactNode;
  requireConnection?: boolean;
}) {
  const { t, lang, setLang } = useI18n();
  const router = useRouter();
  const pathname = usePathname();
  const status = useApi<Connection>("/bank/status");
  const conn = status.data;
  const connected = !!conn?.connected;
  const profile = useApi<Profile>("/profile");
  const accountType: AccountType = isAccountType(profile.data?.account_type) ? profile.data.account_type : "both";
  const typeKnown = !!profile.data || !!profile.error;
  const workspace = useWorkspace(accountType);
  const pathSide = workspaceOf(pathname);
  const sharedPage = pathname.startsWith("/settings") || pathname.startsWith("/import");
  const sources = useApi<{ business: { source: string }; personal: { source: string } }>(
    connected ? "/import/status" : null,
  );
  const imported = sources.data?.[workspace]?.source === "import";
  const ownName = imported
    ? (workspace === "personal" ? profile.data?.owner_name : profile.data?.name)?.trim() ?? ""
    : undefined;
  const wrongSide = !sharedPage && accountType !== "both" && pathSide !== accountType;
  // Personal-only users have no shop street: Smart Nicosia opens as their own city page.
  const toPersonalCity = connected && accountType === "personal" && pathname === "/city";
  const toPersonalHome = (connected && accountType === "personal" && pathname === "/") || toPersonalCity;
  const refreshProfile = profile.refresh;
  const [menuOpen, setMenuOpen] = useState(false);
  const [askOpen, setAskOpen] = useState(false);

  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  // "Ask Pyxis" buttons inside a page (e.g. Home) open the same assistant panel.
  useEffect(() => {
    const onAsk = () => setAskOpen(true);
    window.addEventListener(ASK_EVENT, onAsk);
    return () => window.removeEventListener(ASK_EVENT, onAsk);
  }, []);

  // Personal-only users have no business overview: "/" opens their personal one.
  useEffect(() => {
    if (toPersonalHome) router.replace(toPersonalCity ? "/personal/city" : HOME.personal);
  }, [toPersonalHome, toPersonalCity, router]);

  const resetDemo = useCallback(async () => {
    await api.post("/demo/reset");
    await Promise.all([status.refresh(), refreshProfile()]);
    window.dispatchEvent(new Event("pyxis:reset"));
    router.push("/");
    window.scrollTo({ top: 0 });
  }, [status, router, refreshProfile]);

  const shell: Shell = { connection: conn, refreshConnection: status.refresh, accountType };

  let body: React.ReactNode;
  if (status.error && !conn) {
    body = (
      <div className="py-10">
        <LoadError error={status.error} onRetry={status.refresh} />
      </div>
    );
  } else if (!conn || (connected && (!typeKnown || toPersonalHome))) {
    // Wait for the account type too, so a personal-only user never starts the business agents.
    body = <Skeleton className="mt-10 h-64" />;
  } else if (requireConnection && !connected) {
    body = (
      <section className="mx-auto max-w-xl py-20 text-center">
        <h1 className="text-2xl font-semibold text-ink">{t("needsConnection.title")}</h1>
        <p className="mt-3 text-muted-foreground">{t("needsConnection.body")}</p>
        <Link
          href="/"
          className="mt-6 inline-flex min-h-11 items-center rounded-lg bg-verdigris-deep px-4 text-sm font-medium text-white hover:bg-ink"
        >
          {t("needsConnection.cta")}
        </Link>
      </section>
    );
  } else if (connected && wrongSide) {
    body = <OtherSide side={pathSide} />;
  } else {
    body = children;
  }

  const langButton = (
    <button
      type="button"
      lang={lang === "en" ? "el" : "en"}
      title={t("lang.switchLabel")}
      onClick={() => setLang(lang === "en" ? "el" : "en")}
      className="inline-flex min-h-11 items-center rounded-lg px-2.5 text-sm font-medium text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-verdigris"
    >
      {t("lang.switch")}
    </button>
  );

  return (
    <ShellContext.Provider value={shell}>
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col bg-ink px-4 pt-5 pb-4 text-white lg:flex">
        <Link
          href={HOME[workspace]}
          className="mb-6 flex items-center rounded-lg px-2 py-1 focus-visible:outline-2 focus-visible:outline-white"
        >
          <Logo tone="dark" />
        </Link>
        {connected && accountType === "both" && (
          <div className="mb-7">
            <WorkspaceSwitch workspace={workspace} dark />
          </div>
        )}
        {connected ? <NavTree workspace={workspace} dark /> : <div className="flex-1" />}
        <SidebarFooter mockMode={conn?.mock_mode || conn?.story === "overlay"} onReset={resetDemo} />
      </aside>

      <div className="flex min-h-dvh flex-col lg:pl-64">
        {/* Top bar */}
        <header className="sticky top-0 z-20 border-b border-border bg-card/90 backdrop-blur">
          <div className="flex h-16 items-center justify-between gap-3 px-4 sm:px-6 lg:px-10">
            <div className="flex min-w-0 items-center gap-3">
              <Link
                href={HOME[workspace]}
                className="flex items-center rounded-lg focus-visible:outline-2 focus-visible:outline-verdigris lg:hidden"
              >
                <Logo />
              </Link>
              {connected && (
                <div className="hidden lg:block">
                  <Identity workspace={workspace} own={ownName} />
                </div>
              )}
            </div>
            <div className="flex shrink-0 items-center gap-1 sm:gap-2">
              {conn?.mock_mode !== undefined && (
                <span
                  title={conn.mock_mode && !imported ? t("mode.sandboxHint") : undefined}
                  className={cn(
                    "hidden rounded-full px-2.5 py-1 text-xs font-medium sm:inline-block",
                    conn.mock_mode && !imported ? "bg-carob-soft text-carob-deep" : "bg-accent text-verdigris-deep",
                  )}
                >
                  {imported
                    ? t("mode.statement")
                    : conn.story === "overlay"
                      ? t("mode.sandboxStory")
                      : conn.mock_mode
                        ? t("mode.sandbox")
                        : t("mode.live")}
                </span>
              )}
              {connected && (
                <button
                  type="button"
                  onClick={() => setAskOpen(true)}
                  aria-expanded={askOpen}
                  className="hidden min-h-11 items-center gap-2 rounded-xl bg-ink px-3.5 text-sm font-semibold text-white hover:bg-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris lg:inline-flex"
                >
                  <Sparkles aria-hidden className="size-4 text-sea" />
                  {t("assistant.open")}
                </button>
              )}
              {connected && <AlertsBell />}
              {langButton}
              {connected && (
                <span className="hidden sm:inline lg:hidden">
                  <Identity workspace={workspace} compact own={ownName} />
                </span>
              )}
              {connected && (
                <button
                  type="button"
                  className="inline-flex min-h-11 items-center gap-1.5 rounded-lg border border-border px-2.5 text-sm font-medium text-ink lg:hidden"
                  aria-expanded={menuOpen}
                  aria-controls="mobile-nav"
                  onClick={() => setMenuOpen((o) => !o)}
                >
                  {menuOpen ? <X aria-hidden className="size-4" /> : <Menu aria-hidden className="size-4" />}
                  {menuOpen ? t("nav.close") : t("nav.menu")}
                </button>
              )}
            </div>
          </div>
        </header>

        {/* Mobile menu sheet */}
        {connected && menuOpen && (
          <div id="mobile-nav" className="fixed inset-x-0 top-16 bottom-0 z-40 overflow-y-auto bg-ink px-4 pt-4 pb-24 text-white lg:hidden">
            {accountType === "both" && (
              <div className="mb-6">
                <WorkspaceSwitch workspace={workspace} dark onNavigate={() => setMenuOpen(false)} />
              </div>
            )}
            <NavTree workspace={workspace} dark onNavigate={() => setMenuOpen(false)} />
            <SidebarFooter mockMode={conn?.mock_mode || conn?.story === "overlay"} onReset={resetDemo} />
          </div>
        )}

        <main className="w-full min-w-0 flex-1 px-4 pb-28 sm:px-6 lg:px-10 lg:pb-16">{body}</main>
      </div>

      {connected && <TabBar workspace={workspace} />}
      {connected && !askOpen && (
        <button
          type="button"
          onClick={() => setAskOpen(true)}
          aria-label={t("assistant.open")}
          className="fixed right-4 bottom-20 z-30 grid size-14 place-items-center rounded-full bg-ink text-sea shadow-lg shadow-ink/30 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris lg:hidden"
        >
          <Sparkles aria-hidden className="size-6" />
        </button>
      )}
      {connected && <AssistantPanel workspace={workspace} open={askOpen} onClose={() => setAskOpen(false)} />}
    </ShellContext.Provider>
  );
}

/** Standard page heading for the inner pages. */
export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4 pt-8 pb-7">
      <div className="min-w-0 max-w-3xl">
        <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">{title}</h1>
        {subtitle && <p className="mt-1.5 text-muted-foreground">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}
