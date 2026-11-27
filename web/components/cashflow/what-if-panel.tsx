"use client";

import { useId, useState } from "react";

import { WhatIfEffect } from "@/components/cashflow/cashflow-summary";
import { planRowText } from "@/components/cashflow/labels";
import { Button } from "@/components/ui/button";
import { type Cashflow, cashflowApi, type PlanRow, type WhatIfKind } from "@/lib/cashflow-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { cn } from "@/lib/utils";
import { ShowMore } from "@/components/ui/show-more";

const KINDS: WhatIfKind[] = ["one_off", "collection", "bill_date"];
const PLAN_KINDS = new Set(["collection", "bill_date", "bill_paid", "vat_reserve", "financing"]);

const field =
  "mt-1 block min-h-11 w-full min-w-0 rounded-lg border border-border bg-card px-2.5 text-sm text-ink focus-visible:outline-2 focus-visible:outline-verdigris";
const labelCls = "block text-sm font-medium text-ink";

/** Parses "4500", "4,500.50", "4.500" or "4.500,50" into cents; NaN if it isn't an amount. */
function parseEuros(text: string): number {
  let s = text.replace(/[\s€]/g, "");
  const commas = (s.match(/,/g) ?? []).length;
  const dots = (s.match(/\./g) ?? []).length;
  if (commas && dots) {
    // Both used: the later one is the decimal separator.
    const dec = s.lastIndexOf(",") > s.lastIndexOf(".") ? "," : ".";
    s = s.split(dec === "," ? "." : ",").join("").replace(",", ".");
  } else if (commas || dots) {
    const sep = commas ? "," : ".";
    const thousands = (commas || dots) > 1 || new RegExp(`\\${sep}\\d{3}$`).test(s);
    s = thousands ? s.split(sep).join("") : s.replace(sep, ".");
  }
  if (!/^\d+(\.\d{1,2})?$/.test(s)) return Number.NaN;
  return Math.round(parseFloat(s) * 100);
}

export function WhatIfPanel({ data, onChanged }: { data: Cashflow; onChanged: () => Promise<void> }) {
  const { t, locale } = useI18n();
  const [status, setStatus] = useState("");
  const mine = data.adjustments.filter((a) => a.source === "user");
  const plan = data.adjustments.filter((a) => a.source === "agent" && PLAN_KINDS.has(a.kind));

  return (
    <div className="grid min-w-0 gap-6 sm:gap-8 lg:grid-cols-2 lg:items-start">
      <section aria-labelledby="whatif-title" className="min-w-0 rounded-lg border border-border bg-card p-4 sm:p-5">
        <h2 id="whatif-title" className="text-lg font-semibold text-ink">
          {t("cashflow.whatif.title")}
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">{t("cashflow.whatif.subtitle")}</p>
        <WhatIfForm
          data={data}
          onAdded={async () => {
            await onChanged();
            setStatus(t("cashflow.whatif.added"));
          }}
        />
      </section>

      <div className="min-w-0 space-y-6 sm:space-y-8">
        <WhatIfEffect s={data.summary} />
        <section aria-labelledby="whatif-yours">
          <h2 id="whatif-yours" className="text-lg font-semibold text-ink">
            {t("cashflow.whatif.yours")}
          </h2>
          {mine.length === 0 ? (
            <p className="mt-2 rounded-lg border border-dashed border-border p-4 text-sm text-muted-foreground">
              {t("cashflow.whatif.effectNone", {
              amount: formatMoney(data.summary.lowest_balance_cents, locale),
              date: formatDate(data.summary.lowest_date, locale),
            })}
            </p>
          ) : (
            <ShowMore
              items={mine}
              pageSize={5}
              getKey={(row) => row.id}
              className="mt-2 space-y-2"
              render={(row) => (
                <MyWhatIf
                  row={row}
                  onRemoved={async () => {
                    await onChanged();
                    setStatus(t("cashflow.whatif.removed"));
                  }}
                />
              )}
            />
          )}
        </section>

        <section aria-labelledby="whatif-plan">
          <h2 id="whatif-plan" className="text-lg font-semibold text-ink">
            {t("cashflow.plan.title")}
          </h2>
          <p className="text-sm text-muted-foreground">{t("cashflow.plan.subtitle")}</p>
          {plan.length === 0 ? (
            <p className="mt-2 rounded-lg border border-dashed border-border p-4 text-sm text-muted-foreground">
              {t("cashflow.plan.empty")}
            </p>
          ) : (
            <ShowMore
              items={plan}
              pageSize={3}
              getKey={(row) => row.id}
              className="mt-2 divide-y divide-border rounded-lg border border-border bg-card"
              render={(row) => <PlanItem row={row} />}
            />
          )}
        </section>
      </div>

      <p className="sr-only" role="status" aria-live="polite">
        {status}
      </p>
    </div>
  );
}

