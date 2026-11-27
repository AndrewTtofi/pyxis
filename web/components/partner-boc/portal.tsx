"use client";

// Bank of Cyprus partner portal (demo): a credit officer's queue of Pyxis pre-approval
// applications. Dense and fast: a sortable-at-a-glance table on the left, the full application
// and the decision form on the right. Signs in with the partner key (sessionStorage only).
import { Download, LogOut, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useId, useMemo, useState } from "react";

import { formatDate, formatDateTime, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import {
  type Application,
  type DecisionIn,
  type Grade,
  PARTNER_KEY_STORAGE,
  type PartnerApplication,
  partnerApi,
} from "@/lib/loans-api";
import { cn } from "@/lib/utils";

const GRADE: Record<Grade, string> = {
  A: "bg-verdigris-deep text-white",
  B: "bg-verdigris text-white",
  C: "bg-carob text-ink",
  D: "bg-shortfall-soft text-shortfall ring-1 ring-shortfall",
  E: "bg-shortfall text-white",
};
const FILTERS = [
  { id: "open", status: "submitted,in_review" },
  { id: "decided", status: "decided" },
  { id: "accepted", status: "accepted" },
  { id: "all", status: "" },
] as const;
const input = "h-8 w-full rounded-md border border-border bg-white px-2 text-sm tabular-nums focus-visible:outline-2 focus-visible:outline-verdigris";
const btn =
  "inline-flex h-8 items-center justify-center gap-1.5 rounded-md px-3 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50";

function readKey(): string {
  try {
    return window.sessionStorage.getItem(PARTNER_KEY_STORAGE) ?? "";
  } catch {
    return "";
  }
}

export function BocPortal() {
  const { t, lang, setLang } = useI18n();
  const [key, setKey] = useState<string | null>(null);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- restore the tab's key once
    setKey(readKey());
  }, []);
  const signOut = () => {
    try {
      window.sessionStorage.removeItem(PARTNER_KEY_STORAGE);
    } catch {
      /* storage blocked */
    }
    setKey("");
  };

  return (
    <div className="flex min-h-full flex-1 flex-col bg-[#eef1f0] text-ink">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-2 bg-ink px-4 py-2.5 text-white sm:px-6">
        <span className="text-base font-semibold">{t("portal.title")}</span>
        <span className="rounded bg-carob px-2 py-0.5 text-xs font-bold text-ink">{t("portal.label")}</span>
        <span className="ml-auto flex items-center gap-2">
          <button
            type="button"
            onClick={() => setLang(lang === "el" ? "en" : "el")}
            className={cn(btn, "text-white hover:bg-white/10")}
            aria-label={t("lang.switchLabel")}
          >
            {t("lang.switch")}
          </button>
          {key && (
            <button type="button" onClick={signOut} className={cn(btn, "text-white hover:bg-white/10")}>
              <LogOut aria-hidden className="size-4" />
              {t("portal.signout")}
            </button>
          )}
        </span>
      </header>
      <main className="flex-1">{key === null ? null : key ? <Queue partnerKey={key} onUnauthorised={signOut} /> : <SignIn onKey={setKey} />}</main>
    </div>
  );
}

function SignIn({ onKey }: { onKey: (k: string) => void }) {
  const { t } = useI18n();
  const [value, setValue] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const id = useId();
  return (
    <form
      className="mx-auto mt-16 w-[min(24rem,calc(100vw-2rem))] rounded-lg bg-white p-6 ring-1 ring-border"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError("");
        try {
          await partnerApi.list(value.trim(), "submitted");
          try {
            window.sessionStorage.setItem(PARTNER_KEY_STORAGE, value.trim());
          } catch {
            /* storage blocked: the key lives in memory only */
          }
          onKey(value.trim());
        } catch {
          setError(t("portal.signin.bad"));
        } finally {
          setBusy(false);
        }
      }}
    >
      <h1 className="text-lg font-semibold">{t("portal.signin.title")}</h1>
      <label htmlFor={id} className="mt-4 block text-sm font-medium">
        {t("portal.signin.key")}
      </label>
      <input id={id} type="password" autoComplete="off" value={value} onChange={(e) => setValue(e.target.value)} className={cn(input, "mt-1 h-10")} />
      <p className="mt-2 text-xs text-muted-foreground">{t("portal.signin.hint")}</p>
      {error && (
        <p role="alert" className="mt-2 text-sm text-shortfall">
          {error}
        </p>
      )}
      <button type="submit" disabled={busy || !value.trim()} className={cn(btn, "mt-4 h-10 w-full bg-ink text-white hover:bg-verdigris-deep")}>
        {t("portal.signin.submit")}
      </button>
    </form>
  );
}

