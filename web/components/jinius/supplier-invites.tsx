"use client";

import { Check, Mail, Send } from "lucide-react";
import { useState } from "react";

import { btn, useMoney } from "@/components/personal/ui";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { JINIUS, type JiniusSupplier, type SuppliersResponse, jiniusApi } from "@/lib/jinius-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { JiniusMockBadge } from "./mock-badge";

/** J2: the suppliers Maria pays who are not on Jinius, each with a ready-made invitation. */
export function JiniusSupplierInvites({ className }: { className?: string }) {
  const { t } = useI18n();
  const { data, refresh } = useApi<SuppliersResponse>(JINIUS.suppliers);
  const off = data?.items.filter((i) => i.status !== "on_jinius") ?? [];
  if (!data || off.length === 0) return null; // nothing to invite, or no Jinius account
  return (
    <section id="jinius-suppliers" aria-labelledby="jinius-suppliers-title" className={cn("min-w-0 scroll-mt-24", className)}>
      <div className="mb-3 flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 id="jinius-suppliers-title" className="text-lg font-semibold text-ink">
          {t("jinius.invite.title")}
        </h2>
        <JiniusMockBadge />
      </div>
      <p className="mb-3 text-sm text-muted-foreground">{t("jinius.invite.subtitle")}</p>
      <ul className="grid gap-3">
        {off.map((s) => (
          <InviteCard key={s.supplier_id} s={s} onChanged={refresh} />
        ))}
      </ul>
      {data.on_jinius > 0 && (
        <p className="mt-3 text-sm text-muted-foreground">
          {data.on_jinius === 1 ? t("jinius.invite.onJinius1") : t("jinius.invite.onJinius", { count: data.on_jinius })}
        </p>
      )}
    </section>
  );
}

function InviteCard({ s, onChanged }: { s: JiniusSupplier; onChanged: () => Promise<void> }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const el = lang === "el";
  const title = (el ? s.title_el : s.title) ?? s.name;
  const rationale = el ? s.rationale_el : s.rationale;
  const subject = el ? s.subject_el : s.subject;
  const message = el ? s.message_el : s.message;

  const act = async (what: "invite" | "dismiss") => {
    setBusy(true);
    setError("");
    try {
      await (what === "invite" ? jiniusApi.invite(s.supplier_id) : jiniusApi.dismiss(s.supplier_id));
      await onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <li className="min-w-0 rounded-2xl border border-border bg-card p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
        <h3 className="min-w-0 font-semibold break-words text-ink">{title}</h3>
        <span className="text-sm text-muted-foreground tabular-nums">{t("jinius.invite.openBills", { amount: money(s.open_cents) })}</span>
      </div>
      {rationale && <p className="mt-1 text-sm text-ink/80">{rationale}</p>}
      {message && (
        <details className="group mt-3 rounded-xl bg-limestone p-3">
          <summary className="flex min-h-11 cursor-pointer items-center gap-2 text-sm font-semibold text-verdigris-deep">
            <Mail aria-hidden className="size-4 shrink-0" />
            {t("jinius.invite.preview")}
          </summary>
          <div className="mt-2 space-y-1 text-sm text-ink">
            {s.email && <p className="text-muted-foreground">{t("jinius.invite.to", { email: s.email })}</p>}
            {subject && <p className="font-medium">{t("jinius.invite.subject", { subject })}</p>}
            <p className="whitespace-pre-line break-words">{message}</p>
          </div>
        </details>
      )}
      <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-border pt-3">
        {s.status === "invited" ? (
          <p role="status" className="inline-flex items-center gap-1.5 rounded-full bg-accent px-3 py-1 text-sm font-semibold text-verdigris-deep">
            <Check aria-hidden className="size-3.5" />
            {t("jinius.invite.invited", { date: s.invited_at ? formatDate(s.invited_at, locale) : "" })}
          </p>
        ) : (
          <>
            <button type="button" className={btn.primary} disabled={busy} onClick={() => void act("invite")}>
              <Send aria-hidden className="size-4" />
              {t("jinius.invite.send")}
            </button>
            {s.status === "proposed" ? (
              <button type="button" className={btn.ghost} disabled={busy} onClick={() => void act("dismiss")}>
                {t("jinius.invite.dismiss")}
              </button>
            ) : (
              <span className="text-sm text-muted-foreground">{t("jinius.invite.dismissed")}</span>
            )}
          </>
        )}
        {error && (
          <p role="alert" className="w-full text-sm text-shortfall">
            {t("jinius.failed", { reason: error })}
          </p>
        )}
      </div>
    </li>
  );
}
