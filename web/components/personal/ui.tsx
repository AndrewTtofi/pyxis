"use client";

import {
  Banknote,
  Car,
  CircleHelp,
  Coffee,
  Dumbbell,
  Gift,
  HeartPulse,
  House,
  Plane,
  Shirt,
  ShoppingCart,
  Smartphone,
  Tv,
  Utensils,
  Zap,
  type LucideIcon,
} from "lucide-react";

import { formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** A white surface on the limestone page, the basic block of every personal page. */
export function Panel({
  title,
  subtitle,
  action,
  className,
  children,
  id,
}: {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  className?: string;
  children: React.ReactNode;
  id?: string;
}) {
  return (
    <section id={id} className={cn("min-w-0 rounded-2xl border border-border bg-card p-5 sm:p-6", className)}>
      {(title || action) && (
        <div className="mb-4 flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
          <div className="min-w-0">
            {title && <h2 className="text-base font-semibold text-ink">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-sm text-muted-foreground">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export const btn = {
  primary:
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-ink px-4 text-sm font-semibold text-white transition-colors hover:bg-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50",
  secondary:
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-border bg-card px-4 text-sm font-semibold text-ink transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50",
  ghost:
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl px-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50",
  link: "inline-flex min-h-11 items-center gap-1 rounded text-sm font-semibold text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-verdigris",
};

export const input =
  "min-h-11 w-full rounded-xl border border-input bg-card px-3 text-sm text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris";

/** A labelled progress bar. `tone` follows meaning: on track, nearly there, or over. */
export function Meter({
  value,
  max,
  tone = "good",
  label,
  className,
}: {
  value: number;
  max: number;
  tone?: "good" | "warn" | "bad" | "ink" | "muted";
  label: string;
  className?: string;
}) {
  const pct = max > 0 ? Math.max(0, Math.min(100, (value / max) * 100)) : 0;
  return (
    <div
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={Math.max(0, Math.min(value, max))}
      className={cn("h-2 w-full overflow-hidden rounded-full bg-muted", className)}
    >
      <div
        className={cn(
          "h-full rounded-full",
          tone === "good" && "bg-verdigris",
          tone === "warn" && "bg-carob",
          tone === "bad" && "bg-shortfall",
          tone === "ink" && "bg-ink",
          tone === "muted" && "bg-[#8aa3a6]",
        )}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}

const CATEGORY_ICONS: Record<string, LucideIcon> = {
  groceries: ShoppingCart,
  eating_out: Utensils,
  dining: Utensils,
  restaurants: Utensils,
  coffee: Coffee,
  housing: House,
  rent: House,
  utilities: Zap,
  bills: Zap,
  transport: Car,
  fuel: Car,
  subscriptions: Tv,
  entertainment: Tv,
  health: HeartPulse,
  fitness: Dumbbell,
  travel: Plane,
  shopping: Shirt,
  clothing: Shirt,
  gifts: Gift,
  phone: Smartphone,
  telecom: Smartphone,
  income: Banknote,
  salary: Banknote,
};

export function CategoryIcon({ category, className }: { category: string; className?: string }) {
  const Icon = CATEGORY_ICONS[category] ?? CircleHelp;
  return (
    <span aria-hidden className={cn("grid size-9 shrink-0 place-items-center rounded-xl bg-limestone-deep text-ink", className)}>
      <Icon className="size-4.5" strokeWidth={1.8} />
    </span>
  );
}

/** Money formatter bound to the current language. */
export function useMoney() {
  const { locale } = useI18n();
  return (cents: number, opts?: { sign?: boolean; precise?: boolean }) => formatMoney(cents, locale, opts);
}

export function monthName(ym: string, locale: string, style: "long" | "short" = "long") {
  const [y, m] = ym.split("-").map(Number);
  return new Intl.DateTimeFormat(locale, { month: style }).format(new Date(y, m - 1, 15));
}
