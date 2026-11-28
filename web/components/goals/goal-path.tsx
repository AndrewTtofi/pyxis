"use client";

import { Building2, CalendarCheck, CalendarClock, Check, ChevronDown, Sparkles, Store, User } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

import { monthYear } from "@/components/b2c/ui";
import { LoadError } from "@/components/load-error";
import { MarketplaceOffers } from "@/components/marketplace/marketplace-offers";
import { btn, Meter, useMoney } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { ConfirmDialog, decisionBtn, StatusBadge } from "@/components/ui/decision";
import { ApiError } from "@/lib/api";
import { goalPathApi, type GoalPath, type PathAction, type PathStep } from "@/lib/goal-path-api";
import { useI18n } from "@/lib/i18n";
import { DATA_CHANGED_EVENT, useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const WHO_ICON = { you: User, pyxis: Sparkles, boc: Building2, jinius: Store } as const;

/** /personal/goals/path?goal=<id>: the path to one goal. */
export function GoalPathPage() {
  const { t } = useI18n();
  const id = Number(useSearchParams().get("goal") ?? "");
  if (!id) {
    return (
      <p className="text-base text-ink">
        {t("path.missing")}{" "}
        <Link href="/personal/goals" className={btn.link}>
          {t("path.pick")}
        </Link>
      </p>
    );
  }
  return <GoalPathView goalId={id} />;
}

/**
 * The path to a goal (api/app/personal/goal_path.py): how much and by when, whether it fits, the date with and
 * without the path, then numbered steps with who helps (Bank of Cyprus, Jinius, Pyxis). The next step is open
 * with its one main button; the others are one line each and open on tap. Anything that moves money or contacts
 * someone asks "Do this now?" first, and the API audits it.
 */
export function GoalPathView({ goalId }: { goalId: number }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const el = lang === "el";
  const { data: p, error, refresh } = useApi<GoalPath>(goalPathApi.path(goalId));
  if (error) return <LoadError error={error} onRetry={refresh} />;
  if (!p) return <Skeleton className="h-96" />;
  const name = el ? p.name_el : p.name;
  const sooner = p.reach.months_sooner;
  const fit = p.affordable ? "ok" : p.affordable_with_path ? "soon" : "now";

  return (
    <div className="space-y-6" data-testid="goal-path">
      <section aria-labelledby="path-head" className="rounded-2xl border border-border bg-card p-5 sm:p-6">
        <h2 id="path-head" className="text-xl font-semibold text-ink">
          {t("path.title", { name })}
        </h2>
        <Meter className="mt-4 h-3" value={p.saved_cents} max={p.target_cents} tone={p.affordable_with_path ? "good" : "warn"} label={name} />
        <div className="mt-2 flex flex-wrap justify-between gap-x-4 gap-y-1 text-sm text-muted-foreground tabular-nums">
          <span>{t("path.saved", { saved: money(p.saved_cents), target: money(p.target_cents) })}</span>
          <span data-testid="path-progress">{t("path.steps", { done: p.done, total: p.total })}</span>
        </div>
        <p className="mt-3 text-lg leading-snug text-ink" data-testid="path-headline">
          {el ? p.headline_el : p.headline_en}
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <DateTile icon={CalendarClock} label={t("path.without")} iso={p.reach.without} testId="path-without" />
          <DateTile
            icon={CalendarCheck}
            label={t("path.with")}
            iso={p.reach.with}
            note={sooner > 0 ? (sooner === 1 ? t("path.sooner1") : t("path.sooner", { months: sooner })) : undefined}
            strong
            testId="path-with"
          />
        </div>
        {p.kind === "simple" && <p className="mt-2 text-sm text-muted-foreground">{t("path.byDate", { date: monthYear(p.target_date, locale) })}</p>}
        <div className="mt-4 flex flex-wrap items-start gap-3">
          <StatusBadge level={fit} label={t(fit === "ok" ? "path.fits" : fit === "soon" ? "path.tight" : "path.noFit")} />
          <p className="min-w-0 flex-1 basis-60 text-base text-ink" data-testid="path-afford">
            {el ? p.affordable_el : p.affordable_en}
          </p>
        </div>
      </section>

      <section aria-labelledby="path-steps">
        <h2 id="path-steps" className="text-xl font-semibold text-ink">
          {t("path.list")}
        </h2>
        <ol className="mt-3 space-y-2">
          {p.steps.map((s) => (
            <StepItem key={s.id} s={s} onDone={refresh} />
          ))}
        </ol>
      </section>

      <p className="text-sm text-muted-foreground">{el ? p.indicative_el : p.indicative_en}</p>
      <Link href="/personal/goals" className={btn.link}>
        {t("path.back")}
      </Link>
    </div>
  );
}

function DateTile({
  icon: Icon,
  label,
  iso,
  note,
  strong,
  testId,
}: {
  icon: typeof CalendarCheck;
  label: string;
  iso: string | null;
  note?: string;
  strong?: boolean;
  testId: string;
}) {
  const { t, locale } = useI18n();
  return (
    <div className={cn("rounded-xl p-3", strong ? "bg-accent" : "bg-limestone")} data-testid={testId}>
      <p className="flex items-center gap-1.5 text-sm font-medium text-ink/80">
        <Icon aria-hidden className="size-4" />
        {label}
      </p>
      <p className={cn("mt-1 font-semibold text-ink tabular-nums", strong ? "text-2xl" : "text-xl")}>{iso ? monthYear(iso, locale) : t("path.never")}</p>
      {note && <p className="text-sm font-semibold text-verdigris-deep">{note}</p>}
    </div>
  );
}

function StepItem({ s, onDone }: { s: PathStep; onDone: () => Promise<void> | void }) {
  const { t, lang } = useI18n();
  const money = useMoney();
  const el = lang === "el";
  const L = (en: string, gr: string) => (el ? gr : en);
  // The next step opens by itself (also after the one before it is done); a tap opens or closes any step.
  const [toggled, setToggled] = useState<boolean | null>(null);
  const open = toggled ?? s.status === "next";
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [jinius, setJinius] = useState(false);
  const [error, setError] = useState("");
  const Who = WHO_ICON[s.who];
  const done = s.status === "done";
  const status = done ? t("path.done") : s.status === "next" ? t("path.next") : s.optional ? t("path.optional") : t("path.later");

  const run = async (a: Extract<PathAction, { kind: "post" }>) => {
    setBusy(true);
    setError("");
    try {
      await goalPathApi.run(a);
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
      await onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : String(e));
    } finally {
      setBusy(false);
      setAsking(false);
    }
  };

  const a = s.action;
  let main: React.ReactNode = null;
  if (a && !done) {
    const label = L(a.label, a.label_el);
    if (a.kind === "link") {
      main = (
        <Link href={a.href} className={decisionBtn.primary}>
          {label}
        </Link>
      );
    } else if (a.kind === "jinius") {
      main = (
        <button type="button" className={decisionBtn.primary} aria-expanded={jinius} onClick={() => setJinius(!jinius)}>
          <Store aria-hidden className="size-5" />
          {jinius ? t("path.jinius.close") : label}
        </button>
      );
    } else {
      main = (
        <button type="button" className={decisionBtn.primary} disabled={busy} onClick={() => setAsking(true)}>
          {busy ? t("ui.working") : label}
        </button>
      );
    }
  }

  return (
    <li
      className={cn("min-w-0 rounded-2xl border bg-card", s.status === "next" ? "border-2 border-verdigris" : "border-border")}
      data-testid={`path-step-${s.id}`}
      data-status={s.status}
    >
      <button
        type="button"
        className="flex min-h-14 w-full items-center gap-3 rounded-2xl p-3 text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris sm:p-4"
        aria-expanded={open}
        aria-controls={`path-step-${s.id}-body`}
        onClick={() => setToggled(!open)}
      >
        <span
          aria-hidden
          className={cn(
            "flex size-9 shrink-0 items-center justify-center rounded-full text-base font-semibold",
            done ? "bg-verdigris-deep text-white" : s.status === "next" ? "bg-ink text-white" : "bg-muted text-ink",
          )}
        >
          {done ? <Check className="size-5" /> : s.n}
        </span>
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-sm text-muted-foreground">
            <span>
              {t("path.step", { n: s.n })} · {status}
            </span>
            <span className="inline-flex items-center gap-1 font-medium text-ink/80">
              <Who aria-hidden className="size-4" />
              {L(s.who_label, s.who_label_el)}
            </span>
            {s.partner === "jinius" && s.who !== "jinius" && (
              <span className="inline-flex items-center gap-1 font-medium text-ink/80">
                <Store aria-hidden className="size-4" />
                {t("path.source.jinius")}
              </span>
            )}
          </span>
          <span className={cn("block text-base leading-snug font-semibold break-words", done ? "text-muted-foreground" : "text-ink")}>{L(s.title, s.title_el)}</span>
        </span>
        <ChevronDown aria-hidden className={cn("size-5 shrink-0 text-muted-foreground transition-transform", open && "rotate-180")} />
      </button>
      {open && (
        <div id={`path-step-${s.id}-body`} className="space-y-3 px-3 pb-4 sm:px-4">
          <p className="text-base leading-relaxed text-ink">{L(s.how, s.how_el)}</p>
          <div className="rounded-xl bg-limestone p-3">
            <p className="text-sm font-semibold text-ink">{t("path.who")}</p>
            <p className="mt-0.5 text-sm leading-relaxed text-ink/85">{L(s.brings, s.brings_el)}</p>
          </div>
          {s.cuts && s.cuts.length > 0 && <Cuts cuts={s.cuts} />}
          {main && <div className="flex flex-wrap gap-3">{main}</div>}
          {jinius && a?.kind === "jinius" && <MarketplaceOffers query={a.query} max={1} />}
          {error && (
            <p role="alert" className="text-base font-medium text-shortfall">
              {error}
            </p>
          )}
        </div>
      )}
      {asking && a?.kind === "post" && (
        <ConfirmDialog
          body={L(a.confirm, a.confirm_el)}
          confirmLabel={t("ui.yes")}
          busy={busy}
          onConfirm={() => void run(a)}
          onCancel={() => setAsking(false)}
        >
          {s.cuts && s.cuts.some((c) => c.status === "open") && (
            <ul className="mt-3 grid gap-1 text-base text-ink">
              {s.cuts
                .filter((c) => c.status === "open")
                .map((c) => (
                  <li key={c.id} className="flex justify-between gap-3">
                    <span className="min-w-0 break-words">{L(c.title, c.title_el)}</span>
                    <span className="shrink-0 font-semibold tabular-nums">{money(c.monthly_cents, { precise: true })}</span>
                  </li>
                ))}
            </ul>
          )}
        </ConfirmDialog>
      )}
    </li>
  );
}

