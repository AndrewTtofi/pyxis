"use client";

import { ChevronDown, ChevronUp } from "lucide-react";
import { Fragment, type Key, type ReactNode, useLayoutEffect, useRef, useState } from "react";

import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/**
 * "Load more" for feeds and cards: shows the first `pageSize` items, then "Show 5 more" with a
 * "Showing 5 of 23" count (announced politely). Revealing more moves focus to the first new item, so keyboard
 * and screen-reader users land on what just appeared. `render` returns the list item itself (an `li` when
 * `as` is a list).
 */
export function ShowMore<T>({
  items,
  render,
  pageSize = 5,
  getKey,
  as: Tag = "ul",
  className,
  footerClassName,
  label,
}: {
  items: T[];
  render: (item: T, index: number) => ReactNode;
  pageSize?: number;
  getKey?: (item: T, index: number) => Key;
  as?: "ul" | "ol" | "div";
  className?: string;
  footerClassName?: string;
  /** Accessible name of the list (optional). */
  label?: string;
}) {
  const { t } = useI18n();
  const [shown, setShown] = useState(pageSize);
  const listRef = useRef<HTMLElement | null>(null);
  const focusIndex = useRef<number | null>(null);

  const visible = Math.min(shown, items.length);
  const remaining = items.length - visible;
  const next = Math.min(pageSize, remaining);

  useLayoutEffect(() => {
    const i = focusIndex.current;
    if (i == null) return;
    focusIndex.current = null;
    const el = listRef.current?.children[i] as HTMLElement | undefined;
    if (!el) return;
    if (!el.hasAttribute("tabindex")) el.setAttribute("tabindex", "-1");
    el.focus({ preventScroll: false });
  });

  const more = () => {
    focusIndex.current = visible;
    setShown(visible + pageSize);
  };
  const less = () => {
    setShown(pageSize);
    // Keep the reader near the list they collapsed.
    requestAnimationFrame(() => {
      const top = listRef.current?.getBoundingClientRect().top ?? 0;
      if (top < 0) listRef.current?.scrollIntoView({ block: "start" });
    });
  };

  return (
    <>
      <Tag
        ref={(el: HTMLElement | null) => {
          listRef.current = el;
        }}
        aria-label={label}
        className={className}
      >
        {items.slice(0, visible).map((item, i) => (
          <Fragment key={getKey ? getKey(item, i) : i}>{render(item, i)}</Fragment>
        ))}
      </Tag>
      {items.length > pageSize && (
        <div className={cn("mt-3 flex flex-wrap items-center gap-x-4 gap-y-2", footerClassName)}>
          <p aria-live="polite" className="text-sm text-muted-foreground tabular-nums">
            {t("list.showing", { shown: visible, total: items.length })}
          </p>
          {remaining > 0 ? (
            <button type="button" onClick={more} className={moreButton}>
              <ChevronDown aria-hidden className="size-4" />
              {t("list.showMore", { count: next })}
            </button>
          ) : (
            <button type="button" onClick={less} className={moreButton}>
              <ChevronUp aria-hidden className="size-4" />
              {t("list.showLess")}
            </button>
          )}
        </div>
      )}
    </>
  );
}

export const moreButton =
  "inline-flex min-h-11 items-center gap-1.5 rounded-full border border-border bg-card px-4 text-sm font-semibold text-ink hover:bg-limestone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris";
