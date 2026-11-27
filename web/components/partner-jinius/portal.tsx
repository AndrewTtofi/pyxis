"use client";

import { Check, CircleHelp, KeyRound, LogOut, RefreshCw, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { formatDate, formatDateTime, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import {
  type MarketplaceOrder,
  type OrderStatus,
  type PartnerOpportunity,
  type PartnerOpportunityDetail,
  type SnippetPoint,
  jiniusPartnerApi,
} from "@/lib/opportunities-api";
import { cn } from "@/lib/utils";

/*
 * Jinius partner portal (demo). For a Jinius operations person: a dense queue on the left, the
 * selected submission on the right, and the decision bar at the bottom of the detail. Its own
 * palette (Jinius indigo) so nobody mistakes it for the customer app.
 */
const KEY_STORAGE = "pyxis.partner.jinius.key";
const POLL_MS = 5000;

const STATUS_CHIP: Record<string, string> = {
  submitted: "bg-[#e8ebfa] text-[#2b3a9e]",
  in_review: "bg-[#fff1d6] text-[#7a4d00]",
  approved: "bg-[#dcf2e6] text-[#125c3a]",
  needs_info: "bg-[#fff1d6] text-[#7a4d00]",
  declined: "bg-[#fbe2df] text-[#9a1f17]",
  placed: "bg-[#e8ebfa] text-[#2b3a9e]",
  confirmed: "bg-[#e8ebfa] text-[#2b3a9e]",
  shipped: "bg-[#fff1d6] text-[#7a4d00]",
  delivered: "bg-[#dcf2e6] text-[#125c3a]",
  cancelled: "bg-[#fbe2df] text-[#9a1f17]",
};
const GRADE_CHIP: Record<string, string> = {
  A: "bg-[#17734a] text-white",
  B: "bg-[#3d8a5f] text-white",
  C: "bg-[#b07a12] text-white",
  D: "bg-[#c2410c] text-white",
  E: "bg-[#b3261e] text-white",
};
const NEXT: Record<OrderStatus, Exclude<OrderStatus, "placed">[]> = {
  placed: ["confirmed", "cancelled"],
  confirmed: ["shipped", "cancelled"],
  shipped: ["delivered"],
  delivered: [],
  cancelled: [],
};
const FILTERS = ["all", "submitted", "in_review", "approved", "needs_info", "declined"] as const;

function readKey(): string {
  try {
    return window.sessionStorage.getItem(KEY_STORAGE) ?? "";
  } catch {
    return "";
  }
}

export function JiniusPortal() {
  const { t, lang, setLang } = useI18n();
  const [key, setKey] = useState<string | null>(null);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- restore the tab's key once
    setKey(readKey());
  }, []);

  const signOut = () => {
    try {
      window.sessionStorage.removeItem(KEY_STORAGE);
    } catch {
      /* private mode */
    }
    setKey("");
  };

  return (
    <div className="min-h-screen bg-[#f4f5fa] text-[#1b2346]">
      <header className="border-b border-[#2a3466] bg-[#1b2346] text-white">
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2.5">
          <p className="text-[15px] font-semibold tracking-tight">{t("pj.title")}</p>
          <span className="rounded border border-white/40 px-1.5 py-0.5 text-xs font-medium text-white">{t("pj.demo")}</span>
          <div className="ml-auto flex items-center gap-2 text-sm">
            <button
              type="button"
              onClick={() => setLang(lang === "el" ? "en" : "el")}
              className="min-h-8 rounded px-2 font-medium text-white hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-white"
            >
              {t("lang.switch")}
            </button>
            {key && (
              <button
                type="button"
                onClick={signOut}
                className="inline-flex min-h-8 items-center gap-1.5 rounded px-2 font-medium text-white hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-white"
              >
                <LogOut aria-hidden className="size-4" />
                {t("pj.signOut")}
              </button>
            )}
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-[1400px] px-4 py-4">
        {key === null ? null : key ? <Console partnerKey={key} onBadKey={signOut} /> : <SignIn onKey={setKey} />}
      </main>
    </div>
  );
}

