"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { type ReactNode, useRef, useState } from "react";

import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** Page numbers to show: all of them when few, else 1 … around the current page … last. */
function pageList(page: number, count: number): (number | "gap")[] {
  if (count <= 7) return Array.from({ length: count }, (_, i) => i + 1);
  const out: (number | "gap")[] = [1];
  const from = Math.max(2, page - 1);
  const to = Math.min(count - 1, page + 1);
  if (from > 2) out.push("gap");
  for (let p = from; p <= to; p++) out.push(p);
  if (to < count - 1) out.push("gap");
  out.push(count);
  return out;
}

/** Page numbers with previous/next, for tables. Renders nothing when everything fits on one page. */
export function Pagination({
  page,
  pageCount,
  onChange,
  total,
  pageSize,
  className,
}: {
  page: number;
  pageCount: number;
  onChange: (page: number) => void;
  total: number;
  pageSize: number;
  className?: string;
}) {
  const { t } = useI18n();
  if (pageCount <= 1) return null;
  const from = (page - 1) * pageSize + 1;
  const to = Math.min(total, page * pageSize);
  const item =
    "inline-flex min-h-10 min-w-10 items-center justify-center rounded-lg px-2 text-sm font-semibold tabular-nums focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:cursor-not-allowed disabled:opacity-40";
  return (
    <nav aria-label={t("list.pagination")} className={cn("mt-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2", className)}>
      <p aria-live="polite" className="text-sm text-muted-foreground tabular-nums">
        {t("list.range", { from, to, total })}
      </p>
      <ul className="flex flex-wrap items-center gap-1">
        <li>
          <button
            type="button"
            className={cn(item, "gap-1 text-ink hover:bg-limestone")}
            disabled={page <= 1}
            onClick={() => onChange(page - 1)}
            aria-label={t("list.prev")}
          >
            <ChevronLeft aria-hidden className="size-4" />
          </button>
        </li>
        {pageList(page, pageCount).map((p, i) =>
          p === "gap" ? (
            <li key={`gap-${i}`} aria-hidden className="px-1 text-muted-foreground">
              …
            </li>
          ) : (
            <li key={p}>
              <button
                type="button"
                aria-current={p === page ? "page" : undefined}
                aria-label={t("list.page", { page: p })}
                onClick={() => onChange(p)}
                className={cn(item, p === page ? "bg-ink text-white" : "text-ink hover:bg-limestone")}
              >
                {p}
              </button>
            </li>
          ),
        )}
        <li>
          <button
            type="button"
            className={cn(item, "gap-1 text-ink hover:bg-limestone")}
            disabled={page >= pageCount}
            onClick={() => onChange(page + 1)}
            aria-label={t("list.next")}
          >
            <ChevronRight aria-hidden className="size-4" />
          </button>
        </li>
      </ul>
    </nav>
  );
}

/**
 * Splits `items` into pages of `pageSize` and renders `children(pageItems)` above a {@link Pagination}.
 * Changing page moves focus to the top of the content (and scrolls it into view when it is above the screen),
 * so keyboard and screen-reader users start reading the new page from its first row.
 */
export function Paginated<T>({
  items,
  pageSize = 10,
  children,
  className,
  navClassName,
}: {
  items: T[];
  pageSize?: number;
  children: (pageItems: T[], offset: number) => ReactNode;
  className?: string;
  navClassName?: string;
}) {
  const [rawPage, setPage] = useState(1);
  const ref = useRef<HTMLDivElement>(null);
  const pageCount = Math.max(1, Math.ceil(items.length / pageSize));
  const page = Math.min(rawPage, pageCount);
  const offset = (page - 1) * pageSize;

  const go = (p: number) => {
    setPage(p);
    requestAnimationFrame(() => {
      const el = ref.current;
      if (!el) return;
      el.focus({ preventScroll: true });
      if (el.getBoundingClientRect().top < 0) el.scrollIntoView({ block: "start" });
    });
  };

  return (
    <div className={cn("min-w-0", className)}>
      <div ref={ref} tabIndex={-1} className="min-w-0 rounded-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris">
        {children(items.slice(offset, offset + pageSize), offset)}
      </div>
      <Pagination page={page} pageCount={pageCount} onChange={go} total={items.length} pageSize={pageSize} className={navClassName} />
    </div>
  );
}
