"use client";

import { Building2, Check, ChevronDown, Copy, Lock, Sparkles, Store, User } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Button, buttonVariants } from "@/components/ui/button";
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
          <StepRow key={s.id} step={s} busy={busy === s.id} onDone={() => complete(s)} active={plan.status === "active"} />
        ))}
      </ol>
      {error && (
        <p role="alert" className="mt-3 text-base font-medium text-shortfall">
          {error}
        </p>
      )}
      {plan.status === "active" && (
        <button type="button" onClick={stop} disabled={busy === "stop"} className="mt-4 min-h-10 text-sm text-muted-foreground underline underline-offset-4">
          {t("guided.stop")}
        </button>
      )}
    </section>
  );
}

function StepRow({ step, busy, onDone, active }: { step: GuidedStep; busy: boolean; onDone: () => void; active: boolean }) {
  const { t, lang, locale } = useI18n();
  const L = (en: string, el: string) => (lang === "el" ? el : en);
  const Who = WHO_ICON[step.who];
  const ready = step.status === "ready" && active;
  const [copied, setCopied] = useState(false);
  const draft = lang === "el" ? step.draft_el : step.draft;

  return (
    <li
      data-testid={`step-${step.id}`}
      data-status={step.status}
      className={cn(
        "rounded-lg border p-3 sm:p-4",
        step.status === "done" ? "border-border bg-background" : ready ? "border-verdigris bg-accent/40" : "border-border bg-card",
      )}
    >
      <div className="flex items-start gap-3">
        <span
          aria-hidden
          className={cn(
            "flex size-9 shrink-0 items-center justify-center rounded-full text-base font-semibold",
            step.status === "done" ? "bg-verdigris-deep text-white" : ready ? "bg-ink text-white" : "bg-muted text-muted-foreground",
          )}
        >
          {step.status === "done" ? <Check className="size-5" /> : step.status === "locked" ? <Lock className="size-4" /> : step.n}
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium text-muted-foreground">
            {t("guided.step", { n: step.n })} ·{" "}
            {step.status === "done" ? t("guided.done") : ready ? t("guided.next") : t("guided.locked")}
          </p>
          <h3 className={cn("text-lg leading-snug font-semibold", step.status === "done" ? "text-muted-foreground line-through" : "text-ink")}>
            {L(step.title, step.title_el)}
          </h3>
          <p className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-ink">
            <span className="inline-flex items-center gap-1.5">
              <Who aria-hidden className="size-4" />
              {L(step.who_label, step.who_label_el)}
            </span>
            {step.due && <span>{t("guided.by", { date: formatDate(step.due, locale, "long") })}</span>}
          </p>

          {/* Only the open step explains itself: later steps stay one line each (no long scrolling). */}
          {ready && (
            <details className="group mt-2" open>
              <summary className="flex min-h-10 cursor-pointer list-none items-center gap-1.5 text-sm font-semibold text-ink [&::-webkit-details-marker]:hidden">
                <ChevronDown aria-hidden className="size-4 transition-transform group-open:rotate-180" />
                {t("guided.how")}
              </summary>
              <p className="text-base leading-relaxed text-ink">{L(step.how, step.how_el)}</p>
              {draft && (
                <div className="mt-2 rounded-md border border-border bg-background p-3">
                  <p className="text-sm font-semibold text-ink">{t("guided.draft")}</p>
                  <p className="mt-1 text-sm leading-relaxed whitespace-pre-line text-ink">{draft}</p>
                  <Button
                    variant="outline"
                    className="mt-2 h-10 px-4 text-base"
                    onClick={() => {
                      void navigator.clipboard?.writeText(draft);
                      setCopied(true);
                    }}
                  >
                    <Copy aria-hidden /> {copied ? t("guided.copied") : t("guided.copy")}
                  </Button>
                </div>
              )}
            </details>
          )}

          {ready && (
            <div className="mt-3 flex flex-wrap gap-2">
              {step.action?.href && (
                <Link href={step.action.href} className={cn(buttonVariants(), "h-auto min-h-11 px-5 py-2 text-base whitespace-normal max-w-full shrink")}>
                  {L(step.action.label, step.action.label_el)}
                </Link>
              )}
              <Button variant={step.action?.href ? "outline" : "default"} className="h-auto min-h-11 px-5 py-2 text-base whitespace-normal max-w-full shrink" disabled={busy} onClick={onDone}>
                <Check aria-hidden /> {t("guided.markDone")}
              </Button>
            </div>
          )}
        </div>
      </div>
    </li>
  );
}