function SignIn({ onKey }: { onKey: (k: string) => void }) {
  const { t } = useI18n();
  const [value, setValue] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await jiniusPartnerApi.opportunities(value.trim());
      try {
        window.sessionStorage.setItem(KEY_STORAGE, value.trim());
      } catch {
        /* the key lives in memory only */
      }
      onKey(value.trim());
    } catch {
      setError(t("pj.badKey"));
    } finally {
      setBusy(false);
    }
  };
  return (
    <form onSubmit={submit} className="mx-auto mt-16 max-w-sm rounded-lg border border-[#dfe3ee] bg-white p-5">
      <h1 className="flex items-center gap-2 text-base font-semibold">
        <KeyRound aria-hidden className="size-4" />
        {t("pj.signIn")}
      </h1>
      <label htmlFor="pj-key" className="mt-4 block text-sm font-medium">
        {t("pj.key")}
      </label>
      <input
        id="pj-key"
        type="password"
        autoComplete="off"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        className="mt-1 h-10 w-full rounded border border-[#c9cfe0] px-3 text-sm focus-visible:outline-2 focus-visible:outline-[#3b4cca]"
      />
      <p className="mt-1 text-xs text-[#4a5379]">{t("pj.keyHint")}</p>
      {error && (
        <p role="alert" className="mt-2 text-sm text-[#b3261e]">
          {error}
        </p>
      )}
      <button
        type="submit"
        disabled={busy || !value.trim()}
        className="mt-4 h-10 w-full rounded bg-[#1b2346] text-sm font-semibold text-white hover:bg-[#2b3a9e] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#3b4cca] disabled:opacity-50"
      >
        {t("pj.enter")}
      </button>
    </form>
  );
}

