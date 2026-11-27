"use client";

import { Check, Circle, Gavel, Star } from "lucide-react";
import { useEffect, useState } from "react";

import { btn, useMoney } from "@/components/personal/ui";
import { formatDateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { JINIUS, type JiniusTender, type TenderReply, type TendersResponse, jiniusApi } from "@/lib/jinius-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { JiniusMockBadge } from "./mock-badge";

const POLL_MS = 5_000;

/** J3: the Jinius tender behind a requested swap: sent → replies → Pyxis's pick → award. */
export function TenderTimeline({ savingId }: { savingId: string }) {
  const { data, refresh } = useApi<TendersResponse>(JINIUS.tenders);
  const tender = data?.items.find((t) => t.saving_id === savingId);
  const waiting = tender?.status === "open";

  // While the suppliers haven't replied, check again every few seconds.
  useEffect(() => {
    if (!waiting) return;
    const id = window.setInterval(() => void refresh(), POLL_MS);
    return () => window.clearInterval(id);
  }, [waiting, refresh]);

  if (!tender) return null;
  return <Tender tender={tender} onChanged={refresh} />;
}

function Tender({ tender, onChanged }: { tender: JiniusTender; onChanged: () => Promise<void> }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const el = lang === "el";
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirm, setConfirm] = useState(false);
  const cmp = tender.comparison;
  const winner = cmp.replies.find((r) => r.reply_id === cmp.winner_reply_id);

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await fn();
      await onChanged();
      setConfirm(false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mt-3 w-full min-w-0 rounded-xl border border-border bg-limestone/60 p-3 sm:p-4" data-testid="jinius-tender">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <p className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink">
          <Gavel aria-hidden className="size-4 shrink-0" />
          {t("jinius.tender.title", { id: tender.tender_id })}
        </p>
        <JiniusMockBadge />
      </div>

      <ol className="mt-3 grid gap-2 sm:grid-cols-4" aria-label={t("jinius.tender.title", { id: tender.tender_id })}>
        {tender.timeline.map((s) => (
          <li key={s.key} className="flex min-w-0 items-start gap-2 text-sm">
            {s.done ? (
              <Check aria-hidden className="mt-0.5 size-4 shrink-0 rounded-full bg-verdigris-deep p-0.5 text-white" />
            ) : (
              <Circle aria-hidden className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
            )}
            <span className="min-w-0">
              <span className={cn("block break-words", s.done ? "font-medium text-ink" : "text-muted-foreground")}>
                {el ? s.label_el : s.label}
              </span>
              {s.at && s.done && <span className="block text-xs text-muted-foreground">{formatDateTime(s.at, locale)}</span>}
            </span>
          </li>
        ))}
      </ol>

      {tender.status === "open" && (
        <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
          <p className="text-sm text-muted-foreground">{t("jinius.tender.waiting")}</p>
          <button type="button" className={btn.secondary} disabled={busy} onClick={() => void run(() => jiniusApi.simulate(tender.tender_id))}>
            {t("jinius.tender.simulate")}
          </button>
        </div>
      )}

      {cmp.replies.length > 0 && (
        <div className="mt-3">
          <p className="text-sm font-semibold text-ink">{t("jinius.tender.replies")}</p>
          <ul className="mt-1.5 grid gap-1.5">
            {cmp.replies.map((r) => (
              <ReplyRow key={r.reply_id} r={r} tender={tender} recommended={r.reply_id === cmp.winner_reply_id} />
            ))}
          </ul>
          {cmp.recommendation && <p className="mt-2 text-sm break-words text-ink">{el ? cmp.recommendation_el : cmp.recommendation}</p>}
        </div>
      )}

      {tender.status === "replies_in" && winner && (
        <div className="mt-3">
          {confirm ? (
            <div className="rounded-xl bg-card p-3">
              <p className="text-sm break-words text-ink">
                {t("jinius.tender.awardConfirm", {
                  supplier: winner.supplier,
                  price: money(winner.unit_price_cents, { precise: true }),
                  unit: el ? tender.unit_el : tender.unit,
                })}
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                <button type="button" className={btn.primary} disabled={busy} onClick={() => void run(() => jiniusApi.award(tender.tender_id, winner.reply_id))}>
                  <Check aria-hidden className="size-4" />
                  {t("jinius.tender.confirm")}
                </button>
                <button type="button" className={btn.ghost} onClick={() => setConfirm(false)}>
                  {t("jinius.tender.cancel")}
                </button>
              </div>
            </div>
          ) : (
            <button type="button" className={btn.primary} disabled={busy} onClick={() => setConfirm(true)}>
              {t("jinius.tender.award", { supplier: winner.supplier })}
            </button>
          )}
        </div>
      )}

      {error && (
        <p role="alert" className="mt-2 text-sm text-shortfall">
          {t("jinius.failed", { reason: error })}
        </p>
      )}
    </div>
  );
}

function ReplyRow({ r, tender, recommended }: { r: TenderReply; tender: JiniusTender; recommended: boolean }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const el = lang === "el";
  const awarded = tender.awarded_reply_id === r.reply_id;
  const reasons = (el ? r.reasons_el : r.reasons).filter((x) => x.includes(":") || /^(No |Χωρίς|Grade |Κατηγορία )/.test(x));
  return (
    <li
      className={cn(
        "flex min-w-0 flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5 rounded-lg bg-card px-3 py-2 text-sm",
        (recommended || awarded) && "ring-1 ring-verdigris",
      )}
    >
      <span className="min-w-0 font-medium break-words text-ink">
        {r.supplier}
        {(recommended || awarded) && (
          <span className="ml-2 inline-flex items-center gap-1 rounded-full bg-accent px-2 py-0.5 text-xs font-semibold text-verdigris-deep">
            <Star aria-hidden className="size-3" />
            {awarded ? t("jinius.tender.awardedTag") : t("jinius.tender.recommended")}
          </span>
        )}
      </span>
      <span className="flex flex-wrap items-baseline gap-x-3 text-ink tabular-nums">
        <span className="font-semibold">
          {money(r.unit_price_cents, { precise: true })}/{el ? tender.unit_el : tender.unit}
        </span>
        <span className="text-muted-foreground">
          {r.delivery_days === 1 ? t("jinius.tender.days1") : t("jinius.tender.days", { days: r.delivery_days.toLocaleString(locale) })}
        </span>
        <span className={r.same_quality ? "text-verdigris-deep" : "text-shortfall"}>
          {r.same_quality ? t("jinius.tender.same") : t("jinius.tender.notSame")}
        </span>
      </span>
      {!r.same_quality && reasons.length > 0 && <span className="w-full text-xs text-muted-foreground">{reasons.join(el ? " · " : "; ")}</span>}
    </li>
  );
}
