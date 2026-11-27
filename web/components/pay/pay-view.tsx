"use client";

import { CheckCircle2, CreditCard, FlaskConical, XCircle } from "lucide-react";
import { useParams, useSearchParams } from "next/navigation";
import { useEffect, useId, useState } from "react";

import { IngotMark } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";
import { parseEuros } from "@/lib/afford-api";
import { ApiError } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { declineTest, type PayMethod, type PayPage, payPagePath, payTest } from "@/lib/pay-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const field =
  "mt-1 block min-h-11 w-full min-w-0 rounded-lg border border-border bg-card px-3 text-lg text-ink tabular-nums focus-visible:outline-2 focus-visible:outline-verdigris";

/** Pyxis's own neutral test checkout (mock JCC gateway). Public: the customer opens it from a
 * reminder email or the counter QR. Deliberately not styled like any real payment provider. */
export function PayView() {
  const { orderId } = useParams<{ orderId: string }>();
  const search = useSearchParams();
  const { t, lang, setLang, locale } = useI18n();
  const { data, error } = useApi<PayPage>(orderId ? payPagePath(orderId) : null);
  const [result, setResult] = useState<PayPage | null>(null);
  const [busy, setBusy] = useState<PayMethod | "decline" | null>(null);
  const [failure, setFailure] = useState("");
  const [amount, setAmount] = useState("");
  const [amountError, setAmountError] = useState(false);
  const ids = useId();

  // A reminder written in Greek links with ?lang=el: show the page in the customer's language.
  const wanted = search.get("lang");
  useEffect(() => {
    if ((wanted === "el" || wanted === "en") && wanted !== lang) setLang(wanted);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once, from the link
  }, [wanted]);

  const page = result ?? data;
  const max = page?.max_amount_cents ?? 0;

  async function act(kind: PayMethod | "decline") {
    if (!page) return;
    setFailure("");
    let cents: number | undefined;
    if (page.amount_cents === null) {
      cents = Math.round(parseEuros(amount));
      if (!Number.isFinite(cents) || cents <= 0 || cents > max) {
        setAmountError(true);
        document.getElementById(`${ids}-amount`)?.focus();
        return;
      }
    }
    setAmountError(false);
    setBusy(kind);
    try {
      const body = { amount_cents: cents, language: lang };
      setResult(kind === "decline" ? await declineTest(orderId, body) : await payTest(orderId, { ...body, method: kind }));
    } catch (e) {
      setFailure(t("pay.error", { detail: e instanceof ApiError ? e.detail : String(e) }));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="flex min-h-full flex-1 flex-col bg-muted/40">
      <div role="note" className="border-b border-copper/40 bg-copper-soft px-4 py-3 text-ink">
        <div className="mx-auto flex max-w-lg items-start gap-3">
          <FlaskConical aria-hidden className="mt-0.5 size-5 shrink-0 text-copper-deep" />
          <div className="min-w-0">
            <p className="font-semibold">{t("pay.banner")}</p>
            <p className="mt-0.5 text-sm">{t("pay.bannerHint")}</p>
          </div>
        </div>
      </div>

      <main className="mx-auto w-full max-w-lg flex-1 px-4 py-6 sm:py-10">
        <div className="mb-4 flex items-center justify-between gap-3">
          <span className="flex items-center gap-2 text-sm font-semibold text-muted-foreground">
            <IngotMark className="size-5" stars={false} />
            {t("pay.metaTitle")}
          </span>
          <button
            type="button"
            onClick={() => setLang(lang === "el" ? "en" : "el")}
            aria-label={t("pay.langSwitchLabel")}
            className="min-h-11 rounded-lg border border-border bg-card px-3 text-sm font-semibold text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-verdigris"
          >
            {t("pay.langSwitch")}
          </button>
        </div>

        {error && !page && (
          <section className="rounded-xl border border-border bg-card p-6">
            <h1 className="text-xl font-semibold text-ink">{t("pay.closedTitle")}</h1>
            <p className="mt-2 text-muted-foreground">{t("pay.notFound")}</p>
          </section>
        )}
        {!error && !page && <div className="h-96 animate-pulse rounded-xl bg-muted" aria-busy="true" />}

        {page && (
          <section aria-labelledby={`${ids}-title`} className="overflow-hidden rounded-xl border border-border bg-card shadow-sm">
            <div className="border-b border-border p-5 sm:p-6">
              <h1 id={`${ids}-title`} className="text-2xl font-semibold tracking-tight text-ink break-words">
                {t("pay.title", { merchant: page.merchant })}
              </h1>
              <dl className="mt-4 grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1.5 text-sm">
                {page.invoice_number ? (
                  <>
                    <dt className="text-muted-foreground">{t("pay.invoice")}</dt>
                    <dd className="font-medium text-ink">{page.invoice_number}</dd>
                  </>
                ) : (
                  <>
                    <dt className="text-muted-foreground">{t("pay.reference")}</dt>
                    <dd className="font-medium text-ink">{t("pay.counter")}</dd>
                  </>
                )}
                {page.customer && (
                  <>
                    <dt className="text-muted-foreground">{t("pay.for")}</dt>
                    <dd className="font-medium break-words text-ink">{page.customer}</dd>
                  </>
                )}
              </dl>
              {page.amount_cents !== null && (
                <div className="mt-5">
                  <p className="text-sm text-muted-foreground">{t("pay.amount")}</p>
                  <p className="text-4xl font-semibold tracking-tight text-ink tabular-nums" data-testid="pay-amount">
                    {formatMoney(page.amount_cents, locale, { precise: true })}
                  </p>
                </div>
              )}
            </div>

            <div className="p-5 sm:p-6" aria-live="polite">
              {page.status === "paid" && (
                <Outcome
                  tone="ok"
                  title={t("pay.paidTitle")}
                  body={t("pay.paidBody", {
                    amount: formatMoney(page.amount_cents ?? 0, locale, { precise: true }),
                    merchant: page.merchant,
                    method: t(`pay.method.${page.method ?? "card"}` as keyof Messages),
                  })}
                  meta={page.paid_on ? formatDate(page.paid_on, locale, "long") : undefined}
                />
              )}
              {page.status === "declined" && (
                <Outcome tone="bad" title={t("pay.declinedTitle")} body={t("pay.declinedBody", { merchant: page.merchant })} />
              )}
              {(page.status === "refunded" || page.status === "reversed") && <Outcome tone="bad" title={t("pay.refundedTitle")} />}

              {page.status === "registered" && page.gateway === "test" && page.form_url && (
                <a
                  href={page.form_url}
                  className="inline-flex min-h-11 w-full items-center justify-center rounded-lg bg-ink px-4 font-semibold text-white"
                >
                  {t("pay.continueJcc")}
                </a>
              )}

              {page.status === "registered" && page.gateway === "mock" && (
                <div className="space-y-4">
                  {page.amount_cents === null && (
                    <div>
                      <label htmlFor={`${ids}-amount`} className="text-sm font-medium text-ink">
                        {t("pay.amountLabel")}
                      </label>
                      <input
                        id={`${ids}-amount`}
                        inputMode="decimal"
                        autoComplete="off"
                        value={amount}
                        onChange={(e) => setAmount(e.target.value)}
                        aria-invalid={amountError || undefined}
                        aria-describedby={`${ids}-amount-hint`}
                        className={field}
                        placeholder="0,00"
                      />
                      <p id={`${ids}-amount-hint`} className={cn("mt-1 text-sm", amountError ? "text-carob-deep" : "text-muted-foreground")}>
                        {t(amountError ? "pay.amountInvalid" : "pay.amountHint", { max: formatMoney(max, locale) })}
                      </p>
                    </div>
                  )}
                  <fieldset className="min-w-0">
                    <legend className="text-sm font-medium text-ink">{t("pay.choose")}</legend>
                    <div className="mt-2 grid gap-2">
                      <Button
                        size="lg"
                        className="min-h-11 bg-verdigris-deep text-base text-white hover:bg-ink"
                        disabled={busy !== null}
                        onClick={() => act("card")}
                      >
                        <CreditCard aria-hidden />
                        {busy === "card" ? t("pay.working") : t("pay.card")}
                      </Button>
                      <div className="grid gap-2 sm:grid-cols-2">
                        <Button variant="outline" size="lg" className="min-h-11 text-base" disabled={busy !== null} onClick={() => act("apple_pay")}>
                          {busy === "apple_pay" ? t("pay.working") : t("pay.applePay")}
                        </Button>
                        <Button variant="outline" size="lg" className="min-h-11 text-base" disabled={busy !== null} onClick={() => act("google_pay")}>
                          {busy === "google_pay" ? t("pay.working") : t("pay.googlePay")}
                        </Button>
                      </div>
                      <Button variant="ghost" size="lg" className="min-h-11 text-base text-carob-deep" disabled={busy !== null} onClick={() => act("decline")}>
                        {busy === "decline" ? t("pay.working") : t("pay.decline")}
                      </Button>
                    </div>
                  </fieldset>
                  <p className="text-sm text-muted-foreground">{t("pay.cardHint")}</p>
                  {failure && (
                    <p role="alert" className="text-sm font-medium text-carob-deep">
                      {failure}
                    </p>
                  )}
                </div>
              )}
            </div>
          </section>
        )}
      </main>

      <footer className="mx-auto w-full max-w-lg px-4 pb-8 text-sm text-muted-foreground">{t("pay.footer")}</footer>
    </div>
  );
}

function Outcome({ tone, title, body, meta }: { tone: "ok" | "bad"; title: string; body?: string; meta?: string }) {
  const Icon = tone === "ok" ? CheckCircle2 : XCircle;
  return (
    <div role="status" className="flex items-start gap-3">
      <Icon aria-hidden className={cn("mt-0.5 size-7 shrink-0", tone === "ok" ? "text-verdigris-deep" : "text-carob-deep")} />
      <div className="min-w-0">
        <p className="text-xl font-semibold text-ink">{title}</p>
        {body && <p className="mt-1 break-words text-ink">{body}</p>}
        {meta && <p className="mt-1 text-sm text-muted-foreground">{meta}</p>}
      </div>
    </div>
  );
}
