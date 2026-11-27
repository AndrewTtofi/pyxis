"use client";

import { useState } from "react";

import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { cn } from "@/lib/utils";

// Same colours as the rest of the app: verdigris = money in, slate = money out, ink = result.
export const INK = "#0b2a30";
export const VERDIGRIS = "#2b8a7e";
export const VERDIGRIS_DEEP = "#1f6b62";
export const OUT = "#9aabbc";
export const OUT_DEEP = "#5f7488";
export const AXIS = "#4b6166";
export const GRID_OPACITY = 0.07;

export type T = (key: keyof Messages, vars?: Record<string, string | number>) => string;

export function pct(share: number, locale: string, digits = 0) {
  return new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: digits }).format(share);
}

export function compactMoney(euros: number, locale: string, sign = false) {
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency: "EUR",
    notation: "compact",
    signDisplay: sign ? "exceptZero" : "auto",
    // "€2.6K" between 1k and 10k, whole numbers otherwise ("€437", "€25K")
    maximumFractionDigits: Math.abs(euros) >= 1_000 && Math.abs(euros) < 10_000 ? 1 : 0,
  }).format(euros);
}

/** Round axis ticks (1, 2, 2.5 or 5 x 10^n steps), always including 0. */
export function niceTicks(min: number, max: number, target = 4): number[] {
  const lo = Math.min(0, min);
  const hi = Math.max(0, max);
  const span = hi - lo || 1;
  const raw = span / target;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? 10 * mag;
  const ticks: number[] = [];
  for (let v = Math.floor(lo / step) * step; v <= Math.ceil(hi / step) * step + step / 2; v += step) ticks.push(Math.round(v * 100) / 100);
  return ticks;
}

/** "October" / "Οκτώβριος" for "2026-10". */
// Intl gives the genitive in Greek ("Οκτωβρίου"); a month on its own needs the nominative.
const EL_MONTHS = ["Ιανουάριος", "Φεβρουάριος", "Μάρτιος", "Απρίλιος", "Μάιος", "Ιούνιος", "Ιούλιος", "Αύγουστος", "Σεπτέμβριος", "Οκτώβριος", "Νοέμβριος", "Δεκέμβριος"];

export function monthName(month: string, locale: string, style: "long" | "short" = "long") {
  if (style === "long" && locale.startsWith("el")) return EL_MONTHS[Number(month.slice(5, 7)) - 1] ?? month;
  const d = new Date(`${month}-15T12:00:00`);
  return new Intl.DateTimeFormat(locale, { month: style }).format(d);
}

/** Weekday name; 0 = Monday. */
export function weekdayName(weekday: number, locale: string, style: "long" | "short" = "long") {
  const d = new Date(2026, 10, 23 + weekday, 12); // 23 Nov 2026 is a Monday
  return new Intl.DateTimeFormat(locale, { weekday: style }).format(d);
}

export function categoryLabel(cat: string, t: T) {
  const key = `reports.cat.${cat}` as keyof Messages;
  const text = t(key);
  return text === key ? t("reports.cat.other") : text;
}

/** One report block: heading, a sentence with the takeaway, the chart, and a table alternative. */
export function ChartCard({
  id,
  title,
  takeaway,
  note,
  controls,
  legend,
  table,
  children,
  className,
}: {
  id: string;
  title: string;
  takeaway: React.ReactNode;
  note?: React.ReactNode;
  controls?: React.ReactNode;
  legend?: React.ReactNode;
  table?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  const { t } = useI18n();
  const [showTable, setShowTable] = useState(false);
  return (
    <section aria-labelledby={`${id}-title`} className={cn("min-w-0", className)}>
      <h2 id={`${id}-title`} className="text-lg font-semibold text-ink">
        {title}
      </h2>
      <p className="mt-1 max-w-3xl text-base leading-relaxed text-ink sm:text-lg">{takeaway}</p>
      <div className="mt-4 rounded-lg border border-border bg-card px-3 pt-4 pb-3 sm:px-5">
        {controls && <div className="mb-4">{controls}</div>}
        {showTable && table ? table : children}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-x-6 gap-y-1 text-sm text-muted-foreground">
          <div className="min-w-0">{!showTable && legend}</div>
          {table && (
            <button
              type="button"
              onClick={() => setShowTable((v) => !v)}
              aria-expanded={showTable}
              className="inline-flex min-h-11 items-center font-medium text-verdigris-deep underline-offset-2 hover:underline"
            >
              {showTable ? t("reports.showChart") : t("reports.showTable")}
            </button>
          )}
        </div>
      </div>
      {note && <p className="mt-2 max-w-3xl text-sm text-muted-foreground">{note}</p>}
    </section>
  );
}

export function Legend({ items }: { items: { label: string; swatch: React.ReactNode }[] }) {
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1">
      {items.map((i) => (
        <li key={i.label} className="flex items-center gap-2">
          <span aria-hidden className="inline-flex w-5 justify-center">
            {i.swatch}
          </span>
          {i.label}
        </li>
      ))}
    </ul>
  );
}

export function Swatch({ color, hatched }: { color: string; hatched?: boolean }) {
  return (
    <span
      className="inline-block size-3 rounded-sm"
      style={
        hatched
          ? {
              background: `repeating-linear-gradient(135deg, ${color} 0 2px, #fff 2px 4px)`,
              boxShadow: `inset 0 0 0 1px ${color}`,
            }
          : { background: color }
      }
    />
  );
}

export function LineSwatch({ color, dashed }: { color: string; dashed?: boolean }) {
  return <span className={cn("inline-block w-5 border-t-2", dashed && "border-dashed")} style={{ borderColor: color }} />;
}

/** A scrollable, keyboard-focusable table wrapper (the axe rule wants scroll regions focusable). */
export function TableFrame({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div
      tabIndex={0}
      role="region"
      aria-label={label}
      className="max-w-full overflow-x-auto rounded-md focus-visible:outline-2 focus-visible:outline-verdigris"
    >
      {children}
    </div>
  );
}

export const th = "px-1.5 py-2 font-medium sm:px-3";
export const td = "px-1.5 py-2 align-top tabular-nums sm:px-3";
