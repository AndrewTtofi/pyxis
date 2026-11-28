"use client";

import { Plus, Route, ShieldCheck, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { NextMoves } from "@/components/actions/next-moves";
import { PageHeader } from "@/components/app-shell";
import { DecisionCard, MoreDetails } from "@/components/ui/decision";
import { PageTabs } from "@/components/ui/page-tabs";
import { ShowMore } from "@/components/ui/show-more";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { goalPathUrl } from "@/lib/goal-path-api";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { GoalStandingOrder } from "@/components/banking/goal-standing-order";
import { pick, type Goal, type Savings, type Suggestion } from "@/lib/personal-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { MobilityNudge } from "./mobility-nudge";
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

/** One savings suggestion in the shared decision pattern: headline, yearly saving, one button, "Not now". */
export function SuggestionCard({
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
  const title = pick(s, "title", lang);
  const action = pick(s, "action_label", lang);
  return (
    <DecisionCard
      title={title}
      figure={s.yearly_saving_cents > 0 ? t("p.sugg.perYear", { amount: money(s.yearly_saving_cents) }) : undefined}
      className={cn(s.status === "approved" && "border-verdigris/30 bg-accent", s.status === "dismissed" && "opacity-80")}
      primary={{ label: action, ariaLabel: `${action}: ${title}`, busy, onClick: () => onDecide(s.id, "approve") }}
      secondary={{ label: t("p.sugg.dismiss"), disabled: busy, onClick: () => onDecide(s.id, "dismiss") }}
      done={s.status === "proposed" ? undefined : t(s.status === "approved" ? "p.sugg.approved" : "p.sugg.dismissed")}
      details={<p className="text-base leading-relaxed text-ink">{pick(s, "body", lang)}</p>}
    />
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
          <p className="text-sm text-muted-foreground">{t("p.goals.by", { date: formatDate(goal.target_date, locale, "long") })}</p>
        </div>
        <span
          className={cn(
            "shrink-0 rounded-full px-2.5 py-0.5 text-sm font-semibold",
            goal.on_track ? "bg-accent text-verdigris-deep" : "bg-carob-soft text-carob-deep",
          )}
        >
          {t(goal.on_track ? "p.goals.onTrack" : "p.goals.behind")}
        </span>
      </div>
      <div className="mt-3 flex items-baseline justify-between gap-3">
        <span className="text-lg font-semibold text-ink tabular-nums">{pct}%</span>
        <span className="text-sm text-muted-foreground tabular-nums">
          {t("p.goals.progress", { saved: money(goal.saved_cents), target: money(goal.target_cents) })}
        </span>
      </div>
      <Meter className="mt-1.5" value={goal.saved_cents} max={goal.target_cents} tone={goal.on_track ? "good" : "warn"} label={goal.name} />
      {goal.monthly_needed_cents > 0 && (
        <p className="mt-2 text-sm text-muted-foreground">{t("p.goals.monthly", { amount: money(goal.monthly_needed_cents) })}</p>
      )}
      <GoalStandingOrder goal={goal} onDone={() => void onChange()} />
      <Link href={goalPathUrl(goal.id)} className={cn(btn.link, "mt-1")} data-testid={`path-link-${goal.id}`}>
        <Route aria-hidden className="size-4" />
        {t("path.cta")}
      </Link>
      {open ? (
        <form
          className="mt-3 flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            const cents = Math.round(Number(amount) * 100);
            if (cents > 0) void run(() => api.post(`/personal/goals/${goal.id}/contribute`, { amount_cents: cents }));
          }}
        >
          <label className="min-w-0 flex-1 text-sm font-medium text-ink">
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
      <label className="text-sm font-medium text-ink sm:col-span-2">
        {t("p.goals.name")}
        <input className={cn(input, "mt-1")} required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label className="text-sm font-medium text-ink">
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
      <label className="text-sm font-medium text-ink">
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
  // Keep each card where it was when the page opened, so a card you just decided stays in view.
  const [order, setOrder] = useState<string[]>([]);
  const ids = data?.suggestions.map((s) => s.id) ?? [];
  if (ids.some((id) => !order.includes(id))) {
    const fresh = [...(data?.suggestions ?? [])].sort((a, b) => Number(a.status !== "proposed") - Number(b.status !== "proposed")).map((s) => s.id);
    setOrder([...order, ...fresh.filter((id) => !order.includes(id))]);
  }
  const rank = (id: string) => (order.includes(id) ? order.indexOf(id) : order.length);
  const ordered = [...(data?.suggestions ?? [])].sort((a, b) => rank(a.id) - rank(b.id));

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
        <PageTabs
          label={t("p.tabs.label")}
          tabs={[
            {
              id: "suggest",
              label: t("p.save.tab.suggest"),
              count: open.length,
              content: (
                <div className="flex flex-col gap-8">
                  <section aria-labelledby="p-sugg-title">
                    <h2 id="p-sugg-title" className="sr-only">
                      {t("p.sugg.title")}
                    </h2>
                    <p className="text-base text-muted-foreground">{t("p.sugg.subtitle")}</p>
                    {data.round_up.enabled && (
                      <p className="mt-3 rounded-xl bg-accent px-3 py-2 text-base text-ink">
                        {t("p.roundup.on", { amount: money(data.round_up.monthly_estimate_cents) })}
                      </p>
                    )}
                    {data.suggestions.length === 0 ? (
                      <p className="mt-3 text-base text-muted-foreground">{t("p.sugg.empty")}</p>
                    ) : (
                      <ShowMore
                        items={ordered}
                        pageSize={2}
                        getKey={(s) => s.id}
                        className="mt-4 flex flex-col gap-3"
                        render={(s) => <SuggestionCard s={s} busy={busy === s.id} onDecide={decide} />}
                      />
                    )}
                  </section>
                  <NextMoves
                    workspace="personal"
                    filter={(a) => a.kind === "standing_order"}
                    title={t("moves.here")}
                    subtitle=""
                    shown={1}
                    hideWhenEmpty
                    testId="save-next-moves"
                  />
                  <MoreDetails summary={t("p.save.travel")}>
                    <MobilityNudge />
                  </MoreDetails>
                </div>
              ),
            },
            {
              id: "cushion",
              label: t("p.save.tab.cushion"),
              anchors: ["goals"],
              content: (
                <div className="grid gap-6 lg:grid-cols-2">
                  <SafetyNet ef={data.emergency_fund} />
                  <Panel
                    id="goals"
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
                        <ShowMore
                          items={data.goals}
                          pageSize={2}
                          getKey={(g) => g.id}
                          className="flex flex-col gap-3"
                          render={(g) => <GoalItem goal={g} onChange={savings.refresh} onError={setError} />}
                        />
                      )}
                    </div>
                  </Panel>
                </div>
              ),
            },
            {
              id: "subs",
              label: t("p.save.tab.subs"),
              content: (
                <Panel
                  title={t("p.subs.title")}
                  subtitle={t("p.subs.subtitle")}
                  action={<span className="text-base font-semibold text-ink">{t("p.subs.total", { amount: money(subsTotal, { precise: true }) })}</span>}
                >
                  <ShowMore
                    items={data.subscriptions}
                    pageSize={6}
                    getKey={(s, i) => `${s.merchant}-${i}`}
                    className="divide-y divide-border"
                    render={(s) => (
                      <li className="flex flex-wrap items-center gap-x-3 gap-y-1 py-3">
                        <span className="min-w-0 flex-1 basis-40 text-base font-medium break-words text-ink">{s.merchant}</span>
                        {s.flag && (
                          <span className="rounded-full bg-carob-soft px-2.5 py-0.5 text-sm font-medium text-carob-deep">
                            {t(`p.subs.flag.${s.flag}` as keyof Messages)}
                          </span>
                        )}
                        {s.last_used_days_ago !== null && s.last_used_days_ago > 14 && (
                          <span className="text-sm text-muted-foreground">{t("p.subs.lastUsed", { days: s.last_used_days_ago })}</span>
                        )}
                        <span className="w-24 shrink-0 text-right text-base font-semibold text-ink tabular-nums">
                          {money(s.monthly_cents, { precise: true })}
                        </span>
                      </li>
                    )}
                  />
                </Panel>
              ),
            },
          ]}
        />
      )}
    </>
  );
}
