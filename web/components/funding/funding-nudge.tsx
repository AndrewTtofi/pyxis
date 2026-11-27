"use client";

import { ArrowRight, Sparkles } from "lucide-react";
import Link from "next/link";

import type { Nudge } from "@/lib/funding-api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

/**
 * One line from Pyxis next to a big purchase (the oven on Inventory and in the growth plan, a "Can I afford it?"
 * of €1,000 and up): "Pyxis suggests: borrow and keep your cash. You could hire a baker in January." → /funding.
 */
export function FundingNudge({
  context,
  label,
  amountCents,
  date,
  compact,
  className,
}: {
  context: "oven" | "growth" | "afford" | "inventory";
  label?: string;
  amountCents?: number;
  date?: string;
  /** One line of text (inside dense panels such as the growth plan's oven lever). */
  compact?: boolean;
  className?: string;
}) {
  const { t, lang } = useI18n();
  const small = context === "afford" && (!amountCents || amountCents < 100_000);
  const q = new URLSearchParams({ context });
  if (label) q.set("label", label);
  if (amountCents) q.set("amount_cents", String(amountCents));
  if (date) q.set("date", date);
  const { data } = useApi<Nudge>(small ? null : `/funding/nudge?${q}`);
  if (!data?.show) return null;
  if (compact)
    return (
      <Link
        href={data.href}
        data-testid="funding-nudge"
        className={cn("flex min-h-10 min-w-0 items-start gap-2 text-sm font-medium break-words text-verdigris-deep underline-offset-4 hover:underline", className)}
      >
        <Sparkles aria-hidden className="mt-0.5 size-4 shrink-0" />
        <span className="min-w-0 [overflow-wrap:anywhere]">{lang === "el" ? data.text_el : data.text}</span>
      </Link>
    );
  return (
    <Link
      href={data.href}
      data-testid="funding-nudge"
      className={cn(
        "flex min-h-12 min-w-0 max-w-full items-center gap-3 rounded-lg border border-verdigris/40 bg-accent/40 px-4 py-3 text-base text-ink hover:bg-accent",
        className,
      )}
    >
      <Sparkles aria-hidden className="size-5 shrink-0 text-verdigris-deep" />
      <span className="min-w-0 flex-1 break-words whitespace-normal [overflow-wrap:anywhere]">{lang === "el" ? data.text_el : data.text}</span>
      <span className="inline-flex shrink-0 items-center gap-1 font-semibold text-verdigris-deep">
        <span className="hidden sm:inline">{t("funding.nudge.see")}</span>
        <ArrowRight aria-hidden className="size-4" />
      </span>
    </Link>
  );
}
