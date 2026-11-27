"use client";

import { type ReactNode, useCallback, useEffect, useId, useRef, useState } from "react";

import { cn } from "@/lib/utils";

export type PageTab = {
  id: string;
  label: string;
  count?: number;
  content: ReactNode;
  /** Other #hash anchors that live in this tab (old deep links such as /financing#grow keep working). */
  anchors?: string[];
};

/**
 * Splits a long page into a few tabs so each screen shows one thing. Only the open tab is rendered.
 * The open tab follows the URL hash (#id or one of its `anchors`), so deep links and the back button work;
 * arrow keys move between tabs (WAI-ARIA tabs pattern). Tabs wrap onto two lines on phones instead of scrolling.
 */
export function PageTabs({
  tabs,
  label,
  className,
  onChange,
}: {
  tabs: PageTab[];
  label: string;
  className?: string;
  onChange?: (id: string) => void;
}) {
  const base = useId();
  const [active, setActive] = useState(tabs[0]?.id);
  const tabsRef = useRef(tabs);
  useEffect(() => {
    tabsRef.current = tabs;
  });
  const key = tabs.map((t) => [t.id, ...(t.anchors ?? [])].join(",")).join("|");

  const fromHash = useCallback(() => {
    const hash = decodeURIComponent(window.location.hash.slice(1));
    if (!hash || !key) return;
    const match = tabsRef.current.find((t) => t.id === hash || t.anchors?.includes(hash));
    if (match) {
      setActive(match.id);
      // An anchor inside the tab: scroll to it once the tab has rendered.
      if (match.id !== hash) requestAnimationFrame(() => document.getElementById(hash)?.scrollIntoView({ block: "start" }));
    }
  }, [key]);

  useEffect(() => {
    fromHash();
    window.addEventListener("hashchange", fromHash);
    return () => window.removeEventListener("hashchange", fromHash);
  }, [fromHash]);

  const current = tabs.find((t) => t.id === active) ?? tabs[0];
  if (!current) return null;

  const select = (id: string, focus = false) => {
    setActive(id);
    onChange?.(id);
    window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}#${id}`);
    if (focus) requestAnimationFrame(() => document.getElementById(`${base}-tab-${id}`)?.focus());
  };

  const onKey = (e: React.KeyboardEvent) => {
    const i = tabs.findIndex((t) => t.id === current.id);
    let next = -1;
    if (e.key === "ArrowRight") next = (i + 1) % tabs.length;
    else if (e.key === "ArrowLeft") next = (i + tabs.length - 1) % tabs.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = tabs.length - 1;
    if (next < 0) return;
    e.preventDefault();
    select(tabs[next].id, true);
  };

  return (
    <div className={cn("min-w-0", className)}>
      <div role="tablist" aria-label={label} onKeyDown={onKey} className="flex flex-wrap gap-2 border-b border-border pb-3">
        {tabs.map((t) => {
          const on = t.id === current.id;
          return (
            <button
              key={t.id}
              id={`${base}-tab-${t.id}`}
              type="button"
              role="tab"
              aria-selected={on}
              aria-controls={`${base}-panel`}
              tabIndex={on ? 0 : -1}
              onClick={() => select(t.id)}
              className={cn(
                "inline-flex min-h-11 items-center gap-2 rounded-xl px-4 text-base font-semibold",
                "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris",
                on ? "bg-ink text-white" : "border border-border bg-card text-ink hover:bg-muted",
              )}
            >
              {t.label}
              {t.count !== undefined && (
                <span className={cn("rounded-full px-2 text-sm tabular-nums", on ? "bg-white/15" : "bg-muted")}>{t.count}</span>
              )}
            </button>
          );
        })}
      </div>
      <div role="tabpanel" id={`${base}-panel`} aria-labelledby={`${base}-tab-${current.id}`} className="min-w-0 pt-6">
        {current.content}
      </div>
    </div>
  );
}
