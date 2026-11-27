"use client";

import { ExternalLink, QrCode } from "lucide-react";
import { useEffect, useState } from "react";

import { Section } from "@/components/section";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { COUNTER_PATH, type CounterQr, type JccOrders, ORDERS_PATH } from "@/lib/pay-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const TONES: Record<string, string> = {
  paid: "bg-verdigris/15 text-verdigris-deep",
  registered: "bg-muted text-ink",
  declined: "bg-carob-soft text-carob-deep",
  refunded: "bg-muted text-muted-foreground",
  reversed: "bg-muted text-muted-foreground",
};

/** Card payments through JCC: pay links from reminders, and the permanent counter QR (C1, C2). */
export function GetPaid() {
  const { t, locale } = useI18n();
  const { data, refresh } = useApi<JccOrders>(ORDERS_PATH);
  const [qr, setQr] = useState<CounterQr | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onReset = () => {
      setQr(null);
      setOpen(false);
      void refresh();
    };
    window.addEventListener("pyxis:reset", onReset);
    return () => window.removeEventListener("pyxis:reset", onReset);
  }, [refresh]);

  async function toggle() {
    if (!open && !qr) setQr(await api.get<CounterQr>(COUNTER_PATH));
    setOpen((v) => !v);
  }

  const orders = (data?.orders ?? []).slice(0, 6);
  return (
    <Section
      title={t("getPaid.title")}
      subtitle={t("getPaid.subtitle")}
      action={
        <Button variant="outline" size="lg" aria-expanded={open} aria-controls="counter-qr" onClick={toggle}>
          <QrCode aria-hidden />
          {open ? t("getPaid.hideQr") : t("getPaid.showQr")}
        </Button>
      }
    >
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_auto]">
        <div className="min-w-0 rounded-lg border border-border bg-card p-4">
          {data && data.received_cents > 0 && (
            <p className="mb-3 font-semibold text-ink">{t("getPaid.received", { amount: formatMoney(data.received_cents, locale) })}</p>
          )}
          {orders.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("getPaid.none")}</p>
          ) : (
            <ul aria-label={t("getPaid.listLabel")} className="divide-y divide-border" data-testid="jcc-orders">
              {orders.map((o) => (
                <li key={o.order_id} className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 py-2 text-sm">
                  <div className="min-w-0">
                    <p className="font-medium break-words text-ink">
                      {o.customer || t("getPaid.counter")}
                      <span className="text-muted-foreground"> · {o.invoice_number ?? o.order_number}</span>
                    </p>
                    {o.status === "paid" && o.paid_on && (
                      <p className="text-muted-foreground">
                        {t("getPaid.paidOn", {
                          method: t(`pay.method.${o.method ?? "card"}` as keyof Messages),
                          date: formatDate(o.paid_on, locale),
                        })}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-ink tabular-nums">{formatMoney(o.amount_cents, locale, { precise: true })}</span>
                    <span className={cn("rounded-full px-2 py-0.5 text-xs font-semibold", TONES[o.status])}>
                      {t(`getPaid.status.${o.status}` as keyof Messages)}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          )}
          {data?.gateway === "mock" && <p className="mt-3 text-xs text-muted-foreground">{t("getPaid.mockNote")}</p>}
        </div>

        {open && qr && (
          <figure id="counter-qr" className="rounded-lg border border-border bg-card p-4 lg:w-72">
            {/* Server-made SVG (segno), shown as an image so no markup is injected */}
            {/* eslint-disable-next-line @next/next/no-img-element -- a data: URI, nothing to optimise */}
            <img
              src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(qr.svg)}`}
              alt={t("getPaid.qrAlt")}
              width={224}
              height={224}
              className="mx-auto size-56 rounded-md bg-white"
            />
            <figcaption className="mt-3 text-sm">
              <span className="block font-semibold text-ink">{t("getPaid.qrTitle")}</span>
              <span className="mt-1 block text-muted-foreground">{t("getPaid.qrHint")}</span>
              <a
                href={qr.url}
                target="_blank"
                rel="noopener"
                className="mt-2 inline-flex items-center gap-1 font-semibold text-verdigris-deep underline-offset-4 hover:underline"
              >
                {t("getPaid.openLink")}
                <ExternalLink aria-hidden className="size-3.5" />
              </a>
            </figcaption>
          </figure>
        )}
      </div>
    </Section>
  );
}
