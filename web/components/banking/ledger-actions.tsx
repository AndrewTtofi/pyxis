"use client";

import { Landmark, PauseCircle, Users, Zap } from "lucide-react";

import { StaffNudge } from "@/components/b2c/nudges";
import { ConfirmAction } from "@/components/banking/confirm-action";
import { Section } from "@/components/section";
import { BANKING_SUGGESTIONS_PATH, type BankingSuggestion, type BankingSuggestions } from "@/lib/banking-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

type Props = { onDone?: () => void };

/**
 * Invoices and bills: what the agents suggest outside the cash plan. Jinius e-invoicing for slow
 * public customers (J1), electricity and water paid with Bank of Cyprus (B2), payroll as one
 * payment (B4), and holding a pending supplier batch when a customer is late (B5).
 */
export function LedgerActions({ onDone }: Props) {
  const { t, locale } = useI18n();
  const { data, refresh } = useApi<BankingSuggestions>(BANKING_SUGGESTIONS_PATH);
  if (!data) return null;
  const dueBills = data.utilities;
  const empty = !data.einvoice.length && !data.payroll.length && !dueBills.length && !data.holds.length;
  if (empty) return null;

  const done = () => {
    void refresh();
    onDone?.();
  };
  const el = locale === "el";
  const money = (c: number) => formatMoney(c, locale);
  const date = (iso: string) => formatDate(iso, locale);
  const status = (raw?: string | null) => {
    const key = `banking.status.${raw ?? "SUBMITTED"}` as Parameters<typeof t>[0];
    const text = t(key);
    return text === key ? (raw ?? "") : text;
  };

  return (
    <Section title={t("banking.title")} subtitle={t("banking.subtitle")}>
      <div className="grid gap-3 lg:grid-cols-2">
        {data.einvoice.map((s) => {
          const p = s.payload as { customer: string; einvoice_date: string; days_sooner: number | null; amount_cents: number };
          return (
            <Card key={s.key} icon={<Landmark aria-hidden className="size-4" />} title={t("banking.einvoice.title")} s={s} el={el}>
              <p className="text-sm font-medium text-verdigris-deep">
                {p.days_sooner
                  ? t("banking.einvoice.sooner", { date: date(p.einvoice_date), days: p.days_sooner })
                  : t("banking.einvoice.byDate", { date: date(p.einvoice_date) })}
              </p>
              <div className="mt-3">
                <ConfirmAction label={t("banking.einvoice.action")} confirmLabel={el ? s.title_el : s.title} path={s.path} amountCents={p.amount_cents} onDone={done} />
              </div>
            </Card>
          );
        })}

        {data.holds.map((s) => {
          const p = s.payload as { total_cents: number };
          return (
            <Card key={s.key} icon={<PauseCircle aria-hidden className="size-4" />} title={t("banking.hold.title")} s={s} el={el}>
              <div className="mt-3">
                <ConfirmAction label={t("banking.hold.action")} confirmLabel={el ? s.title_el : s.title} path={s.path} amountCents={p.total_cents} onDone={done} />
              </div>
            </Card>
          );
        })}

        {data.payroll.map((s) => {
          const p = s.payload as { total_cents: number; execution_date: string; lines: unknown[] };
          return (
            <Card key={s.key} icon={<Users aria-hidden className="size-4" />} title={t("banking.payroll.title")} s={s} el={el}>
              <p className="text-sm text-muted-foreground tabular-nums">
                {money(p.total_cents)} · {t("banking.payroll.people", { count: p.lines.length, date: date(p.execution_date) })}
              </p>
              <div className="mt-3">
                <ConfirmAction label={t("banking.payroll.action")} confirmLabel={el ? s.title_el : s.title} path={s.path} amountCents={p.total_cents} onDone={done} />
              </div>
            </Card>
          );
        })}

        {/* After payroll: staff could bank with Bank of Cyprus for free (app/staff) */}
        <StaffNudge className="lg:col-span-2" />

        {dueBills.length > 0 && (
          <div className="min-w-0 rounded-lg border border-border bg-card p-4">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Zap aria-hidden className="size-4" />
              {t("banking.utilities.title")}
            </h3>
            <p className="mt-1 text-sm text-muted-foreground">{t("banking.utilities.body")}</p>
            <ul className="mt-3 divide-y divide-border">
              {dueBills.map((b) => (
                <li key={b.bill_id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-ink">
                      {el ? b.label_el : b.biller_name} <span className="tabular-nums">{money(b.amount_cents)}</span>
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {b.status === "paid"
                        ? t("banking.utilities.paid", { status: status(b.bank_status) })
                        : t("banking.utilities.due", { date: date(b.due_date), number: b.bill_number })}
                    </p>
                  </div>
                  {b.status === "due" && b.path && (
                    <ConfirmAction
                      label={t("banking.utilities.action")}
                      confirmLabel={`${el ? b.label_el : b.biller_name} · ${date(b.due_date)}`}
                      path={b.path}
                      amountCents={b.amount_cents}
                      onDone={done}
                    />
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </Section>
  );
}

function Card({
  icon,
  title,
  s,
  el,
  children,
}: {
  icon: React.ReactNode;
  title: string;
  s: BankingSuggestion;
  el: boolean;
  children: React.ReactNode;
}) {
  return (
    <article className="min-w-0 rounded-lg border border-border bg-card p-4">
      <p className="flex items-center gap-2 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
        {icon}
        {title}
      </p>
      <h3 className="mt-1 text-sm font-semibold text-ink">{el ? s.title_el : s.title}</h3>
      <p className="mt-1 text-sm text-muted-foreground">{el ? s.rationale_el : s.rationale}</p>
      <div className="mt-2">{children}</div>
    </article>
  );
}