function Queue({ partnerKey, onUnauthorised }: { partnerKey: string; onUnauthorised: () => void }) {
  const { t, lang, locale } = useI18n();
  const [filter, setFilter] = useState<(typeof FILTERS)[number]["id"]>("open");
  const [apps, setApps] = useState<Application[] | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const status = FILTERS.find((f) => f.id === filter)!.status;

  const load = useCallback(async () => {
    try {
      setApps((await partnerApi.list(partnerKey, status || undefined)).applications);
    } catch (e) {
      if ((e as { status?: number }).status === 401 || (e as { status?: number }).status === 403) onUnauthorised();
    }
  }, [partnerKey, status, onUnauthorised]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- load the queue, then poll it
    void load();
    const timer = setInterval(() => void load(), 5000);
    return () => clearInterval(timer);
  }, [load]);

  return (
    <div className="grid gap-4 p-4 sm:p-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,34rem)]">
      <section aria-labelledby="queue-title" className="min-w-0 rounded-lg bg-white ring-1 ring-border">
        <div className="flex flex-wrap items-center gap-2 border-b border-border px-3 py-2">
          <h1 id="queue-title" className="sr-only">
            {t("portal.title")}
          </h1>
          <div role="group" aria-label={t("portal.filter.label")} className="flex rounded-md bg-[#eef1f0] p-0.5">
            {FILTERS.map((f) => (
              <button
                key={f.id}
                type="button"
                aria-pressed={filter === f.id}
                onClick={() => setFilter(f.id)}
                className={cn(btn, "h-7", filter === f.id ? "bg-white text-ink shadow-sm" : "text-muted-foreground hover:text-ink")}
              >
                {t(`portal.filter.${f.id}`)}
              </button>
            ))}
          </div>
          <button type="button" onClick={() => void load()} className={cn(btn, "ml-auto h-7 text-muted-foreground hover:bg-[#eef1f0] hover:text-ink")}>
            <RefreshCw aria-hidden className="size-3.5" />
            {t("portal.refresh")}
          </button>
        </div>
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-labelledby="queue-title">
          <table className="w-full text-sm tabular-nums">
            <thead className="text-left text-xs text-muted-foreground">
              <tr className="border-b border-border">
                {(["ref", "customer", "purpose", "amount", "term", "grade", "status", "received"] as const).map((c) => (
                  <th key={c} scope="col" className={cn("px-3 py-2 font-semibold whitespace-nowrap", c === "amount" && "text-right")}>
                    {t(`portal.col.${c}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {apps?.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-3 py-6 text-center text-muted-foreground">
                    {t("portal.empty")}
                  </td>
                </tr>
              )}
              {apps?.map((a) => (
                <tr key={a.id} className={cn("border-b border-border/70 last:border-0 hover:bg-[#f6f8f7]", selected === a.id && "bg-verdigris/10 hover:bg-verdigris/10")}>
                  <td className="px-3 py-1.5 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => setSelected(a.id)}
                      aria-current={selected === a.id ? "true" : undefined}
                      className="font-semibold text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-verdigris"
                    >
                      {a.ref}
                    </button>
                  </td>
                  <td className="px-3 py-1.5">{t(`portal.type.${a.workspace}`)}</td>
                  <td className="max-w-48 truncate px-3 py-1.5">{a.purpose}</td>
                  <td className="px-3 py-1.5 text-right">{formatMoney(a.amount_cents, locale)}</td>
                  <td className="px-3 py-1.5">{a.option.term_months}m</td>
                  <td className="px-3 py-1.5">
                    <span className={cn("inline-flex size-6 items-center justify-center rounded text-xs font-bold", GRADE[a.risk_grade])}>{a.risk_grade}</span>
                  </td>
                  <td className="px-3 py-1.5 whitespace-nowrap">
                    {t(`portal.st.${a.status}`)}
                    {a.decision && <span className="text-muted-foreground"> · {lang === "el" ? decisionWord(a.decision.decision, "el") : decisionWord(a.decision.decision, "en")}</span>}
                  </td>
                  <td className="px-3 py-1.5 whitespace-nowrap text-muted-foreground">{formatDateTime(a.submitted_at, locale)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section aria-label={t("portal.d.request")} className="min-w-0">
        {selected ? (
          <Detail key={selected} id={selected} partnerKey={partnerKey} onDecided={load} />
        ) : (
          <p className="rounded-lg bg-white p-6 text-sm text-muted-foreground ring-1 ring-border">{t("portal.select")}</p>
        )}
      </section>
    </div>
  );
}

function decisionWord(d: string, lang: "en" | "el") {
  const w: Record<string, [string, string]> = {
    preapproved: ["pre-approved", "προέγκριση"],
    conditional: ["conditional", "υπό όρους"],
    declined: ["declined", "απόρριψη"],
  };
  return (w[d] ?? [d, d])[lang === "el" ? 1 : 0];
}

function Detail({ id, partnerKey, onDecided }: { id: number; partnerKey: string; onDecided: () => void }) {
  const { t, lang, locale } = useI18n();
  const el = lang === "el";
  const [app, setApp] = useState<PartnerApplication | null>(null);
  const [error, setError] = useState("");
  const money = (c: number) => formatMoney(c, locale);

  useEffect(() => {
    let live = true;
    partnerApi
      .get(partnerKey, id)
      .then((a) => {
        if (live) {
          setApp(a);
          onDecided(); // opening it moves it to "in review" in the queue
        }
      })
      .catch((e: Error) => live && setError(e.message));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- load once per application
  }, [id, partnerKey]);

  if (error) return <p className="rounded-lg bg-white p-4 text-sm text-shortfall ring-1 ring-border">{error}</p>;
  if (!app) return <div className="h-96 animate-pulse rounded-lg bg-white ring-1 ring-border" />;
  const o = app.option;
  const d = app.decision;

  return (
    <article aria-labelledby="detail-title" className="space-y-3 rounded-lg bg-white p-4 text-sm ring-1 ring-border">
      <header className="flex items-start gap-3">
        <span className={cn("inline-flex size-10 shrink-0 items-center justify-center rounded text-xl font-bold", GRADE[app.risk.grade])}>{app.risk.grade}</span>
        <div className="min-w-0 flex-1">
          <h2 id="detail-title" className="text-base font-semibold">
            {app.ref} · {app.purpose} · {money(app.amount_cents)}
          </h2>
          <p className="text-muted-foreground">{el ? app.risk.headline_el : app.risk.headline_en}</p>
        </div>
        <button type="button" onClick={() => void partnerApi.pack(partnerKey, app)} className={cn(btn, "border border-border hover:bg-[#eef1f0]")}>
          <Download aria-hidden className="size-4" />
          {t("portal.d.pack")}
        </button>
      </header>

      <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 border-t border-border pt-3 sm:grid-cols-4">
        <Field label={t("portal.d.customer")} value={`${app.customer.name ?? ""} (${t(`portal.type.${app.workspace}`)})`} wide />
        <Field label={t("portal.d.consent")} value={t("portal.d.consentAt", { date: formatDateTime(app.consent.at, locale) })} wide />
        <Field label={t("portal.d.product")} value={el ? o.product_el : o.product_en} wide />
        <Field label={t("portal.d.monthly")} value={money(o.monthly_cents)} />
        <Field label={t("portal.d.apr")} value={`${(o.apr * 100).toFixed(1)}%`} />
        {Object.entries(app.customer)
          .filter(([k]) => k.endsWith("_cents"))
          .map(([k, v]) => (
            <Field key={k} label={k.replace(/_cents$/, "").replaceAll("_", " ")} value={money(Number(v))} />
          ))}
      </dl>

      <section aria-labelledby="risk-h" className="border-t border-border pt-3">
        <h3 id="risk-h" className="mb-1.5 text-xs font-semibold text-muted-foreground">
          {t("portal.d.risk")}
        </h3>
        <ul>
          {app.risk.factors.map((f) => (
            <li key={f.key} className="grid grid-cols-[minmax(0,1fr)_auto_auto] items-baseline gap-x-2 border-b border-border/60 py-1 last:border-0 sm:grid-cols-[11rem_7rem_4.5rem_minmax(0,1fr)]">
              <span className="font-medium">{el ? f.label_el : f.label_en}</span>
              <span className="whitespace-nowrap tabular-nums">{el ? f.value_el : f.value_en}</span>
              <span
                className={cn(
                  "justify-self-start rounded px-1.5 py-0.5 text-xs font-semibold",
                  f.status === "good" ? "bg-verdigris/15 text-verdigris-deep" : f.status === "ok" ? "bg-[#eef1f0]" : f.status === "weak" ? "bg-carob-soft text-carob-deep" : "bg-shortfall-soft text-shortfall",
                )}
              >
                {t(`loans.status.${f.status}`)}
              </span>
              <span className="col-span-3 text-muted-foreground sm:col-span-1">{el ? f.reason_el : f.reason_en}</span>
            </li>
          ))}
        </ul>
      </section>

      {app.projection.daily && app.projection.daily.length > 1 && <Spark points={app.projection.daily} />}

      <section aria-labelledby="proj-h" className="border-t border-border pt-3">
        <h3 id="proj-h" className="mb-1.5 text-xs font-semibold text-muted-foreground">
          {t("portal.d.projection")}
        </h3>
        <div className="max-h-48 overflow-auto" tabIndex={0} role="region" aria-labelledby="proj-h">
          <table className="w-full text-xs tabular-nums">
            <thead className="sticky top-0 bg-white text-muted-foreground">
              <tr>
                {(["month", "free", "repay", "net", "cum"] as const).map((c) => (
                  <th key={c} scope="col" className={cn("py-1 font-semibold", c === "month" ? "text-left" : "text-right")}>
                    {t(`portal.d.${c}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {app.projection.months.map((m) => (
                <tr key={m.month} className="border-t border-border/50">
                  <td className="py-0.5">{m.month}</td>
                  <td className="py-0.5 text-right">{money(m.free_cents)}</td>
                  <td className="py-0.5 text-right">{m.repayment_cents ? money(-m.repayment_cents) : "–"}</td>
                  <td className={cn("py-0.5 text-right", m.net_cents < 0 && "text-shortfall")}>{money(m.net_cents)}</td>
                  <td className={cn("py-0.5 text-right", m.cumulative_cents < 0 && "text-shortfall")}>{money(m.cumulative_cents)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {d ? (
        <section aria-labelledby="dec-h" className="rounded-md bg-[#eef1f0] p-3">
          <h3 id="dec-h" className="font-semibold">
            {t("portal.d.decision")}: {decisionWord(d.decision, lang)} {d.amount_cents ? `· ${money(d.amount_cents)} · ${d.term_months}m · ${(d.apr * 100).toFixed(2)}%` : ""}
          </h3>
          <p className="text-muted-foreground">
            {t("portal.d.decided", { by: d.auto ? t("portal.d.auto") : String(d.by ?? "") })}
            {d.expires_at ? ` · ${formatDate(d.expires_at, locale, "long")}` : ""}
          </p>
          {(el ? d.reason_el : d.reason) && <p className="mt-1">{el ? d.reason_el : d.reason}</p>}
        </section>
      ) : (
        <DecisionForm app={app} partnerKey={partnerKey} onDone={(a) => { setApp(a); onDecided(); }} />
      )}
    </article>
  );
}

function Field({ label, value, wide }: { label: string; value: string; wide?: boolean }) {
  return (
    <div className={cn("min-w-0", wide && "col-span-2")}>
      <dt className="text-xs text-muted-foreground first-letter:uppercase">{label}</dt>
      <dd className="truncate font-medium tabular-nums" title={value}>
        {value}
      </dd>
    </div>
  );
}

function Spark({ points }: { points: { date: string; without_cents: number; with_cents: number }[] }) {
  const { t, locale } = useI18n();
  const W = 480;
  const H = 72;
  const vals = points.flatMap((p) => [p.without_cents, p.with_cents, 0]);
  const lo = Math.min(...vals);
  const hi = Math.max(...vals);
  const x = (i: number) => (i / (points.length - 1)) * W;
  const y = (v: number) => H - ((v - lo) / (hi - lo || 1)) * H;
  const line = (k: "without_cents" | "with_cents") => points.map((p, i) => `${x(i).toFixed(1)},${y(p[k]).toFixed(1)}`).join(" ");
  const lowWith = Math.min(...points.map((p) => p.with_cents));
  return (
    <figure className="border-t border-border pt-3">
      <figcaption className="mb-1 flex flex-wrap items-center gap-x-3 text-xs text-muted-foreground">
        <span className="font-semibold">{t("portal.d.forecast")}</span>
        <span className="inline-flex items-center gap-1">
          <span aria-hidden className="h-0.5 w-3 bg-muted-foreground" />
          {t("portal.d.without")}
        </span>
        <span className="inline-flex items-center gap-1">
          <span aria-hidden className="h-0.5 w-3 bg-verdigris-deep" />
          {t("portal.d.with")} (min {formatMoney(lowWith, locale)})
        </span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} className="h-18 w-full" role="img" aria-label={t("portal.d.forecast")} preserveAspectRatio="none">
        <line x1={0} x2={W} y1={y(0)} y2={y(0)} stroke="var(--shortfall)" strokeDasharray="3 3" strokeWidth={1} />
        <polyline points={line("without_cents")} fill="none" stroke="var(--muted-foreground)" strokeWidth={1.5} />
        <polyline points={line("with_cents")} fill="none" stroke="var(--verdigris-deep)" strokeWidth={2} />
      </svg>
    </figure>
  );
}

function plusDays(iso: string, n: number) {
  const d = new Date(`${iso.slice(0, 10)}T12:00:00`);
  d.setDate(d.getDate() + n);
  return d.toISOString().slice(0, 10);
}

function DecisionForm({ app, partnerKey, onDone }: { app: PartnerApplication; partnerKey: string; onDone: (a: PartnerApplication) => void }) {
  const { t } = useI18n();
  const ids = useId();
  const today = useMemo(() => new Date().toISOString().slice(0, 10), []);
  const [form, setForm] = useState({
    decision: "preapproved" as DecisionIn["decision"],
    amount: String(app.amount_cents / 100),
    term: String(app.option.term_months),
    apr: (app.option.apr * 100).toFixed(2),
    expires: plusDays(today, 30),
    conditions: "",
    reason: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm((f) => ({ ...f, [k]: e.target.value }));

  return (
    <form
      aria-labelledby={`${ids}-h`}
      className="space-y-2 rounded-md bg-[#eef1f0] p-3"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError("");
        try {
          const a = await partnerApi.decide(partnerKey, app.id, {
            decision: form.decision,
            amount_cents: form.decision === "declined" ? 0 : Math.round(Number(form.amount.replace(",", ".")) * 100),
            term_months: Number(form.term),
            apr: Number(form.apr.replace(",", ".")) / 100,
            conditions: form.conditions.split("\n").map((c) => c.trim()).filter(Boolean),
            expires_at: form.expires,
            reason: form.reason,
          });
          onDone(a);
        } catch (err) {
          setError((err as Error).message);
        } finally {
          setBusy(false);
        }
      }}
    >
      <h3 id={`${ids}-h`} className="font-semibold">
        {t("portal.f.decision")}
      </h3>
      <div role="radiogroup" aria-labelledby={`${ids}-h`} className="flex flex-wrap gap-1">
        {(["preapproved", "conditional", "declined"] as const).map((d) => (
          <button
            key={d}
            type="button"
            role="radio"
            aria-checked={form.decision === d}
            onClick={() => setForm((f) => ({ ...f, decision: d }))}
            className={cn(
              btn,
              "border",
              form.decision === d
                ? d === "declined"
                  ? "border-shortfall bg-shortfall text-white"
                  : "border-verdigris-deep bg-verdigris-deep text-white"
                : "border-border bg-white text-ink hover:bg-[#f6f8f7]",
            )}
          >
            {t(`portal.f.${d}`)}
          </button>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <L id={`${ids}-a`} label={t("portal.f.amount")}>
          <input id={`${ids}-a`} className={input} inputMode="decimal" value={form.amount} onChange={set("amount")} disabled={form.decision === "declined"} />
        </L>
        <L id={`${ids}-t`} label={t("portal.f.term")}>
          <input id={`${ids}-t`} className={input} inputMode="numeric" value={form.term} onChange={set("term")} />
        </L>
        <L id={`${ids}-r`} label={t("portal.f.apr")}>
          <input id={`${ids}-r`} className={input} inputMode="decimal" value={form.apr} onChange={set("apr")} />
        </L>
        <L id={`${ids}-e`} label={t("portal.f.expires")}>
          <input id={`${ids}-e`} className={input} type="date" value={form.expires} onChange={set("expires")} />
        </L>
      </div>
      <L id={`${ids}-c`} label={t("portal.f.conditions")}>
        <textarea id={`${ids}-c`} className={cn(input, "h-14 py-1")} value={form.conditions} onChange={set("conditions")} />
      </L>
      <L id={`${ids}-why`} label={t("portal.f.reason")}>
        <input id={`${ids}-why`} className={input} value={form.reason} onChange={set("reason")} maxLength={500} />
      </L>
      {error && (
        <p role="alert" className="text-shortfall">
          {error}
        </p>
      )}
      <button type="submit" disabled={busy} className={cn(btn, "bg-ink text-white hover:bg-verdigris-deep")}>
        {busy ? t("portal.f.sending") : t("portal.f.submit")}
      </button>
    </form>
  );
}

function L({ id, label, children }: { id: string; label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-0.5 block text-xs text-muted-foreground">
        {label}
      </label>
      {children}
    </div>
  );
}
