"use client";

import Link from "next/link";

import type { Financing } from "@/lib/financing-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { MoreDetails } from "@/components/ui/decision";

const LINK =
  "inline-flex min-h-11 items-center rounded-sm font-medium text-verdigris-deep underline underline-offset-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris";

/** Where the owner stands: the gap, what the plan already closed, and the safety floor. */
export function Situation({ data }: { data: Financing }) {
  const { t, locale } = useI18n();
  const s = data.situation;
  const money = (c: number) => formatMoney(c, locale);
  const covered = data.offer?.status === "executed";
  const short = s.gap_cents > 0;
  const when = formatDate(s.lowest_date, locale, "long").replace(/ \d{4}$/, "");

  let headline: string;
  if (!short) headline = t("financing.sit.none");
  else if (covered) headline = t("financing.sit.covered", { amount: money(s.gap_cents), date: when });
  else if (s.closed_by_plan_cents > 0) headline = t("financing.sit.shortAfterPlan", { amount: money(s.gap_cents), date: when });
  else headline = t("financing.sit.short", { amount: money(s.gap_cents), date: when });

  return (
    <section aria-labelledby="fin-situation" className="min-w-0">
      <h2 id="fin-situation" className="text-lg font-semibold text-ink">
        {t("financing.sit.title")}
      </h2>
      <p className="mt-2 max-w-3xl text-lg leading-relaxed text-ink sm:text-xl">{headline}</p>
      <div className="mt-2 max-w-3xl space-y-1 text-sm text-muted-foreground">
        {!short && (
          <p>
            {t("financing.sit.noneDetail", {
              amount: money(s.lowest_balance_cents),
              date: formatDate(s.lowest_date, locale),
              end: formatDate(s.horizon_end, locale),
            })}
          </p>
        )}
        {short && s.pending_actions > 0 && (
          <p>
            {t(s.pending_actions === 1 ? "financing.sit.pendingOne" : "financing.sit.pendingMany", {
              count: s.pending_actions,
              amount: money(s.gap_if_pending_approved_cents),
            })}{" "}
            <Link href="/cashflow#plan" className={LINK}>
              {t("financing.sit.reviewPlan")}
            </Link>
          </p>
        )}
      </div>

      <MoreDetails summary={t("financing.sit.numbers")} className="mt-3">
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-border bg-border lg:grid-cols-4">
        <Stat
          label={t("financing.sit.withoutHelp")}
          value={money(s.baseline_gap_cents)}
          note={s.baseline_gap_cents > 0 ? t("financing.sit.shortBy") : t("financing.sit.neverShort")}
          tone={s.baseline_gap_cents > 0 ? "short" : undefined}
        />
        <Stat label={t("financing.sit.closedByPlan")} value={money(s.closed_by_plan_cents)} tone={s.closed_by_plan_cents > 0 ? "in" : undefined} />
        <Stat
          label={covered ? t("financing.sit.coveredByLoan") : t("financing.sit.stillShort")}
          value={money(covered ? data.offer!.amount_cents : s.gap_cents)}
          note={short ? formatDate(s.lowest_date, locale, "long") : t("financing.sit.nothing")}
          tone={covered ? "in" : short ? "short" : undefined}
        />
        <div className="min-w-0 bg-card px-4 py-3">
          <dt className="text-sm text-muted-foreground">{t("financing.sit.buffer")}</dt>
          <dd className="mt-1 text-xl font-semibold text-ink tabular-nums sm:text-2xl">
            {s.cash_buffer_cents > 0 ? money(s.cash_buffer_cents) : t("financing.sit.bufferNone")}
          </dd>
          <dd className="mt-0.5 text-xs text-muted-foreground">
            {s.cash_buffer_cents > 0 && s.below_buffer_cents > 0 ? (
              <span className="text-carob-deep">{t("financing.sit.belowBuffer", { amount: money(s.below_buffer_cents) })}</span>
            ) : s.cash_buffer_cents > 0 ? (
              t("financing.sit.aboveBuffer")
            ) : (
              <Link href="/settings" className={cn(LINK, "min-h-11 text-xs")}>
                {t("financing.sit.setBuffer")}
              </Link>
            )}
          </dd>
        </div>
      </dl>
      </MoreDetails>
    </section>
  );
}

function Stat({ label, value, note, tone }: { label: string; value: string; note?: string; tone?: "in" | "short" }) {
  return (
    <div className="min-w-0 bg-card px-4 py-3">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd
        className={cn(
          "mt-1 text-xl font-semibold tabular-nums sm:text-2xl",
          tone === "short" ? "text-shortfall" : tone === "in" ? "text-verdigris-deep" : "text-ink",
        )}
      >
        {value}
      </dd>
      {note && <dd className="mt-0.5 text-xs text-muted-foreground">{note}</dd>}
    </div>
  );
}
