"use client";

import { useId, useMemo, useState } from "react";

import { categoryLabel, eventLabel } from "@/components/cashflow/labels";
import { Paginated } from "@/components/ui/paginated";
import type { CashEvent, PlanRow } from "@/lib/cashflow-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { useMediaQuery, SM_UP } from "@/lib/use-media-query";
import { cn } from "@/lib/utils";

type Direction = "all" | "in" | "out";

// Fewer rows per page on a phone, where each payment wraps onto two or three lines.
const PAGE = 6;
const PAGE_PHONE = 3;

export function EventsList({ events, plan }: { events: CashEvent[]; plan: PlanRow[] }) {
  const { t, lang, locale } = useI18n();
  const [direction, setDirection] = useState<Direction>("all");
  const [category, setCategory] = useState("all");
  const selectId = useId();
  const pageSize = useMediaQuery(SM_UP) ? PAGE : PAGE_PHONE;

  const categories = useMemo(() => {
    const seen = new Map<string, string>();
    for (const e of events) if (!seen.has(e.category)) seen.set(e.category, categoryLabel(e.category, t));
    return [...seen.entries()].sort((a, b) => a[1].localeCompare(b[1], locale));
  }, [events, t, locale]);

  const shown = events.filter(
    (e) =>
      (direction === "all" || (direction === "in" ? e.amount_cents > 0 : e.amount_cents < 0)) &&
      (category === "all" || e.category === category),
  );
  const total = shown.reduce((sum, e) => sum + e.amount_cents, 0);
  const paid = new Set(plan.filter((p) => p.kind === "bill_paid").map((p) => p.id));

  const byMonth = (page: CashEvent[]) => {
    const months: { key: string; items: CashEvent[] }[] = [];
    for (const e of page) {
      const key = e.date.slice(0, 7);
      if (months.at(-1)?.key !== key) months.push({ key, items: [] });
      months.at(-1)!.items.push(e);
    }
    return months;
  };

  const monthName = (key: string) =>
    new Intl.DateTimeFormat(locale, { month: "long", year: "numeric" }).format(new Date(`${key}-15T12:00:00`));

  return (
    <div className="min-w-0">
      <div className="flex flex-wrap items-end gap-x-4 gap-y-3">
        <fieldset className="min-w-0">
          <legend className="mb-1 text-sm text-muted-foreground">{t("cashflow.events.show")}</legend>
          <div className="inline-flex flex-wrap rounded-lg border border-border bg-card p-0.5">
            {(["all", "in", "out"] as const).map((d) => (
              <label
                key={d}
                className={cn(
                  "inline-flex min-h-11 cursor-pointer items-center rounded-md px-3 text-sm font-medium transition-colors",
                  "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-1 has-[:focus-visible]:outline-verdigris",
                  direction === d ? "bg-ink text-white" : "text-ink/80 hover:bg-muted",
                )}
              >
                <input
                  type="radio"
                  name="cashflow-direction"
                  value={d}
                  checked={direction === d}
                  onChange={() => setDirection(d)}
                  className="sr-only"
                />
                {t(`cashflow.events.${d}` as keyof Messages)}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="min-w-0">
          <label htmlFor={selectId} className="mb-1 block text-sm text-muted-foreground">
            {t("cashflow.events.category")}
          </label>
          <select
            id={selectId}
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="min-h-11 max-w-full rounded-lg border border-border bg-card px-2 text-sm text-ink focus-visible:outline-2 focus-visible:outline-verdigris"
          >
            <option value="all">{t("cashflow.events.allCategories")}</option>
            {categories.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <p className="mt-3 text-sm text-muted-foreground" aria-live="polite">
        {t("cashflow.events.count", { count: shown.length, amount: formatMoney(total, locale, { sign: true }) })}
      </p>

      {shown.length === 0 ? (
        <p className="mt-3 rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground">
          {t("cashflow.events.empty")}
        </p>
      ) : (
        <Paginated key={`${direction}-${category}`} items={shown} pageSize={pageSize} className="mt-3">
          {(page) => (
            <div className="space-y-5">
              {byMonth(page).map((m) => (
                <section key={m.key} aria-label={monthName(m.key)}>
                  <h3 className="mb-2 text-sm font-semibold text-ink first-letter:uppercase">{monthName(m.key)}</h3>
                  <ul className="divide-y divide-border overflow-hidden rounded-lg border border-border bg-card">
                    {m.items.map((e) => (
                      <EventRow key={e.id} e={e} label={eventLabel(e, t, lang)} paid={e.adjustment_id !== null && paid.has(e.adjustment_id)} />
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          )}
        </Paginated>
      )}
    </div>
  );
}

function EventRow({ e, label, paid }: { e: CashEvent; label: string; paid: boolean }) {
  const { t, locale } = useI18n();
  const mine = e.changed_by === "what_if";
  return (
    <li className={cn("flex gap-3 px-3 py-2.5 sm:px-4", mine && "bg-accent/50 shadow-[inset_3px_0_0_var(--verdigris)]")}>
      <span className="w-14 shrink-0 pt-0.5 text-xs leading-snug text-muted-foreground sm:w-24 sm:text-sm">
        {e.end_date ? (
          <>
            {formatDate(e.date, locale)}
            <span className="block">{t("cashflow.events.range", { start: "", end: formatDate(e.end_date, locale) }).trim()}</span>
          </>
        ) : (
          formatDate(e.date, locale)
        )}
      </span>
      <div className="min-w-0 flex-1">
        <p className="break-words text-sm font-medium text-ink">{label}</p>
        <p className="mt-0.5 flex flex-wrap gap-x-3 gap-y-0.5 text-sm text-muted-foreground">
          <span className={cn(e.origin === "what_if" && "font-medium text-verdigris-deep")}>
            {t(`cashflow.origin.${e.origin}` as keyof Messages)}
          </span>
          {e.changed_by && e.origin !== "what_if" && e.origin !== "plan" && (
            <span className={cn("font-medium", mine ? "text-verdigris-deep" : "text-ink/80")}>
              {t(mine ? "cashflow.events.changedWhatIf" : paid ? "cashflow.events.sentToBank" : "cashflow.events.changedPlan")}
            </span>
          )}
        </p>
      </div>
      <span
        className={cn(
          "shrink-0 pt-0.5 text-right text-sm font-semibold tabular-nums",
          e.amount_cents > 0 ? "text-verdigris-deep" : "text-ink",
        )}
      >
        {formatMoney(e.amount_cents, locale, { sign: true })}
      </span>
    </li>
  );
}
