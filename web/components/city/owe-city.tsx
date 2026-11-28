"use client";

import { CalendarClock, Check, CreditCard, ExternalLink, Landmark } from "lucide-react";
import { useState } from "react";

import { LoadError } from "@/components/load-error";
import { btn, Panel } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { type CityFees, cityPaths, type FeeItem, type FeePayer, payFee } from "@/lib/city-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

/** "What you owe the city": Nicosia Municipality's yearly fees as upcoming payments, for the
 * business and for the household, payable through Bank of Cyprus or a JCC link after a tap. */
export function OweCity({ payers = ["business", "household"], onChanged }: { payers?: FeePayer[]; onChanged?: () => void } = {}) {
  const { t, lang, locale } = useI18n();
  const [payer, setPayer] = useState<FeePayer>(payers[0]);
  const fees = useApi<CityFees>(cityPaths.fees(lang, payer));
  const data = fees.data?.payer === payer ? fees.data : undefined;

  return (
    <Panel id="owe" title={t("city.owe.title")} subtitle={t("city.owe.subtitle")} className="scroll-mt-24">
      <div role="group" aria-label={t("city.owe.who")} className={cn("mb-4 inline-flex rounded-xl border border-border bg-muted p-1", payers.length < 2 && "hidden")}>
        {payers.map((p) => (
          <button
            key={p}
            type="button"
            aria-pressed={payer === p}
            onClick={() => setPayer(p)}
            className={cn(
              "min-h-11 rounded-lg px-3 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-verdigris",
              payer === p ? "bg-card text-ink shadow-sm" : "text-muted-foreground hover:text-ink",
            )}
          >
            {t(p === "business" ? "city.owe.business" : "city.owe.household")}
          </button>
        ))}
      </div>

      {fees.error && !data ? (
        <LoadError error={fees.error} onRetry={fees.refresh} />
      ) : !data ? (
        <Skeleton className="h-40" />
      ) : (
        <div className="space-y-4">
          <p className="text-lg font-semibold text-ink" data-testid="owe-total">
            {data.total_cents > 0 && data.next_due
              ? t("city.owe.total", { amount: formatMoney(data.total_cents, locale), date: formatDate(data.next_due, locale, "long") })
              : t("city.owe.nothing")}
          </p>
          <p className="inline-flex items-start gap-1.5 rounded-lg bg-accent px-3 py-2 text-sm text-verdigris-deep">
            <CalendarClock aria-hidden className="mt-0.5 size-4 shrink-0" strokeWidth={1.8} />
            {data.forecast_note}
          </p>
          <ul className="divide-y divide-border">
            {data.items.map((i) => (
              <FeeRow key={i.id} item={i} payee={data.payee} account={data.payee_account} onDone={() => {
                  void fees.refresh();
                  onChanged?.();
                }} />
            ))}
          </ul>
          <details className="text-sm">
            <summary className="inline-flex min-h-11 cursor-pointer items-center rounded font-semibold text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-verdigris">
              {t("city.owe.sources")}
            </summary>
            <ul className="mt-2 space-y-2">
              {data.not_owed.map((n) => (
                <li key={n.id} className="text-muted-foreground">
                  <span className="font-semibold text-ink">{n.name}:</span> {n.reason}
                </li>
              ))}
              {data.facts.map((f) => (
                <li key={f.id} className="text-ink">
                  {f.text}{" "}
                  <a href={f.url} target="_blank" rel="noreferrer" className="font-medium text-verdigris-deep underline underline-offset-2">
                    {f.source}
                  </a>
                </li>
              ))}
              <li className="text-muted-foreground">{data.due_note}</li>
            </ul>
          </details>
        </div>
      )}
    </Panel>
  );
}

function FeeRow({ item, payee, account, onDone }: { item: FeeItem; payee: string; account: string; onDone: () => void }) {
  const { t, locale } = useI18n();
  const [confirm, setConfirm] = useState<"boc" | "jcc" | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error>();
  const amount = formatMoney(item.amount_cents, locale);
  const due = formatDate(item.due, locale, "long");

  async function send(method: "boc" | "jcc") {
    setBusy(true);
    setError(undefined);
    try {
      await payFee(item.id, method);
      setConfirm(null);
      onDone();
    } catch (e) {
      setError(e as Error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="py-3 first:pt-0 last:pb-0" data-testid={`fee-${item.id}`}>
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <p className="font-semibold text-ink">{item.name}</p>
        <p className="font-semibold tabular-nums text-ink">
          {amount}
          {item.estimate && <span className="ml-1.5 rounded bg-muted px-1.5 py-0.5 text-xs font-medium text-muted-foreground">{t("city.owe.estimate")}</span>}
        </p>
      </div>
      <p className="text-sm text-muted-foreground">
        {t("city.owe.due", { date: due })} · {item.basis}
      </p>

      {item.status === "scheduled" && item.payment ? (
        <p className="mt-1.5 inline-flex items-center gap-1.5 text-sm font-semibold text-verdigris-deep">
          <Check aria-hidden className="size-4" />
          {t("city.owe.scheduled", { date: formatDate(item.payment.execution_date ?? item.due, locale, "long"), ref: item.payment.reference })}
        </p>
      ) : confirm ? (
        <div role="group" aria-label={t("city.owe.confirmLabel")} className="mt-2 rounded-xl border border-verdigris/40 bg-accent p-3">
          <p className="text-sm text-ink">
            {confirm === "boc" ? t("city.owe.confirmBoc", { amount, payee, account, date: due }) : t("city.owe.confirmJcc", { amount, payee })}
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <button type="button" className={btn.primary} disabled={busy} onClick={() => void send(confirm)}>
              {busy ? t("city.owe.sending") : t("ui.yes")}
            </button>
            <button type="button" className={btn.secondary} disabled={busy} onClick={() => setConfirm(null)}>
              {t("city.owe.cancel")}
            </button>
          </div>
          {error && (
            <div className="mt-2">
              <LoadError error={error} onRetry={() => void send(confirm)} />
            </div>
          )}
        </div>
      ) : (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <button type="button" className={btn.secondary} onClick={() => setConfirm("boc")}>
            <Landmark aria-hidden className="size-4" strokeWidth={1.8} />
            {t("city.owe.payBoc")}
          </button>
          {item.status === "link" && item.payment?.pay_url ? (
            <a href={item.payment.pay_url} target="_blank" rel="noreferrer" className={btn.link}>
              {t("city.owe.openJcc")}
              <ExternalLink aria-hidden className="size-4" />
            </a>
          ) : (
            <button type="button" className={btn.ghost} onClick={() => setConfirm("jcc")}>
              <CreditCard aria-hidden className="size-4" strokeWidth={1.8} />
              {t("city.owe.payJcc")}
            </button>
          )}
        </div>
      )}
    </li>
  );
}
