"use client";

import { Building2, Check, Copy, Lock, Sparkles, Store, User } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { DecisionCard } from "@/components/ui/decision";
import { ApiError } from "@/lib/api";
import { fundingApi, type GuidedPlan as Plan, type GuidedStep } from "@/lib/funding-api";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { DATA_CHANGED_EVENT } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const WHO_ICON = { you: User, pyxis: Sparkles, boc: Building2, jinius: Store } as const;

/**
 * Any guided plan (api/app/plans_guided): a numbered checklist, one step open at a time. Each step says what to
 * do, who does it and by when, with one big button; the "how" and any text Pyxis wrote sit behind a disclosure.
 */
export function GuidedPlan({ plan, onChange }: { plan: Plan; onChange?: (p: Plan) => void }) {
  const { t, lang } = useI18n();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const L = (en: string, el: string) => (lang === "el" ? el : en);

  async function complete(step: GuidedStep) {
    setBusy(step.id);
    setError(null);
    try {
      const next = await fundingApi.completeStep(plan.id, step.id);
      onChange?.(next);
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : String(e));
    } finally {
      setBusy(null);
    }
  }

  async function stop() {
    setBusy("stop");
    try {
      onChange?.(await fundingApi.cancel(plan.id));
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
    } finally {
      setBusy(null);
    }
  }

  const pct = Math.round((plan.done / Math.max(1, plan.total)) * 100);
  return (
    <section aria-labelledby={`plan-${plan.id}`} className="min-w-0 rounded-xl border border-border bg-card p-4 sm:p-6" data-testid="guided-plan">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id={`plan-${plan.id}`} className="text-xl font-semibold text-ink sm:text-2xl">
          {L(plan.title, plan.title_el)}
        </h2>
        <p className="text-base font-medium text-muted-foreground">
          {plan.status === "cancelled"
            ? t("guided.stopped")
            : plan.status === "done"
              ? t("guided.finished")
              : t("guided.progress", { done: plan.done, total: plan.total })}
        </p>
      </div>
      {plan.summary && <p className="mt-1 text-base text-ink">{L(plan.summary, plan.summary_el)}</p>}
      <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-muted" aria-hidden>
        <div className="h-full bg-verdigris" style={{ width: `${pct}%` }} />
      </div>

      <ol className="mt-4 space-y-2">
        {plan.steps.map((s) => (
          <StepRow key={s.id} step={s} total={plan.total} busy={busy === s.id} onDone={() => complete(s)} active={plan.status === "active"} />
        ))}
      </ol>
      {error && (
        <p role="alert" className="mt-3 text-base font-medium text-shortfall">
          {error}
        </p>
      )}
      {plan.status === "active" && (
        <button type="button" onClick={stop} disabled={busy === "stop"} className="mt-4 min-h-11 text-base text-muted-foreground underline underline-offset-4">
          {t("guided.stop")}
        </button>
      )}
    </section>
  );
}

function StepRow({ step, total, busy, onDone, active }: { step: GuidedStep; total: number; busy: boolean; onDone: () => void; active: boolean }) {
  const { t, lang, locale } = useI18n();
  const L = (en: string, el: string) => (lang === "el" ? el : en);
  const Who = WHO_ICON[step.who];
  const ready = step.status === "ready" && active;
  const [copied, setCopied] = useState(false);
  const draft = lang === "el" ? step.draft_el : step.draft;
  const who = (
    <span className="flex flex-wrap items-center gap-x-4 gap-y-1">
      <span className="inline-flex items-center gap-1.5">
        <Who aria-hidden className="size-5" />
        {L(step.who_label, step.who_label_el)}
      </span>
      {step.due && <span>{t("guided.by", { date: formatDate(step.due, locale, "long") })}</span>}
    </span>
  );

  // The open step is the one decision on the screen; the others stay one line each (no long scrolling).
  if (ready) {
    return (
      <li data-testid={`step-${step.id}`} data-status={step.status} className="min-w-0">
        <DecisionCard
          as="div"
          className="border-2 border-verdigris"
          source={t("ui.step", { n: step.n, total })}
          title={L(step.title, step.title_el)}
          why={who}
          primary={
            step.action?.href
              ? { label: L(step.action.label, step.action.label_el), href: step.action.href }
              : { label: t("guided.markDone"), onClick: onDone, busy }
          }
          secondary={step.action?.href ? { label: t("guided.markDone"), onClick: onDone, disabled: busy } : undefined}
          details={
            <div className="space-y-3">
              <p className="text-base leading-relaxed text-ink">{L(step.how, step.how_el)}</p>
              {draft && (
                <div className="rounded-xl border border-border bg-background p-3">
                  <p className="text-base font-semibold text-ink">{t("guided.draft")}</p>
                  <p className="mt-1 text-base leading-relaxed whitespace-pre-line text-ink">{draft}</p>
                  <Button
                    variant="outline"
                    className="mt-2 min-h-11 px-4 text-base"
                    onClick={() => {
                      void navigator.clipboard?.writeText(draft);
                      setCopied(true);
                    }}
                  >
                    <Copy aria-hidden /> {copied ? t("guided.copied") : t("guided.copy")}
                  </Button>
                </div>
              )}
            </div>
          }
        />
      </li>
    );
  }

  return (
    <li
      data-testid={`step-${step.id}`}
      data-status={step.status}
      className={cn("flex items-center gap-3 rounded-xl border border-border p-3", step.status === "done" ? "bg-background" : "bg-card")}
    >
      <span
        aria-hidden
        className={cn(
          "flex size-9 shrink-0 items-center justify-center rounded-full text-base font-semibold",
          step.status === "done" ? "bg-verdigris-deep text-white" : "bg-muted text-muted-foreground",
        )}
      >
        {step.status === "done" ? <Check className="size-5" /> : step.status === "locked" ? <Lock className="size-4" /> : step.n}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm text-muted-foreground">
          {t("ui.step", { n: step.n, total })}, {step.status === "done" ? t("guided.done") : t("guided.locked")}
        </span>
        <span className={cn("block text-base leading-snug font-semibold", step.status === "done" ? "text-muted-foreground line-through" : "text-ink")}>
          {L(step.title, step.title_el)}
        </span>
      </span>
    </li>
  );
}
