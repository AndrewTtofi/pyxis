"use client";

import { Check, Plus, ShieldCheck, Trash2 } from "lucide-react";
import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { GoalStandingOrder } from "@/components/banking/goal-standing-order";
import { pick, type Goal, type Savings, type Suggestion } from "@/lib/personal-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { Meter, Panel, btn, input, useMoney } from "./ui";

function SafetyNet({ ef }: { ef: Savings["emergency_fund"] }) {
  const { t } = useI18n();
  const money = useMoney();
  const done = ef.current_cents >= ef.target_cents;
  return (
    <Panel>
      <div className="flex items-start gap-3">
        <span aria-hidden className="grid size-9 shrink-0 place-items-center rounded-xl bg-ink text-sea">
          <ShieldCheck className="size-4.5" strokeWidth={1.8} />
        </span>
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-ink">{t("p.ef.title")}</h2>
          <p className="mt-0.5 text-sm text-muted-foreground">{t("p.ef.body", { months: ef.target_months })}</p>
        </div>
      </div>
      <p className="mt-5 text-3xl font-semibold tracking-tight text-ink tabular-nums">
        {t("p.ef.covered", { months: ef.months_covered.toLocaleString(undefined, { maximumFractionDigits: 1 }) })}
      </p>
      <Meter
        className="mt-3 h-3"
        value={ef.current_cents}
        max={ef.target_cents}
        tone={done ? "good" : ef.months_covered >= ef.target_months / 2 ? "warn" : "bad"}
        label={t("p.ef.title")}
      />
      <p className="mt-2 text-sm text-muted-foreground">
        {done ? t("p.ef.done") : t("p.ef.of", { current: money(ef.current_cents), target: money(ef.target_cents) })}
      </p>
    </Panel>
  );
}