function PlanItem({ row }: { row: PlanRow }) {
  const { t, locale } = useI18n();
  return <li className="px-3 py-2.5 text-sm text-ink sm:px-4">{planRowText(row, t, locale)}</li>;
}

function MyWhatIf({ row, onRemoved }: { row: PlanRow; onRemoved: () => Promise<void> }) {
  const { t, locale } = useI18n();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const text = planRowText(row, t, locale);

  async function remove() {
    setBusy(true);
    setError("");
    try {
      await cashflowApi.removeWhatIf(row.id);
      await onRemoved();
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <li className="rounded-lg border border-border bg-card p-3 shadow-[inset_3px_0_0_var(--verdigris)] sm:px-4">
      <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2">
        <div className="min-w-0 flex-1 basis-48">
          <p className="break-words text-sm font-medium text-ink">{text}</p>
          {row.note && <p className="mt-0.5 break-words text-xs text-muted-foreground">{row.note}</p>}
        </div>
        <Button
          variant="outline"
          onClick={remove}
          disabled={busy}
          aria-label={t("cashflow.whatif.removeLabel", { label: text })}
        >
          {t("cashflow.whatif.remove")}
        </Button>
      </div>
      {error && (
        <p role="alert" className="mt-2 rounded-md bg-carob-soft px-3 py-2 text-sm text-ink">
          {error}
        </p>
      )}
    </li>
  );
}

function WhatIfForm({ data, onAdded }: { data: Cashflow; onAdded: () => Promise<void> }) {
  const { t, locale } = useI18n();
  const id = useId();
  const [kind, setKind] = useState<WhatIfKind>("one_off");
  const [invoiceId, setInvoiceId] = useState("");
  const [billId, setBillId] = useState("");
  const [name, setName] = useState("");
  const [sign, setSign] = useState<-1 | 1>(-1);
  const [amount, setAmount] = useState("");
  const [date, setDate] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const { today, horizon_end: last } = data.summary;
  const invoice = data.invoices.find((i) => i.id === invoiceId);
  const bill = data.bills.find((b) => b.id === billId);
  const options = kind === "collection" ? data.invoices.length : kind === "bill_date" ? data.bills.length : 1;

  async function submit(ev: React.FormEvent) {
    ev.preventDefault();
    setError("");
    if (!date || date < today || date > last) {
      setError(t("cashflow.whatif.errorDate", { start: formatDate(today, locale), end: formatDate(last, locale) }));
      return;
    }
    let body;
    if (kind === "one_off") {
      const cents = parseEuros(amount);
      if (!name.trim()) return setError(t("cashflow.whatif.errorName"));
      if (!Number.isFinite(cents) || cents <= 0) return setError(t("cashflow.whatif.errorAmount"));
      body = { kind, on_date: date, amount_cents: sign * cents, label: name.trim(), note: note.trim() };
    } else {
      const ref = kind === "collection" ? invoiceId : billId;
      if (!ref) return setError(t("cashflow.whatif.errorPick"));
      body = { kind, on_date: date, ref_id: ref, note: note.trim() };
    }
    setBusy(true);
    try {
      await cashflowApi.addWhatIf(body);
      await onAdded();
      setName("");
      setAmount("");
      setNote("");
      setDate("");
      setInvoiceId("");
      setBillId("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="mt-4 space-y-4" noValidate>
      <fieldset>
        <legend className={labelCls}>{t("cashflow.whatif.kindLabel")}</legend>
        <div className="mt-1.5 grid gap-1.5">
          {KINDS.map((k) => (
            <label
              key={k}
              className={cn(
                "flex min-h-11 cursor-pointer items-center gap-2.5 rounded-lg border px-3 py-1.5 text-sm transition-colors",
                "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-1 has-[:focus-visible]:outline-verdigris",
                kind === k ? "border-ink bg-ink/[0.04] font-medium text-ink" : "border-border text-ink/85 hover:bg-muted",
              )}
            >
              <input
                type="radio"
                name={`${id}-kind`}
                value={k}
                checked={kind === k}
                onChange={() => {
                  setKind(k);
                  setError("");
                }}
                className="size-4 shrink-0 accent-ink"
              />
              {t(`cashflow.whatif.kind.${k}` as keyof Messages)}
            </label>
          ))}
        </div>
      </fieldset>

      {options === 0 ? (
        <p className="text-sm text-muted-foreground">{t("cashflow.whatif.nothingToMove")}</p>
      ) : (
        <>
          {kind === "collection" && (
            <div>
              <label htmlFor={`${id}-invoice`} className={labelCls}>
                {t("cashflow.whatif.invoice")}
              </label>
              <select id={`${id}-invoice`} value={invoiceId} onChange={(e) => setInvoiceId(e.target.value)} className={field}>
                <option value="">{t("cashflow.whatif.errorPick")}</option>
                {data.invoices.map((i) => (
                  <option key={i.id} value={i.id}>
                    {t("cashflow.whatif.invoiceOption", {
                      customer: i.customer,
                      number: i.number,
                      amount: formatMoney(i.amount_cents, locale),
                    })}
                  </option>
                ))}
              </select>
              {invoice && (
                <p className={cn("mt-1 text-xs", invoice.expected_date ? "text-muted-foreground" : "rounded bg-carob-soft px-2 py-1 text-ink")}>
                  {invoice.expected_date
                    ? t("cashflow.whatif.invoiceExpected", { date: formatDate(invoice.expected_date, locale) })
                    : invoice.status === "overdue"
                      ? t("cashflow.whatif.invoiceAtRisk")
                      : t("cashflow.whatif.invoiceLater")}
                </p>
              )}
            </div>
          )}

          {kind === "bill_date" && (
            <div>
              <label htmlFor={`${id}-bill`} className={labelCls}>
                {t("cashflow.whatif.bill")}
              </label>
              <select id={`${id}-bill`} value={billId} onChange={(e) => setBillId(e.target.value)} className={field}>
                <option value="">{t("cashflow.whatif.errorPick")}</option>
                {data.bills.map((b) => (
                  <option key={b.id} value={b.id}>
                    {t("cashflow.whatif.billOption", { supplier: `${b.supplier}: ${b.description}`, amount: formatMoney(b.amount_cents, locale) })}
                  </option>
                ))}
              </select>
              {bill && (
                <p className="mt-1 text-xs text-muted-foreground">
                  {t("cashflow.whatif.billHint", {
                    due: formatDate(bill.due_date, locale),
                    latest: formatDate(bill.latest_date, locale),
                  })}
                </p>
              )}
            </div>
          )}

          {kind === "one_off" && (
            <>
              <div>
                <label htmlFor={`${id}-name`} className={labelCls}>
                  {t("cashflow.whatif.name")}
                </label>
                <input
                  id={`${id}-name`}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  maxLength={120}
                  placeholder={t("cashflow.whatif.namePlaceholder")}
                  className={field}
                />
              </div>
              <fieldset>
                <legend className={labelCls}>{t("cashflow.whatif.direction")}</legend>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {([-1, 1] as const).map((s) => (
                    <label
                      key={s}
                      className={cn(
                        "flex min-h-11 flex-1 basis-36 cursor-pointer items-center gap-2 rounded-lg border px-3 text-sm",
                        "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-1 has-[:focus-visible]:outline-verdigris",
                        sign === s ? "border-ink bg-ink/[0.04] font-medium text-ink" : "border-border text-ink/85 hover:bg-muted",
                      )}
                    >
                      <input
                        type="radio"
                        name={`${id}-sign`}
                        checked={sign === s}
                        onChange={() => setSign(s)}
                        className="size-4 shrink-0 accent-ink"
                      />
                      {t(s < 0 ? "cashflow.whatif.out" : "cashflow.whatif.in")}
                    </label>
                  ))}
                </div>
              </fieldset>
              <div>
                <label htmlFor={`${id}-amount`} className={labelCls}>
                  {t("cashflow.whatif.amount")}
                </label>
                <input
                  id={`${id}-amount`}
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  inputMode="decimal"
                  autoComplete="off"
                  placeholder="4500"
                  className={field}
                />
              </div>
            </>
          )}

          <div>
            <label htmlFor={`${id}-date`} className={labelCls}>
              {t(kind === "collection" ? "cashflow.whatif.paidOn" : kind === "bill_date" ? "cashflow.whatif.payOn" : "cashflow.whatif.on")}
            </label>
            <input
              id={`${id}-date`}
              type="date"
              value={date}
              min={today}
              max={last}
              onChange={(e) => setDate(e.target.value)}
              className={field}
            />
            {kind === "bill_date" && bill && date > bill.latest_date && (
              <p className="mt-1 rounded bg-carob-soft px-2 py-1 text-xs text-ink">
                {t("cashflow.whatif.billLate", { latest: formatDate(bill.latest_date, locale) })}
              </p>
            )}
          </div>

          <div>
            <label htmlFor={`${id}-note`} className={labelCls}>
              {t("cashflow.whatif.note")}
            </label>
            <input
              id={`${id}-note`}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              maxLength={500}
              placeholder={t("cashflow.whatif.notePlaceholder")}
              className={field}
            />
          </div>

          {error && (
            <p role="alert" className="rounded-md bg-carob-soft px-3 py-2 text-sm text-ink">
              {error}
            </p>
          )}

          <Button type="submit" disabled={busy} className="h-9 w-full bg-verdigris-deep px-4 text-white hover:bg-ink sm:w-auto">
            {busy ? t("cashflow.whatif.adding") : t("cashflow.whatif.add")}
          </Button>
        </>
      )}
    </form>
  );
}