/** The cuts behind "free up €Y a month": three shown, the rest one tap away (no long lists). */
function Cuts({ cuts }: { cuts: NonNullable<PathStep["cuts"]> }) {
  const { t, lang } = useI18n();
  const money = useMoney();
  const [all, setAll] = useState(false);
  const shown = all ? cuts : cuts.slice(0, 3);
  return (
    <div>
      <p className="text-sm font-semibold text-ink">{t("path.cuts")}</p>
      <ul className="mt-1 divide-y divide-border" data-testid="path-cuts">
        {shown.map((c) => (
          <li key={c.id} className="flex flex-wrap items-center gap-x-3 gap-y-0.5 py-2 text-sm">
            <span className="rounded-full bg-accent px-2 py-0.5 text-xs font-semibold text-verdigris-deep">{t(c.source === "jinius" ? "path.source.jinius" : "path.source.pyxis")}</span>
            <span className={cn("min-w-0 flex-1 basis-40 break-words", c.status === "taken" ? "text-muted-foreground" : "text-ink")}>
              {lang === "el" ? c.title_el : c.title}
            </span>
            <span className="shrink-0 font-semibold text-ink tabular-nums">
              {c.status === "taken" ? (
                <span className="inline-flex items-center gap-1 text-verdigris-deep">
                  <Check aria-hidden className="size-4" />
                  {t("path.cut.taken")}
                </span>
              ) : (
                t("path.cut.month", { amount: money(c.monthly_cents, { precise: true }) })
              )}
            </span>
          </li>
        ))}
      </ul>
      {cuts.length > 3 && (
        <button type="button" className={btn.link} onClick={() => setAll(!all)}>
          {all ? t("list.showLess") : t("list.showMore", { count: cuts.length - 3 })}
        </button>
      )}
    </div>
  );
}