function SuggestionCard({
  s,
  busy,
  onDecide,
}: {
  s: Suggestion;
  busy: boolean;
  onDecide: (id: string, decision: "approve" | "dismiss") => void;
}) {
  const { t, lang } = useI18n();
  const money = useMoney();
  const decided = s.status !== "proposed";
  return (
    <li
      className={cn(
        "rounded-2xl border p-4 sm:p-5",
        s.status === "approved" ? "border-verdigris/30 bg-accent" : "border-border bg-card",
        s.status === "dismissed" && "opacity-70",
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
        <h3 className="min-w-0 flex-1 basis-52 text-sm font-semibold break-words text-ink">{pick(s, "title", lang)}</h3>
        {s.yearly_saving_cents > 0 && (
          <span className="shrink-0 rounded-full bg-accent px-2.5 py-0.5 text-xs font-semibold text-verdigris-deep">
            {t("p.sugg.perYear", { amount: money(s.yearly_saving_cents) })}
          </span>
        )}
      </div>
      <p className="mt-1.5 text-sm text-muted-foreground">{pick(s, "body", lang)}</p>
      <div className="mt-4 flex flex-wrap items-center gap-2">
        {decided ? (
          <span
            role="status"
            className={cn(
              "inline-flex items-center gap-1.5 text-sm font-semibold",
              s.status === "approved" ? "text-verdigris-deep" : "text-muted-foreground",
            )}
          >
            {s.status === "approved" && <Check aria-hidden className="size-4" />}
            {t(s.status === "approved" ? "p.sugg.approved" : "p.sugg.dismissed")}
          </span>
        ) : (
          <>
            <button type="button" className={btn.primary} disabled={busy} onClick={() => onDecide(s.id, "approve")}>
              {pick(s, "action_label", lang)}
            </button>
            <button type="button" className={btn.ghost} disabled={busy} onClick={() => onDecide(s.id, "dismiss")}>
              {t("p.sugg.dismiss")}
            </button>
          </>
        )}
      </div>
    </li>
  );
}

function GoalItem({ goal, onChange, onError }: { goal: Goal; onChange: () => Promise<void>; onError: (e: Error) => void }) {
  const { t, locale } = useI18n();
  const money = useMoney();
  const [open, setOpen] = useState(false);
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const pct = goal.target_cents > 0 ? Math.round((goal.saved_cents / goal.target_cents) * 100) : 0;

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try {
      await fn();
      await onChange();
      setOpen(false);
      setAmount("");
    } catch (e) {
      onError(e as Error);
    }
    setBusy(false);
  };

  return (
    <li className="rounded-2xl border border-border p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="truncate text-sm font-semibold text-ink">{goal.name}</h3>
          <p className="text-xs text-muted-foreground">{t("p.goals.by", { date: formatDate(goal.target_date, locale, "long") })}</p>
        </div>
        <span
          className={cn(
            "shrink-0 rounded-full px-2.5 py-0.5 text-xs font-semibold",
            goal.on_track ? "bg-accent text-verdigris-deep" : "bg-carob-soft text-carob-deep",
          )}
        >
          {t(goal.on_track ? "p.goals.onTrack" : "p.goals.behind")}
        </span>
      </div>
      <div className="mt-3 flex items-baseline justify-between gap-3">
        <span className="text-lg font-semibold text-ink tabular-nums">{pct}%</span>
        <span className="text-xs text-muted-foreground tabular-nums">
          {t("p.goals.progress", { saved: money(goal.saved_cents), target: money(goal.target_cents) })}
        </span>
      </div>
      <Meter className="mt-1.5" value={goal.saved_cents} max={goal.target_cents} tone={goal.on_track ? "good" : "warn"} label={goal.name} />
      {goal.monthly_needed_cents > 0 && (
        <p className="mt-2 text-xs text-muted-foreground">{t("p.goals.monthly", { amount: money(goal.monthly_needed_cents) })}</p>
      )}
      <GoalStandingOrder goal={goal} onDone={() => void onChange()} />
      {open ? (
        <form
          className="mt-3 flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            const cents = Math.round(Number(amount) * 100);
            if (cents > 0) void run(() => api.post(`/personal/goals/${goal.id}/contribute`, { amount_cents: cents }));
          }}
        >
          <label className="min-w-0 flex-1 text-xs font-medium text-ink">
            {t("p.goals.amount")}
            <input
              className={cn(input, "mt-1")}
              inputMode="decimal"
              type="number"
              min="1"
              step="1"
              required
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
          </label>
          <button type="submit" className={btn.primary} disabled={busy}>
            {t("p.goals.addNow")}
          </button>
          <button type="button" className={btn.ghost} onClick={() => setOpen(false)}>
            {t("p.goals.cancel")}
          </button>
        </form>
      ) : (
        <div className="mt-3 flex items-center justify-between gap-2">
          <button type="button" className={btn.secondary} onClick={() => setOpen(true)}>
            <Plus aria-hidden className="size-4" />
            {t("p.goals.contribute")}
          </button>
          <button
            type="button"
            className={cn(btn.ghost, "px-2")}
            disabled={busy}
            aria-label={`${t("p.goals.remove")}: ${goal.name}`}
            title={t("p.goals.remove")}
            onClick={() => void run(() => api.delete(`/personal/goals/${goal.id}`))}
          >
            <Trash2 aria-hidden className="size-4" />
          </button>
        </div>
      )}
    </li>
  );
}

function NewGoalForm({ onDone, onError }: { onDone: () => Promise<void>; onError: (e: Error) => void }) {
  const { t } = useI18n();
  const [name, setName] = useState("");
  const [target, setTarget] = useState("");
  const [date, setDate] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <form
      className="grid gap-3 rounded-2xl border border-dashed border-input p-4 sm:grid-cols-2"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        try {
          await api.post("/personal/goals", { name, target_cents: Math.round(Number(target) * 100), target_date: date });
          await onDone();
        } catch (err) {
          onError(err as Error);
        }
        setBusy(false);
      }}
    >
      <label className="text-xs font-medium text-ink sm:col-span-2">
        {t("p.goals.name")}
        <input className={cn(input, "mt-1")} required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label className="text-xs font-medium text-ink">
        {t("p.goals.target")}
        <input
          className={cn(input, "mt-1")}
          type="number"
          inputMode="decimal"
          min="1"
          required
          value={target}
          onChange={(e) => setTarget(e.target.value)}
        />
      </label>
      <label className="text-xs font-medium text-ink">
        {t("p.goals.date")}
        <input className={cn(input, "mt-1")} type="date" required value={date} onChange={(e) => setDate(e.target.value)} />
      </label>
      <div className="flex gap-2 sm:col-span-2">
        <button type="submit" className={btn.primary} disabled={busy}>
          {t("p.goals.create")}
        </button>
      </div>
    </form>
  );
}