function Console({ partnerKey, onBadKey }: { partnerKey: string; onBadKey: () => void }) {
  const { t, locale } = useI18n();
  const [tab, setTab] = useState<"opps" | "orders">("opps");
  const [opps, setOpps] = useState<PartnerOpportunity[]>([]);
  const [orders, setOrders] = useState<MarketplaceOrder[]>([]);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("all");
  const [selected, setSelected] = useState<number | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [o, m] = await Promise.all([jiniusPartnerApi.opportunities(partnerKey), jiniusPartnerApi.orders(partnerKey)]);
      setOpps(o.items);
      setOrders(m.items);
      setError("");
    } catch (e) {
      if ((e as { status?: number }).status === 401) onBadKey();
      else setError((e as Error).message);
    }
  }, [partnerKey, onBadKey]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- first load
    void load();
    const timer = window.setInterval(() => void load(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [load]);

  const shown = useMemo(() => (filter === "all" ? opps : opps.filter((o) => o.status === filter)), [opps, filter]);
  const count = (s: string) => opps.filter((o) => o.status === s).length;

  return (
    <>
      <div className="flex flex-wrap items-center gap-2 border-b border-[#dfe3ee]" role="tablist" aria-label={t("pj.title")}>
        {(["opps", "orders"] as const).map((k) => (
          <button
            key={k}
            type="button"
            role="tab"
            aria-selected={tab === k}
            onClick={() => setTab(k)}
            className={cn(
              "-mb-px min-h-10 border-b-2 px-3 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-[#3b4cca]",
              tab === k ? "border-[#1b2346] text-[#1b2346]" : "border-transparent text-[#4a5379] hover:text-[#1b2346]",
            )}
          >
            {k === "opps" ? t("pj.tabOpps") : t("pj.tabOrders")}{" "}
            <span className="tabular-nums text-[#4a5379]">{k === "opps" ? opps.length : orders.length}</span>
          </button>
        ))}
        <button
          type="button"
          onClick={() => void load()}
          className="ml-auto inline-flex min-h-8 items-center gap-1.5 rounded px-2 text-sm font-medium text-[#2b3a9e] hover:bg-[#e8ebfa] focus-visible:outline-2 focus-visible:outline-[#3b4cca]"
        >
          <RefreshCw aria-hidden className="size-3.5" />
          {t("pj.refresh")}
        </button>
      </div>
      {error && (
        <p role="alert" className="mt-2 text-sm text-[#b3261e]">
          {error}
        </p>
      )}

      {tab === "opps" ? (
        <div className="mt-3 grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
          <div className="min-w-0">
            <div className="mb-2 flex flex-wrap gap-1" role="group" aria-label={t("pj.col.status")}>
              {FILTERS.map((f) => (
                <button
                  key={f}
                  type="button"
                  aria-pressed={filter === f}
                  onClick={() => setFilter(f)}
                  className={cn(
                    "min-h-7 rounded border px-2 text-xs font-medium focus-visible:outline-2 focus-visible:outline-[#3b4cca]",
                    filter === f ? "border-[#1b2346] bg-[#1b2346] text-white" : "border-[#c9cfe0] bg-white text-[#1b2346] hover:bg-[#eef0f8]",
                  )}
                >
                  {f === "all" ? t("pj.filterAll") : t(`opps.status.${f}` as keyof Messages)} {f !== "all" && <span className="tabular-nums">{count(f)}</span>}
                </button>
              ))}
            </div>
            <div className="overflow-x-auto rounded-lg border border-[#dfe3ee] bg-white">
              <table className="w-full min-w-[36rem] border-collapse text-[13px]">
                <caption className="sr-only">{t("pj.tabOpps")}</caption>
                <thead className="bg-[#f0f2f8] text-left text-[#4a5379]">
                  <tr>
                    <th scope="col" className="px-2.5 py-2 font-medium">{t("pj.col.ref")}</th>
                    <th scope="col" className="px-2.5 py-2 font-medium">{t("pj.col.business")}</th>
                    <th scope="col" className="px-2.5 py-2 font-medium">{t("pj.col.buyer")}</th>
                    <th scope="col" className="px-2.5 py-2 text-right font-medium">{t("pj.col.value")}</th>
                    <th scope="col" className="px-2.5 py-2 font-medium">{t("pj.col.risk")}</th>
                    <th scope="col" className="px-2.5 py-2 font-medium">{t("pj.col.status")}</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.length === 0 && (
                    <tr>
                      <td colSpan={6} className="px-2.5 py-6 text-center text-[#4a5379]">
                        {t("pj.queueEmpty")}
                      </td>
                    </tr>
                  )}
                  {shown.map((o) => (
                    <tr
                      key={o.id}
                      aria-selected={selected === o.id}
                      className={cn("border-t border-[#eceef5] hover:bg-[#f6f7fc]", selected === o.id && "bg-[#e8ebfa] hover:bg-[#e8ebfa]")}
                    >
                      <td className="px-2.5 py-1.5 whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => setSelected(o.id)}
                          className="font-semibold text-[#2b3a9e] underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-[#3b4cca]"
                        >
                          {o.ref}
                        </button>
                        <span className="block text-[11px] text-[#4a5379]">{formatDateTime(o.submitted_at, locale)}</span>
                      </td>
                      <td className="px-2.5 py-1.5">{o.business}</td>
                      <td className="px-2.5 py-1.5">{o.buyer}</td>
                      <td className="px-2.5 py-1.5 text-right tabular-nums">{formatMoney(o.value_cents, locale)}</td>
                      <td className="px-2.5 py-1.5">
                        <span className={cn("inline-block min-w-5 rounded px-1 text-center text-xs font-bold", GRADE_CHIP[o.risk_grade])}>{o.risk_grade}</span>
                      </td>
                      <td className="px-2.5 py-1.5">
                        <span className={cn("rounded px-1.5 py-0.5 text-xs font-medium whitespace-nowrap", STATUS_CHIP[o.status])}>
                          {t(`opps.status.${o.status}` as keyof Messages)}
                        </span>
                        {o.owner_confirmed && <Check aria-label={t("pj.ownerConfirmed")} className="ml-1 inline size-3.5 text-[#17734a]" />}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <div className="min-w-0">
            {selected === null ? (
              <p className="rounded-lg border border-dashed border-[#c9cfe0] p-6 text-sm text-[#4a5379]">{t("pj.selectOne")}</p>
            ) : (
              <Detail key={selected} partnerKey={partnerKey} id={selected} onChanged={load} />
            )}
          </div>
        </div>
      ) : (
        <Orders partnerKey={partnerKey} orders={orders} onChanged={load} />
      )}
    </>
  );
}

function Detail({ partnerKey, id, onChanged }: { partnerKey: string; id: number; onChanged: () => Promise<void> }) {
  const { t, lang, locale } = useI18n();
  const el = lang === "el";
  const [d, setD] = useState<PartnerOpportunityDetail | null>(null);
  const [error, setError] = useState("");
  const [reason, setReason] = useState("");
  const [days, setDays] = useState("");
  const [limit, setLimit] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let live = true;
    jiniusPartnerApi.opportunity(partnerKey, id).then(
      (x) => {
        if (!live) return;
        setD(x);
        const asked = x.submission.opportunity.requested_terms;
        setDays(asked.payment_days !== undefined ? String(asked.payment_days) : "");
        setLimit(asked.credit_limit_cents ? String(asked.credit_limit_cents / 100) : "");
        void onChanged();
      },
      (e) => live && setError((e as Error).message),
    );
    return () => {
      live = false;
    };
  }, [partnerKey, id, onChanged]);

  if (error) return <p role="alert" className="text-sm text-[#b3261e]">{error}</p>;
  if (!d) return <div className="h-96 animate-pulse rounded-lg bg-[#e6e9f2]" />;

  const s = d.submission;
  const o = s.opportunity;
  const inv = s.verified.invoice_history;
  const dr = s.verified.delivery_record;
  const fc = s.forecast;
  const money = (c: number) => formatMoney(c, locale);
  const open = d.status === "submitted" || d.status === "in_review" || d.status === "needs_info";

  const decide = async (decision: "approved" | "needs_info" | "declined") => {
    setBusy(true);
    setError("");
    try {
      const terms: { payment_days?: number; credit_limit_cents?: number } = {};
      if (decision === "approved") {
        if (days.trim() !== "") terms.payment_days = Math.max(0, Math.min(120, Math.round(Number(days))));
        if (limit.trim() !== "") terms.credit_limit_cents = Math.round(Number(limit) * 100);
      }
      setD(await jiniusPartnerApi.assess(partnerKey, id, { decision, reason: reason.trim(), ...(decision === "approved" ? { terms } : {}) }));
      await onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <article className="rounded-lg border border-[#dfe3ee] bg-white" aria-labelledby="pj-detail-title" data-testid="pj-detail">
      <header className="flex flex-wrap items-start gap-x-3 gap-y-1 border-b border-[#eceef5] px-4 py-3">
        <div className="min-w-0 flex-1">
          <p className="text-xs text-[#4a5379]">
            {d.ref} · {o.channel} · {d.review === "auto" ? t("pj.auto") : t("pj.manual")}
          </p>
          <h2 id="pj-detail-title" className="text-[15px] font-semibold">
            {el ? o.title_el : o.title}
          </h2>
        </div>
        <span className={cn("rounded px-1.5 py-0.5 text-xs font-medium", STATUS_CHIP[d.status])}>{t(`opps.status.${d.status}` as keyof Messages)}</span>
        <span className={cn("rounded px-1.5 text-sm font-bold", GRADE_CHIP[s.risk.grade])} aria-label={t("opps.risk", { grade: s.risk.grade })}>
          {s.risk.grade}
        </span>
      </header>

      <div className="grid gap-4 px-4 py-3 text-[13px]">
        <section aria-labelledby="pj-order">
          <h3 id="pj-order" className="mb-1 text-xs font-semibold text-[#4a5379]">{t("pj.order")}</h3>
          <p>{el ? o.summary_el : o.summary}</p>
          <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 sm:grid-cols-4">
            <Pair k={t("pj.col.business")} v={`${s.business.name}, ${s.business.city}`} />
            <Pair k={t("pj.col.buyer")} v={`${o.buyer.name}${o.buyer.type === "public" ? ` (${t("opps.buyerPublic")})` : ""}`} />
            <Pair k={t("opps.value")} v={money(o.value_cents)} />
            <Pair k={t("opps.margin")} v={`${money(o.margin_cents)} (${o.margin_pct.toLocaleString(locale)}%)`} />
          </dl>
          <table className="mt-2 w-full text-[12px]">
            <caption className="sr-only">{t("pj.order")}</caption>
            <tbody>
              {o.deliveries.map((x, i) => (
                <tr key={i} className="border-t border-[#f0f2f8]">
                  <td className="py-0.5 pr-2 whitespace-nowrap tabular-nums">{formatDate(x.date, locale)}</td>
                  <td className="py-0.5 pr-2">{el ? x.label_el : x.label}</td>
                  <td className="py-0.5 text-right tabular-nums">{money(x.value_cents)}</td>
                  <td className="py-0.5 pl-2 text-right whitespace-nowrap text-[#4a5379]">+{x.pay_after_days}d</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section aria-labelledby="pj-verified">
          <h3 id="pj-verified" className="mb-1 text-xs font-semibold text-[#4a5379]">{t("pj.verified")}</h3>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-1 sm:grid-cols-3">
            <Pair k={t("pj.invoices")} v={`${inv.invoices} · ${money(inv.invoiced_cents)}`} />
            <Pair k={t("pj.onTime")} v={inv.paid_on_time_pct === null ? "-" : `${inv.paid_on_time_pct}%`} />
            <Pair k={t("pj.avgDays")} v={inv.avg_days_to_pay === null ? "-" : String(inv.avg_days_to_pay)} />
            <Pair k={t("pj.overdue")} v={String(inv.overdue)} />
            <Pair k={t("pj.deliveries")} v={`${dr.marketplace_orders_90d} · ${money(dr.marketplace_cents_90d)}`} />
            <Pair k={t("pj.disputes")} v={String(dr.disputes)} />
          </dl>
        </section>

        <section aria-labelledby="pj-forecast">
          <h3 id="pj-forecast" className="mb-1 text-xs font-semibold text-[#4a5379]">{t("pj.forecast")}</h3>
          <Spark points={fc.snippet} />
          <p className="mt-1">{t("pj.lowest", { with: money(fc.lowest_with_cents), without: money(fc.lowest_without_cents) })}</p>
          {fc.needs_financing && <p className="text-[#7a4d00]">{t("pj.financing", { amount: money(fc.financing_cents) })}</p>}
          <p>
            {t("pj.capacity")}: {s.capacity.hours_needed_week} / {s.capacity.spare_hours_week} h
          </p>
        </section>

        <section aria-labelledby="pj-risk">
          <h3 id="pj-risk" className="mb-1 text-xs font-semibold text-[#4a5379]">{t("opps.riskTitle", { grade: s.risk.grade })}</h3>
          <ul className="grid gap-0.5">
            {s.risk.factors.map((f) => (
              <li key={f.key} className="flex gap-2">
                <span aria-hidden className={cn("mt-1.5 size-1.5 shrink-0 rounded-full", f.tone === "good" ? "bg-[#17734a]" : f.tone === "watch" ? "bg-[#b07a12]" : "bg-[#b3261e]")} />
                {el ? f.text_el : f.text}
              </li>
            ))}
          </ul>
          <p className="mt-2 text-[12px] text-[#4a5379]">{t("pj.consent", { date: formatDateTime(s.consent.at, locale), items: (s.consent.shared_labels?.map((x) => (el ? x.label_el : x.label)) ?? s.consent.shared).join("; ") })}</p>
        </section>
      </div>

      <footer className="border-t border-[#dfe3ee] bg-[#f6f7fc] px-4 py-3">
        {d.assessment && (
          <p className="mb-2 text-[13px]" role="status">
            {t("pj.decided", {
              decision: t(`opps.status.${d.assessment.decision}` as keyof Messages),
              by: d.assessment.by === "auto" ? t("pj.auto") : t("opps.by.portal"),
              date: formatDateTime(d.assessment.at, locale),
            })}
            {d.assessment.reason ? ` · ${d.assessment.reason}` : ""}
            {d.owner_confirmed && ` · ${t("pj.ownerConfirmed")}`}
          </p>
        )}
        {open && (
          <fieldset disabled={busy} className="grid gap-2">
            <legend className="mb-1 text-xs font-semibold text-[#4a5379]">{t("pj.decide")}</legend>
            <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_7rem_8rem]">
              <label className="text-xs font-medium">
                {t("pj.reason")}
                <input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} className="mt-0.5 h-9 w-full rounded border border-[#c9cfe0] bg-white px-2 text-[13px] font-normal focus-visible:outline-2 focus-visible:outline-[#3b4cca]" />
              </label>
              <label className="text-xs font-medium">
                {t("pj.paymentDays")}
                <input inputMode="numeric" value={days} onChange={(e) => setDays(e.target.value.replace(/\D/g, ""))} className="mt-0.5 h-9 w-full rounded border border-[#c9cfe0] bg-white px-2 text-[13px] font-normal tabular-nums focus-visible:outline-2 focus-visible:outline-[#3b4cca]" />
              </label>
              <label className="text-xs font-medium">
                {t("pj.creditLimit")}
                <input inputMode="decimal" value={limit} onChange={(e) => setLimit(e.target.value.replace(/[^\d.]/g, ""))} className="mt-0.5 h-9 w-full rounded border border-[#c9cfe0] bg-white px-2 text-[13px] font-normal tabular-nums focus-visible:outline-2 focus-visible:outline-[#3b4cca]" />
              </label>
            </div>
            <div className="flex flex-wrap gap-2">
              <button type="button" onClick={() => void decide("approved")} className="inline-flex h-9 items-center gap-1.5 rounded bg-[#17734a] px-3 text-sm font-semibold text-white hover:bg-[#125c3a] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#3b4cca]">
                <Check aria-hidden className="size-4" />
                {t("pj.approve")}
              </button>
              <button type="button" onClick={() => void decide("needs_info")} className="inline-flex h-9 items-center gap-1.5 rounded border border-[#b07a12] bg-white px-3 text-sm font-semibold text-[#7a4d00] hover:bg-[#fff6e5] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#3b4cca]">
                <CircleHelp aria-hidden className="size-4" />
                {t("pj.needsInfo")}
              </button>
              <button type="button" onClick={() => void decide("declined")} className="inline-flex h-9 items-center gap-1.5 rounded border border-[#b3261e] bg-white px-3 text-sm font-semibold text-[#9a1f17] hover:bg-[#fdeceb] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#3b4cca]">
                <X aria-hidden className="size-4" />
                {t("pj.decline")}
              </button>
            </div>
          </fieldset>
        )}
        {error && (
          <p role="alert" className="mt-2 text-sm text-[#b3261e]">
            {error}
          </p>
        )}
      </footer>
    </article>
  );
}

function Pair({ k, v }: { k: string; v: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] text-[#4a5379]">{k}</dt>
      <dd className="font-medium break-words tabular-nums">{v}</dd>
    </div>
  );
}

/** The forecast with and without the order: two lines, zero marked. */
function Spark({ points }: { points: SnippetPoint[] }) {
  const { t, locale } = useI18n();
  if (points.length < 2) return null;
  const W = 520;
  const H = 96;
  const vals = points.flatMap((p) => [p.with_cents, p.without_cents, 0]);
  const lo = Math.min(...vals);
  const hi = Math.max(...vals);
  const x = (i: number) => (i / (points.length - 1)) * W;
  const y = (v: number) => H - 4 - ((v - lo) / (hi - lo || 1)) * (H - 8);
  const line = (k: "with_cents" | "without_cents") => points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p[k]).toFixed(1)}`).join(" ");
  const lowest = points.reduce((m, p) => Math.min(m, p.with_cents), Infinity);
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} className="h-24 w-full" role="img" aria-label={t("pj.lowest", { with: formatMoney(lowest, locale), without: "" })}>
        <line x1="0" x2={W} y1={y(0)} y2={y(0)} stroke="#b3261e" strokeDasharray="3 3" strokeWidth="1" />
        <path d={line("without_cents")} fill="none" stroke="#9aa3c4" strokeWidth="1.5" />
        <path d={line("with_cents")} fill="none" stroke="#2b3a9e" strokeWidth="2" />
      </svg>
      <figcaption className="flex gap-4 text-[11px] text-[#4a5379]">
        <span className="inline-flex items-center gap-1">
          <span aria-hidden className="inline-block h-0.5 w-4 bg-[#2b3a9e]" />
          {t("pj.withOrder")}
        </span>
        <span className="inline-flex items-center gap-1">
          <span aria-hidden className="inline-block h-0.5 w-4 bg-[#9aa3c4]" />
          {t("pj.withoutOrder")}
        </span>
        <span>
          {formatDate(points[0].date, locale)} – {formatDate(points[points.length - 1].date, locale)}
        </span>
      </figcaption>
    </figure>
  );
}

function Orders({ partnerKey, orders, onChanged }: { partnerKey: string; orders: MarketplaceOrder[]; onChanged: () => Promise<void> }) {
  const { t, lang, locale } = useI18n();
  const el = lang === "el";
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState("");
  const move = async (o: MarketplaceOrder, status: Exclude<OrderStatus, "placed">) => {
    setBusy(o.id);
    setError("");
    try {
      await jiniusPartnerApi.orderStatus(partnerKey, o.id, status);
      await onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  };
  return (
    <div className="mt-3">
      {error && (
        <p role="alert" className="mb-2 text-sm text-[#b3261e]">
          {error}
        </p>
      )}
      <div className="overflow-x-auto rounded-lg border border-[#dfe3ee] bg-white">
        <table className="w-full min-w-[48rem] border-collapse text-[13px]" data-testid="pj-orders">
          <caption className="sr-only">{t("pj.tabOrders")}</caption>
          <thead className="bg-[#f0f2f8] text-left text-[#4a5379]">
            <tr>
              <th scope="col" className="px-2.5 py-2 font-medium">{t("pj.col.ref")}</th>
              <th scope="col" className="px-2.5 py-2 font-medium">{t("pj.col.item")}</th>
              <th scope="col" className="px-2.5 py-2 font-medium">{t("pj.col.merchant")}</th>
              <th scope="col" className="px-2.5 py-2 text-right font-medium">{t("pj.col.value")}</th>
              <th scope="col" className="px-2.5 py-2 font-medium">{t("pj.col.paid")}</th>
              <th scope="col" className="px-2.5 py-2 font-medium">{t("pj.col.delivery")}</th>
              <th scope="col" className="px-2.5 py-2 font-medium">{t("pj.col.status")}</th>
              <th scope="col" className="px-2.5 py-2 font-medium"><span className="sr-only">{t("pj.decide")}</span></th>
            </tr>
          </thead>
          <tbody>
            {orders.length === 0 && (
              <tr>
                <td colSpan={8} className="px-2.5 py-6 text-center text-[#4a5379]">
                  {t("pj.queueEmpty")}
                </td>
              </tr>
            )}
            {orders.map((o) => (
              <tr key={o.id} className="border-t border-[#eceef5]">
                <td className="px-2.5 py-1.5 font-semibold whitespace-nowrap">
                  {o.ref}
                  <span className="block text-[11px] font-normal text-[#4a5379]">{formatDateTime(o.placed_at, locale)}</span>
                </td>
                <td className="px-2.5 py-1.5">{el ? o.listing.title_el : o.listing.title}</td>
                <td className="px-2.5 py-1.5">{o.listing.merchant}</td>
                <td className="px-2.5 py-1.5 text-right tabular-nums">{formatMoney(o.amount_cents, locale)}</td>
                <td className="px-2.5 py-1.5">
                  {o.merchant_payment?.by === "boc" ? (
                    <span className="font-semibold text-[#1d6b4f]" data-testid={`paid-boc-${o.ref}`}>
                      {el ? o.merchant_payment.label_el : o.merchant_payment.label_en}
                      {o.pay_with === "instalments" && o.instalments ? ` · ${o.instalments.count}×` : ""}
                    </span>
                  ) : o.pay_with === "cash" ? (
                    t("market.paidCash")
                  ) : (
                    t("market.paidLoan", { ref: o.application_id ?? "" })
                  )}
                </td>
                <td className="px-2.5 py-1.5 whitespace-nowrap tabular-nums">{formatDate(o.delivery_by, locale)}</td>
                <td className="px-2.5 py-1.5">
                  <span className={cn("rounded px-1.5 py-0.5 text-xs font-medium whitespace-nowrap", STATUS_CHIP[o.status])}>{t(`market.order.${o.status}` as keyof Messages)}</span>
                </td>
                <td className="px-2.5 py-1.5">
                  <div className="flex flex-wrap gap-1">
                    {NEXT[o.status].map((n) => (
                      <button
                        key={n}
                        type="button"
                        disabled={busy === o.id}
                        onClick={() => void move(o, n)}
                        className={cn(
                          "min-h-7 rounded border px-2 text-xs font-semibold whitespace-nowrap focus-visible:outline-2 focus-visible:outline-[#3b4cca] disabled:opacity-50",
                          n === "cancelled" ? "border-[#b3261e] text-[#9a1f17] hover:bg-[#fdeceb]" : "border-[#2b3a9e] text-[#2b3a9e] hover:bg-[#e8ebfa]",
                        )}
                      >
                        {t(`pj.next.${n}` as keyof Messages)}
                      </button>
                    ))}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
