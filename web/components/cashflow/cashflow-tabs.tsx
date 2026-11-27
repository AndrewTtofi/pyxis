"use client";

import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState, useSyncExternalStore } from "react";

import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export const CASHFLOW_TABS = ["plan", "grow", "payments", "activity"] as const;
export type CashflowTab = (typeof CASHFLOW_TABS)[number];

const DEFAULT: CashflowTab = "plan";
const ALIASES: Record<string, CashflowTab> = {
  plan: "plan",
  grow: "grow",
  growth: "grow",
  payments: "payments",
  events: "payments",
  // The what-ifs sit in a "Test a scenario" disclosure on the payments tab (which opens it for these links).
  whatifs: "payments",
  "what-ifs": "payments",
  whatif: "payments",
  activity: "activity",
  audit: "activity",
  transactions: "activity",
};
const CHANGE = "pyxis:cashflow-tab";

/** The tab named by the URL: `#activity` or `?tab=activity` (the hash wins); null when neither names one. */
function tabFromUrl(): CashflowTab | null {
  const hash = decodeURIComponent(window.location.hash.slice(1)).toLowerCase();
  const query = new URLSearchParams(window.location.search).get("tab")?.toLowerCase() ?? "";
  return ALIASES[hash] ?? ALIASES[query] ?? null;
}

function subscribe(onChange: () => void) {
  // Next's <Link> to "/cashflow#plan" on this same page uses pushState, which fires no hashchange: catch the
  // click and re-read the URL once the router has updated it.
  const onClick = (e: MouseEvent) => {
    const a = (e.target as Element | null)?.closest?.("a[href*='#']") as HTMLAnchorElement | null;
    if (!a || a.pathname !== window.location.pathname) return;
    for (const ms of [0, 60, 250]) window.setTimeout(() => window.dispatchEvent(new Event(CHANGE)), ms);
  };
  window.addEventListener("hashchange", onChange);
  window.addEventListener("popstate", onChange);
  window.addEventListener(CHANGE, onChange);
  document.addEventListener("click", onClick);
  return () => {
    window.removeEventListener("hashchange", onChange);
    window.removeEventListener("popstate", onChange);
    window.removeEventListener(CHANGE, onChange);
    document.removeEventListener("click", onClick);
  };
}

/**
 * The tabs under the forecast (Plan, Grow, Expected payments, Activity): a WAI-ARIA tablist with arrow-key, Home and
 * End navigation. The active tab lives in the URL hash, so `/cashflow#activity` (or `?tab=activity`) opens it and
 * links from alerts keep working; Plan, the default, has no hash. A panel mounts the first time it is shown and
 * then stays mounted (hidden), so a half-filled what-if or a list page survives switching tabs.
 */
export function CashflowTabs({
  panels,
  badges,
  ready,
}: {
  panels: Record<CashflowTab, ReactNode>;
  /** A small count next to a tab's label (e.g. proposals waiting on the plan). */
  badges?: Partial<Record<CashflowTab, number>>;
  /** True once the content above has its final height, so a deep link can scroll the tabs into view. */
  ready: boolean;
}) {
  const { t } = useI18n();
  const active = useSyncExternalStore(subscribe, () => tabFromUrl() ?? DEFAULT, () => DEFAULT);
  const [mounted, setMounted] = useState<ReadonlySet<CashflowTab>>(() => new Set([DEFAULT]));
  if (!mounted.has(active)) setMounted(new Set([...mounted, active]));
  const listRef = useRef<HTMLDivElement>(null);
  const scrolled = useRef(false);

  // A deep link (e.g. from an alert) lands on the tabs, not on the top of the forecast.
  useEffect(() => {
    if (!ready || scrolled.current) return;
    scrolled.current = true;
    if (tabFromUrl()) requestAnimationFrame(() => listRef.current?.scrollIntoView({ block: "start" }));
  }, [ready]);

  const select = (tab: CashflowTab, focus = false) => {
    const url = new URL(window.location.href);
    url.searchParams.delete("tab");
    url.hash = tab === DEFAULT ? "" : tab;
    window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
    window.dispatchEvent(new Event(CHANGE));
    if (focus) document.getElementById(`cashflow-tab-${tab}`)?.focus();
  };

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const i = CASHFLOW_TABS.indexOf(active);
    const n = CASHFLOW_TABS.length;
    const next =
      e.key === "ArrowRight" ? (i + 1) % n : e.key === "ArrowLeft" ? (i - 1 + n) % n : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : null;
    if (next === null) return;
    e.preventDefault();
    select(CASHFLOW_TABS[next], true);
  };

  return (
    <div className="mt-6">
      <div
        ref={listRef}
        role="tablist"
        aria-label={t("cashflow.tabs.label")}
        onKeyDown={onKeyDown}
        className="grid scroll-mt-20 grid-cols-4 border-b border-border sm:flex sm:gap-2"
      >
        {CASHFLOW_TABS.map((tab) => {
          const selected = tab === active;
          const count = badges?.[tab] ?? 0;
          return (
            <button
              key={tab}
              id={`cashflow-tab-${tab}`}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls={`cashflow-panel-${tab}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => select(tab)}
              className={cn(
                "-mb-px inline-flex min-h-11 min-w-0 items-center justify-center gap-1.5 border-b-2 px-1 text-sm font-semibold sm:px-4 sm:text-base",
                "focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-verdigris",
                selected ? "border-ink text-ink" : "border-transparent text-muted-foreground hover:text-ink",
              )}
            >
              {tab === "payments" ? (
                <>
                  <span className="truncate sm:hidden">{t("cashflow.tabs.payments")}</span>
                  <span className="hidden truncate sm:inline">{t("cashflow.tabs.paymentsLong")}</span>
                </>
              ) : (
                <span className="truncate">{t(`cashflow.tabs.${tab}`)}</span>
              )}
              {count > 0 && (
                <>
                  <span aria-hidden className="rounded-full bg-verdigris-deep px-1.5 text-xs leading-5 font-bold text-white tabular-nums">
                    {count}
                  </span>
                  <span className="sr-only">({t("cashflow.tabs.waiting", { count })})</span>
                </>
              )}
            </button>
          );
        })}
      </div>
      {CASHFLOW_TABS.map((tab) => (
        <div
          key={tab}
          id={`cashflow-panel-${tab}`}
          role="tabpanel"
          aria-labelledby={`cashflow-tab-${tab}`}
          tabIndex={0}
          hidden={tab !== active}
          className="pt-6 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-verdigris"
        >
          {mounted.has(tab) && panels[tab]}
        </div>
      ))}
    </div>
  );
}
