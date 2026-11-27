"use client";

import { Repeat } from "lucide-react";

import { ConfirmAction } from "@/components/banking/confirm-action";
import type { StandingOrder } from "@/lib/banking-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Goal } from "@/lib/personal-api";

type GoalWithOrder = Goal & { standing_order?: StandingOrder | null };

/** B1: "Put €X a month towards <goal>": a Bank of Cyprus standing order, after a tap. */
export function GoalStandingOrder({ goal, onDone }: { goal: Goal; onDone: () => void }) {
  const { t, locale } = useI18n();
  const g = goal as GoalWithOrder;
  const so = g.standing_order;
  const money = (c: number) => formatMoney(c, locale);

  if (so) {
    return (
      <div className="mt-2 rounded-md bg-accent px-3 py-2 text-xs text-verdigris-deep">
        <p className="flex items-center gap-1.5 font-semibold">
          <Repeat aria-hidden className="size-3.5" />
          {t("banking.goal.active", { amount: money(so.amount_cents), date: formatDate(so.start_date, locale) })}
        </p>
        {so.authorization_needed && <p className="mt-0.5">{t("banking.goal.pending")}</p>}
        <p className="mt-0.5 break-all text-muted-foreground">{t("banking.goal.ref", { ref: so.reference })}</p>
      </div>
    );
  }
  if (g.monthly_needed_cents <= 0) return null;
  const amount = Math.max(1_000, g.monthly_needed_cents);
  const next = new Date();
  const start = new Date(Date.UTC(next.getUTCFullYear(), next.getUTCMonth() + 1, 1)).toISOString().slice(0, 10);
  return (
    <div className="mt-2">
      <ConfirmAction
        label={t("banking.goal.cta", { amount: money(amount), goal: g.name })}
        confirmLabel={t("banking.goal.ctaNote", { date: formatDate(start, locale) })}
        path={`/personal/goals/${g.id}/standing-order`}
        body={{ amount_cents: amount }}
        amountCents={amount}
        onDone={onDone}
      />
    </div>
  );
}