export function SaveView() {
  const { t } = useI18n();
  const money = useMoney();
  const savings = useApi<Savings>("/personal/savings");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<Error>();
  const [adding, setAdding] = useState(false);
  const data = savings.data;

  const decide = async (id: string, decision: "approve" | "dismiss") => {
    setBusy(id);
    setError(undefined);
    try {
      await api.post(`/personal/suggestions/${encodeURIComponent(id)}/${decision}`);
      await savings.refresh();
    } catch (e) {
      setError(e as Error);
    }
    setBusy(null);
  };

  const subsTotal = data?.subscriptions.reduce((s, x) => s + x.monthly_cents, 0) ?? 0;
  const open = data?.suggestions.filter((s) => s.status === "proposed") ?? [];
  const decided = data?.suggestions.filter((s) => s.status !== "proposed") ?? [];

  return (
    <>
      <PageHeader title={t("p.save.title")} subtitle={t("p.save.subtitle")} />
      {error && (
        <div className="mb-6">
          <LoadError error={error} onRetry={() => { setError(undefined); void savings.refresh(); }} />
        </div>
      )}
      {savings.error && !data ? (
        <LoadError error={savings.error} onRetry={savings.refresh} />
      ) : !data ? (
        <Skeleton className="h-96 rounded-2xl" />
      ) : (
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
          <div className="flex min-w-0 flex-col gap-6">
            <Panel title={t("p.sugg.title")} subtitle={t("p.sugg.subtitle")}>
              {data.round_up.enabled && (
                <p className="mb-4 rounded-xl bg-accent px-3 py-2 text-sm text-ink">
                  {t("p.roundup.on", { amount: money(data.round_up.monthly_estimate_cents) })}
                </p>
              )}
              {data.suggestions.length === 0 ? (
                <p className="text-sm text-muted-foreground">{t("p.sugg.empty")}</p>
              ) : (
                <ul className="flex flex-col gap-3">
                  {[...open, ...decided].map((s) => (
                    <SuggestionCard key={s.id} s={s} busy={busy === s.id} onDecide={decide} />
                  ))}
                </ul>
              )}
            </Panel>
            <Panel title={t("p.subs.title")} subtitle={t("p.subs.subtitle")} action={<span className="text-sm font-semibold text-ink">{t("p.subs.total", { amount: money(subsTotal, { precise: true }) })}</span>}>
              <ul className="divide-y divide-border">
                {data.subscriptions.map((s, i) => (
                  <li key={`${s.merchant}-${i}`} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5">
                    <span className="min-w-0 flex-1 basis-40 text-sm font-medium break-words text-ink">{s.merchant}</span>
                    {s.flag && (
                      <span className="rounded-full bg-carob-soft px-2 py-0.5 text-xs font-medium text-carob-deep">
                        {t(`p.subs.flag.${s.flag}` as keyof Messages)}
                      </span>
                    )}
                    {s.last_used_days_ago !== null && s.last_used_days_ago > 14 && (
                      <span className="text-xs text-muted-foreground">{t("p.subs.lastUsed", { days: s.last_used_days_ago })}</span>
                    )}
                    <span className="w-24 shrink-0 text-right text-sm font-semibold text-ink tabular-nums">
                      {money(s.monthly_cents, { precise: true })}
                    </span>
                  </li>
                ))}
              </ul>
            </Panel>
          </div>
          <div className="flex min-w-0 flex-col gap-6">
            <SafetyNet ef={data.emergency_fund} />
            <Panel
              title={t("p.goals.title")}
              subtitle={t("p.goals.subtitle")}
              action={
                !adding && (
                  <button type="button" className={btn.secondary} onClick={() => setAdding(true)}>
                    <Plus aria-hidden className="size-4" />
                    {t("p.goals.add")}
                  </button>
                )
              }
            >
              <div className="flex flex-col gap-3">
                {adding && (
                  <NewGoalForm
                    onError={setError}
                    onDone={async () => {
                      setAdding(false);
                      await savings.refresh();
                    }}
                  />
                )}
                {data.goals.length === 0 && !adding ? (
                  <p className="text-sm text-muted-foreground">{t("p.goals.empty")}</p>
                ) : (
                  <ul className="flex flex-col gap-3">
                    {data.goals.map((g) => (
                      <GoalItem key={g.id} goal={g} onChange={savings.refresh} onError={setError} />
                    ))}
                  </ul>
                )}
              </div>
            </Panel>
          </div>
        </div>
      )}
    </>
  );
}
