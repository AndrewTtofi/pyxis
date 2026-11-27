"use client";

import { formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { KeyFigures as Key } from "@/lib/reports-api";
import { MoreDetails } from "@/components/ui/decision";
import { cn } from "@/lib/utils";

import { monthName, pct } from "./shared";

export function KeyFigures({ k }: { k: Key }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  const lastVsAvg = k.avg_sales_cents ? k.last_month_sales_cents / k.avg_sales_cents - 1 : 0;
  const afterAll = k.avg_left_cents - k.avg_vat_cents - k.avg_drawings_cents;
  const cents = Math.round(k.supplier_share * 100);
  const late = k.avg_days_to_pay != null && k.avg_days_to_pay > k.payment_terms_days + 5;

  return (
    <section aria-labelledby="key-title" className="min-w-0">
      <h2 id="key-title" className="text-lg font-semibold text-ink">
        {t("reports.key.title")}
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">
        {t("reports.key.subtitle", {
          count: k.full_months,
          first: monthName(k.first_full_month, locale),
          last: monthName(k.last_full_month, locale),
        })}
      </p>
      <dl className="mt-4 grid grid-cols-1 gap-px overflow-hidden rounded-lg border border-border bg-border sm:grid-cols-3">
        <Tile
          label={t("reports.key.sales")}
          value={money(k.avg_sales_cents)}
          suffix={t("reports.key.perMonth")}
          tone="in"
          text={t(Math.abs(lastVsAvg) < 0.02 ? "reports.key.salesFlat" : lastVsAvg > 0 ? "reports.key.salesUp" : "reports.key.salesDown", {
            month: monthName(k.last_full_month, locale),
            amount: money(k.last_month_sales_cents),
            pct: pct(Math.abs(lastVsAvg), locale),
          })}
        />
        <Tile
          label={t("reports.key.left")}
          value={formatMoney(k.avg_left_cents, locale, { sign: true })}
          suffix={t("reports.key.perMonth")}
          tone={k.avg_left_cents >= 0 ? "in" : "warn"}
          text={
            k.avg_sales_cents > 0
              ? t("reports.key.keep", { n: Math.max(0, Math.round((k.avg_left_cents / k.avg_sales_cents) * 100)) })
              : t("reports.key.leftText", {
                  vat: money(k.avg_vat_cents),
                  drawings: money(k.avg_drawings_cents),
                  after: formatMoney(afterAll, locale, { sign: true }),
                })
          }
        />
        <Tile
          label={t("reports.key.paid")}
          value={k.avg_days_to_pay == null ? t("reports.key.noData") : t("reports.key.days", { count: Math.round(k.avg_days_to_pay) })}
          tone={late ? "warn" : undefined}
          text={
            k.avg_days_to_pay == null
              ? t("reports.key.paidNone")
              : t(k.overdue_cents > 0 ? "reports.key.paidTextOverdue" : "reports.key.paidText", {
                  days: Math.round(k.avg_days_to_pay),
                  terms: k.payment_terms_days,
                  overdue: money(k.overdue_cents),
                })
          }
        />
      </dl>
      <MoreDetails className="mt-3" summary={t("reports.key.more")}>
        <dl className="grid grid-cols-1 gap-px overflow-hidden rounded-lg border border-border bg-border sm:grid-cols-3">
          <Tile
            label={t("reports.key.costs")}
            value={money(k.avg_running_costs_cents)}
            suffix={t("reports.key.perMonth")}
            text={t("reports.key.costsText")}
          />
          <Tile
            label={t("reports.key.suppliers")}
            value={pct(k.supplier_share, locale)}
            text={t("reports.key.suppliersText", { cents })}
          />
          <Tile
            label={t("reports.key.runway")}
            value={t("reports.key.days", { count: k.runway_days })}
            tone={k.runway_days < 30 ? "warn" : undefined}
            text={t("reports.key.runwayText", { balance: money(k.balance_cents), days: k.runway_days, daily: money(k.avg_daily_out_cents) })}
          />
        </dl>
        <p className="mt-2 text-sm text-muted-foreground">
          {t("reports.key.leftText", {
            vat: money(k.avg_vat_cents),
            drawings: money(k.avg_drawings_cents),
            after: formatMoney(afterAll, locale, { sign: true }),
          })}
        </p>
      </MoreDetails>
    </section>
  );
}

function Tile({
  label,
  value,
  suffix,
  text,
  tone,
}: {
  label: string;
  value: string;
  suffix?: string;
  text: string;
  tone?: "in" | "warn";
}) {
  return (
    <div className="min-w-0 bg-card px-4 py-4 sm:px-5">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="mt-1">
        <span
          className={cn(
            "text-2xl font-semibold tabular-nums sm:text-3xl",
            tone === "in" ? "text-verdigris-deep" : tone === "warn" ? "text-carob-deep" : "text-ink",
          )}
        >
          {value}
        </span>
        {suffix && <span className="ml-1 text-sm text-muted-foreground">{suffix}</span>}
        <p className="mt-2 text-base leading-relaxed text-ink">{text}</p>
      </dd>
    </div>
  );
}
