"use client";

import { Car, Check, ChevronDown, House, Landmark, Loader2, RefreshCw, Route } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { GuideSteps, monthYear } from "@/components/b2c/ui";
import { LoadError } from "@/components/load-error";
import { btn, input, Meter, useMoney } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { b2cApi, BIG_GOALS_PATH, type BigGoal, type BigGoals, type Template } from "@/lib/b2c-api";
import { goalPathUrl } from "@/lib/goal-path-api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const ICON = { home: House, car: Car };
const BIG = "min-h-12 px-5 text-base";


/** Big goals: pick home or car, set the price, see the deposit and the monthly saving, then one
 * main button per card (save every month → check → get pre-approved). Details behind a disclosure. */
export function BigGoalsView() {
  const { t } = useI18n();
  const params = useSearchParams();
  const { data, error, refresh } = useApi<BigGoals>(BIG_GOALS_PATH);
  const [picked, setPicked] = useState<string | null>(params.get("template"));
  if (error) return <LoadError error={error} onRetry={refresh} />;
  if (!data) return <Skeleton className="h-96" />;
  const have = new Set(data.goals.map((g) => g.big.template));
  const tpl = data.big.find((x) => x.key === picked && !have.has(x.key));
  const focus = Number(params.get("goal") ?? "");
  const goals = [...data.goals].sort((a, b) => Number(b.id === focus) - Number(a.id === focus));

  return (
    <div className="space-y-8">
      {goals.map((g) => (
        <GoalCard key={g.id} g={g} onChange={refresh} />
      ))}
      {tpl ? (
        <NewGoal tpl={tpl} startCents={data.start_cents ?? 0} today={data.today} onCancel={() => setPicked(null)} onDone={async () => (setPicked(null), await refresh())} />
      ) : (
        data.big.some((x) => !have.has(x.key)) && (
          <section aria-labelledby="goals-pick">
            <h2 id="goals-pick" className="text-xl font-semibold text-ink">
              {t("goals.pick")}
            </h2>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              {data.big
                .filter((x) => !have.has(x.key))
                .map((x) => (
                  <TemplateCard key={x.key} x={x} onPick={() => setPicked(x.key)} />
                ))}
            </div>
            <p className="mt-3 text-sm text-muted-foreground">
              <Link href="/personal/save" className={btn.link}>
                {t("goals.other")}
              </Link>
            </p>
          </section>
        )
      )}
    </div>
  );
}

function TemplateCard({ x, onPick }: { x: Template; onPick: () => void }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const el = lang === "el";
  const Icon = ICON[x.key];
  return (
    <button
      type="button"
      onClick={onPick}
      className="flex min-h-28 items-start gap-4 rounded-2xl border border-border bg-card p-5 text-left transition-colors hover:border-verdigris hover:bg-accent/40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
      data-testid={`template-${x.key}`}
    >
      <span aria-hidden className="grid size-12 shrink-0 place-items-center rounded-2xl bg-accent text-verdigris-deep">
        <Icon className="size-6" />
      </span>
      <span className="min-w-0">
        <span className="block text-lg font-semibold text-ink">{el ? x.name_el : x.name_en}</span>
        <span className="mt-0.5 block text-sm text-ink/80">{el ? x.hint_el : x.hint_en}</span>
        <span className="mt-1 block text-sm text-muted-foreground tabular-nums">
          {t("goals.card", { monthly: money(x.example.monthly_cents), date: monthYear(x.example.ready_by, locale, true) })}
        </span>
      </span>
    </button>
  );
}

