"use client";

import { useI18n } from "@/lib/i18n";
import { pick, type Category } from "@/lib/personal-api";
import { cn } from "@/lib/utils";

import { CategoryIcon, Meter, useMoney } from "./ui";

/** Spending per category this month, each against its budget and last month. */
export function CategoryBars({
  categories,
  selected,
  onSelect,
}: {
  categories: Category[];
  selected?: string | null;
  onSelect?: (key: string) => void;
}) {
  const { t, lang } = useI18n();
  const money = useMoney();
  const largest = Math.max(1, ...categories.map((c) => Math.abs(c.spent_cents)));
  return (
    <ul className="grid gap-x-8 gap-y-4 md:grid-cols-2">
      {categories.map((c) => {
        const spent = Math.abs(c.spent_cents);
        const over = c.budget_cents > 0 && spent > c.budget_cents;
        const near = c.budget_cents > 0 && !over && spent > c.budget_cents * 0.85;
        const last = Math.abs(c.last_month_cents);
        const change = last > 0 ? Math.round(((spent - last) / last) * 100) : null;
        const label = pick(c, "label", lang);
        const body = (
          <>
            <CategoryIcon category={c.key} />
            <div className="min-w-0 flex-1">
              <div className="flex items-baseline justify-between gap-3">
                <span className="truncate text-sm font-medium text-ink">{label}</span>
                <span className="shrink-0 text-sm font-semibold text-ink tabular-nums">{money(spent)}</span>
              </div>
              <Meter
                className="mt-2"
                value={spent}
                max={c.budget_cents > 0 ? c.budget_cents : largest}
                tone={over ? "bad" : near ? "warn" : c.budget_cents > 0 ? "good" : "muted"}
                label={label}
              />
              <div className="mt-1.5 flex flex-wrap justify-between gap-x-3 text-xs text-muted-foreground">
                <span className={cn(over && "font-medium text-shortfall")}>
                  {over
                    ? t("p.categories.over", { amount: money(spent - c.budget_cents) })
                    : c.budget_cents > 0
                      ? t("p.categories.budget", { spent: money(spent), budget: money(c.budget_cents) })
                      : t("p.categories.noBudget")}
                </span>
                {change !== null && change !== 0 && (
                  <span>{t("p.categories.vsLast", { change: `${change > 0 ? "+" : "−"}${Math.abs(change)}%` })}</span>
                )}
              </div>
            </div>
          </>
        );
        return (
          <li key={c.key}>
            {onSelect ? (
              <button
                type="button"
                aria-pressed={selected === c.key}
                onClick={() => onSelect(c.key)}
                className={cn(
                  "flex w-full items-start gap-3 rounded-xl p-2 -m-2 text-left transition-colors hover:bg-muted",
                  "focus-visible:outline-2 focus-visible:outline-verdigris",
                  selected === c.key && "bg-accent",
                )}
              >
                {body}
              </button>
            ) : (
              <div className="flex items-start gap-3">{body}</div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