function NewGoal({
  tpl,
  startCents,
  today,
  onCancel,
  onDone,
}: {
  tpl: Template;
  startCents: number;
  today?: string;
  onCancel: () => void;
  onDone: () => Promise<void>;
}) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const el = lang === "el";
  const [price, setPrice] = useState(String(tpl.price_cents / 100));
  const [place, setPlace] = useState(tpl.place);
  const [useStart, setUseStart] = useState(startCents > 0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const cents = Math.round(Number(price.replace(/[^\d.]/g, "")) * 100) || 0;
  const deposit = Math.ceil((cents * tpl.deposit_pct) / 100 / 10_000) * 10_000;
  const start = useStart ? Math.min(startCents, deposit) : 0;
  const monthly = tpl.example.monthly_cents;
  const months = monthly > 0 ? Math.max(1, Math.ceil((deposit - start) / monthly)) : 0;
  // Same rule as the API (app/personal/big_goals.py): the first of this month + months + 1.
  const ready = new Date(`${(today ?? new Date().toISOString()).slice(0, 8)}01T12:00:00`);
  ready.setMonth(ready.getMonth() + months + 1);
  const readyIso = `${ready.getFullYear()}-${String(ready.getMonth() + 1).padStart(2, "0")}-01`;
  const Icon = ICON[tpl.key];

  const save = async () => {
    if (cents < 100_000) return setError(t("loans.form.bad"));
    setBusy(true);
    setError("");
    try {
      await b2cApi.createBig(tpl.key, cents, place, start);
      await onDone();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-labelledby="goal-new" className="rounded-2xl border border-verdigris/40 bg-accent/40 p-5 sm:p-6" data-testid="goal-new">
      <h2 id="goal-new" className="flex items-center gap-2 text-xl font-semibold text-ink">
        <Icon aria-hidden className="size-6 text-verdigris-deep" />
        {el ? tpl.name_el : tpl.name_en}
      </h2>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <label className="grid gap-1">
          <span className="text-sm font-medium text-ink">{t("goals.price")}</span>
          <input className={cn(input, "min-h-12 text-base")} inputMode="numeric" value={price} onChange={(e) => setPrice(e.target.value)} />
        </label>
        {tpl.key === "home" && (
          <label className="grid gap-1">
            <span className="text-sm font-medium text-ink">{t("goals.place")}</span>
            <input className={cn(input, "min-h-12 text-base")} value={place} onChange={(e) => setPlace(e.target.value)} />
          </label>
        )}
      </div>
      {startCents > 0 && (
        <label className="mt-4 flex min-h-11 items-start gap-3 text-base text-ink">
          <input type="checkbox" className="mt-1 size-5 shrink-0 accent-verdigris-deep" checked={useStart} onChange={(e) => setUseStart(e.target.checked)} />
          <span>{t("goals.start", { amount: money(Math.min(startCents, deposit || startCents)) })}</span>
        </label>
      )}
      {cents > 0 && (
        <p className="mt-3 text-lg font-semibold text-ink tabular-nums" data-testid="goal-preview">
          {t("goals.preview", { deposit: money(deposit), monthly: money(monthly), date: monthYear(readyIso, locale, true) })}
        </p>
      )}
      {tpl.key === "home" && <p className="mt-1 text-sm text-muted-foreground">{t("goals.indicative")}</p>}
      <div className="mt-5 flex flex-wrap gap-2">
        <button type="button" className={cn(btn.primary, BIG)} disabled={busy} onClick={() => void save()}>
          {busy ? <Loader2 aria-hidden className="size-5 animate-spin" /> : <Check aria-hidden className="size-5" />}
          {t("goals.set")}
        </button>
        <button type="button" className={cn(btn.ghost, "min-h-12")} onClick={onCancel}>
          {t("goals.cancel")}
        </button>
      </div>
      {error && (
        <p role="alert" className="mt-3 text-sm text-shortfall">
          {error}
        </p>
      )}
    </section>
  );
}

function GoalCard({ g, onChange }: { g: BigGoal; onChange: () => Promise<void> | void }) {
  const { t, lang } = useI18n();
  const money = useMoney();
  const router = useRouter();
  const el = lang === "el";
  const r = g.readiness;
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const Icon = ICON[g.big.template];

  const act = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await fn();
      await onChange();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const preapprove = () => {
    const q = new URLSearchParams({ purpose: el ? g.name_el : g.name, amount: String(r.preapproval.amount_cents), kind: r.preapproval.kind, goal: String(g.id) });
    router.push(`/personal/loans?${q}`);
  };

  let main: React.ReactNode;
  if (!g.standing_order) {
    main = (
      <button type="button" className={cn(btn.primary, BIG)} disabled={busy} onClick={() => void act(() => b2cApi.standingOrder(g.id, g.big.monthly_cents))}>
        {busy ? <Loader2 aria-hidden className="size-5 animate-spin" /> : <Check aria-hidden className="size-5" />}
        {t("goals.save", { amount: money(g.big.monthly_cents) })}
      </button>
    );
  } else if (r.application) {
    main = (
      <Link href={`/personal/loans?application=${r.application.id}`} className={cn(btn.secondary, BIG)}>
        <Landmark aria-hidden className="size-5" />
        {t("goals.applied", { status: el ? r.application.status_el : r.application.status_en })}
      </Link>
    );
  } else if (r.ready) {
    main = (
      <button type="button" className={cn(btn.primary, BIG)} onClick={preapprove}>
        <Landmark aria-hidden className="size-5" />
        {t(r.kind === "mortgage" ? "goals.preapprove.mortgage" : "goals.preapprove.car")}
      </button>
    );
  } else {
    main = (
      <button type="button" className={cn(btn.primary, BIG)} disabled={busy} onClick={() => void act(() => b2cApi.check(g.id))}>
        {busy ? <Loader2 aria-hidden className="size-5 animate-spin" /> : <RefreshCw aria-hidden className="size-5" />}
        {t("goals.check")}
      </button>
    );
  }

  return (
    <section aria-labelledby={`goal-${g.id}`} className="rounded-2xl border border-border bg-card p-5 sm:p-6" data-testid={`big-goal-${g.big.template}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 id={`goal-${g.id}`} className="flex items-center gap-2 text-xl font-semibold text-ink">
          <Icon aria-hidden className="size-6 text-verdigris-deep" />
          {el ? g.name_el : g.name}
        </h2>
        <span className={cn("rounded-full px-3 py-1 text-sm font-semibold", r.ready ? "bg-verdigris text-white" : r.fits ? "bg-accent text-verdigris-deep" : "bg-carob-soft text-carob-deep")}>
          {t("goals.score", { score: r.score })}
        </span>
      </div>
      <Meter className="mt-4 h-3" value={g.saved_cents} max={g.target_cents} tone={r.fits ? "good" : "warn"} label={el ? r.progress_el : r.progress_en} />
      <p className="mt-2 text-sm text-muted-foreground tabular-nums">{el ? r.progress_el : r.progress_en}</p>
      <p className="mt-2 text-lg text-ink" data-testid="goal-sentence">
        {el ? r.sentence_el : r.sentence_en}
      </p>
      <div className="mt-4 flex flex-wrap items-center gap-2">
        {main}
        {g.standing_order && r.ready && !r.application && (
          <button type="button" className={cn(btn.ghost, "min-h-12")} disabled={busy} onClick={() => void act(() => b2cApi.check(g.id))}>
            {t("goals.check")}
          </button>
        )}
        {g.standing_order && !r.ready && !r.application && (
          <button type="button" className={cn(btn.link)} onClick={preapprove}>
            {t(r.kind === "mortgage" ? "goals.preapprove.mortgage" : "goals.preapprove.car")}
          </button>
        )}
      </div>
      {error && (
        <p role="alert" className="mt-3 text-sm text-shortfall">
          {error}
        </p>
      )}
      <div className="mt-4 flex flex-wrap items-center gap-x-6">
        <Link href={goalPathUrl(g.id)} className={btn.link} data-testid={`path-link-${g.id}`}>
          <Route aria-hidden className="size-4" />
          {t("path.cta")}
        </Link>
        <button type="button" className={btn.link} aria-expanded={open} onClick={() => setOpen(!open)}>
          {t("goals.details")}
          <ChevronDown aria-hidden className={cn("size-4 transition-transform", open && "rotate-180")} />
        </button>
      </div>
      {open && (
        <div className="mt-3 grid gap-5 md:grid-cols-2">
          <div className="space-y-3 text-sm text-ink">
            <p>
              {t("goals.loan", { amount: money(r.loan.amount_cents), years: r.loan.term_months / 12, monthly: money(r.loan.monthly_cents) })}
            </p>
            {r.loan.rent_replaced_cents > 0 && <p>{t("goals.rent", { rent: money(r.loan.rent_replaced_cents) })}</p>}
            <ul className="grid gap-2">
              {r.factors.map((f) => (
                <li key={f.key} className="rounded-xl bg-limestone p-2.5">
                  <p className="font-medium">
                    {el ? f.label_el : f.label_en}: {el ? f.value_el : f.value_en}
                  </p>
                  <p className="text-muted-foreground">{el ? f.reason_el : f.reason_en}</p>
                </li>
              ))}
            </ul>
            <p className="text-sm text-muted-foreground">{el ? r.loan.label_el : r.loan.label_en}</p>
          </div>
          <GuideSteps steps={r.steps} title={t("goals.steps")} />
        </div>
      )}
    </section>
  );
}
