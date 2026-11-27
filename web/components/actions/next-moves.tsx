"use client";

import {
  BellRing,
  CalendarClock,
  ChartLine,
  Coins,
  FileCheck,
  Landmark,
  Layers,
  ListChecks,
  PiggyBank,
  Receipt,
  Repeat,
  Store,
  Tags,
  TrendingUp,
  UserPlus,
  Users,
  Zap,
} from "lucide-react";
import { useCallback, useEffect, useId, useState } from "react";

import { DecisionCard } from "@/components/ui/decision";

import { ALERTS_REFRESH_EVENT } from "@/components/alerts/types";
import { btn } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { type NextAction, type NextActions, type Workspace, nextActionsPath } from "@/lib/actions-api";
import { api } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { DATA_CHANGED_EVENT, useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

// Icon + colour + words together: each move shows what it is (icon), who provides it (colour and name).
const PARTNER_STYLE: Record<NextAction["partner"], { tile: string; text: string }> = {
  boc: { tile: "bg-accent text-verdigris-deep", text: "text-verdigris-deep" },
  jinius: { tile: "bg-carob-soft text-carob-deep", text: "text-carob-deep" },
  jcc: { tile: "bg-muted text-ink", text: "text-ink" },
  city: { tile: "bg-muted text-muted-foreground", text: "text-muted-foreground" },
};

function MoveIcon({ action: a }: { action: NextAction }) {
  const p = { className: "size-5", strokeWidth: 2, "aria-hidden": true } as const;
  switch (a.kind) {
    case "plan":
      return <ListChecks {...p} />;
    case "free_fix":
      return a.partner === "jcc" ? <BellRing {...p} /> : <CalendarClock {...p} />;
    case "bridge":
      return <Landmark {...p} />;
    case "growth_loan":
      return <TrendingUp {...p} />;
    case "batch":
      return <Layers {...p} />;
    case "payroll":
      return <Users {...p} />;
    case "utility":
      return <Zap {...p} />;
    case "einvoice":
      return <FileCheck {...p} />;
    case "invite":
      return <UserPlus {...p} />;
    case "shop":
      return <Store {...p} />;
    case "tender":
      return <Tags {...p} />;
    case "idle_cash":
      return <PiggyBank {...p} />;
    case "round_up":
      return <Coins {...p} />;
    case "standing_order":
      return <Repeat {...p} />;
    case "bill":
      return <Receipt {...p} />;
    default:
      return <ChartLine {...p} />;
  }
}

const NOT_NOW_KEY = "pyxis.moves.notNow";

/** Moves the customer put aside with "Not now" (this device, today only). */
export function useNotNow() {
  const [hidden, setHidden] = useState<string[]>([]);
  useEffect(() => {
    try {
      const raw = JSON.parse(localStorage.getItem(NOT_NOW_KEY) ?? "{}") as { day?: string; ids?: string[] };
      // eslint-disable-next-line react-hooks/set-state-in-effect -- read the device's choice once on arrival
      if (raw.day === new Date().toDateString()) setHidden(raw.ids ?? []);
    } catch {
      /* storage blocked: show everything */
    }
  }, []);
  const hide = useCallback((id: string) => {
    setHidden((prev) => {
      const ids = [...new Set([...prev, id])];
      try {
        localStorage.setItem(NOT_NOW_KEY, JSON.stringify({ day: new Date().toDateString(), ids }));
      } catch {
        /* storage blocked: hidden until the page reloads */
      }
      return ids;
    });
  }, []);
  return { hidden, hide };
}

/**
 * The customer's next best moves: Bank of Cyprus, Jinius and JCC steps ranked by what they are worth to
 * the customer now (GET /actions/next). One big button per move; it asks "Yes, do it?" with the amount,
 * then calls the existing endpoint (funds check and audit log). "Not now" puts a move aside for today.
 */
export function NextMoves({
  workspace,
  filter,
  shown = 3,
  title,
  subtitle,
  testId = "next-moves",
  className,
  hideWhenEmpty = false,
  data: given,
  bare = false,
  notNow,
}: {
  workspace: Workspace;
  filter?: (a: NextAction) => boolean;
  shown?: number;
  title?: string;
  subtitle?: string;
  testId?: string;
  className?: string;
  hideWhenEmpty?: boolean;
  /** Already-fetched moves (the caller shows a count); skips this component's own request. */
  data?: NextActions;
  /** Only the list: the caller supplies the heading (Home's tabs). */
  bare?: boolean;
  /** Shared "Not now" state, when the caller also counts the moves. */
  notNow?: ReturnType<typeof useNotNow>;
}) {
  const { t, lang } = useI18n();
  const headingId = useId();
  const own = useApi<NextActions>(given ? null : nextActionsPath(workspace, lang));
  const data = given ?? own.data;
  const error = given ? undefined : own.error;
  const [expanded, setExpanded] = useState(false);
  const [doneNote, setDoneNote] = useState("");
  const ownNotNow = useNotNow();
  const { hidden, hide } = notNow ?? ownNotNow;

  const actions = (data?.actions ?? []).filter((a) => (filter ? filter(a) : true) && !hidden.includes(a.id));
  if (error && !data) return null; // a quiet extra: the page works without it
  if (data && actions.length === 0 && hideWhenEmpty) return null;

  const visible = expanded ? actions : actions.slice(0, shown);
  const more = actions.length - shown;

  return (
    <section aria-labelledby={bare ? undefined : headingId} className={cn("min-w-0", className)} data-testid={testId}>
      <div className={cn("mb-3", bare && "hidden")}>
        <h2 id={headingId} className="text-lg font-semibold text-ink">
          {title ?? t("moves.title")}
        </h2>
        {subtitle !== "" && <p className="mt-0.5 text-base text-muted-foreground">{subtitle ?? t("moves.subtitle")}</p>}
      </div>
      {!data ? (
        <div role="status" aria-busy="true" aria-label={t("moves.loading")} className="flex flex-col gap-2">
          <Skeleton className="h-24 rounded-2xl" />
          <Skeleton className="h-24 rounded-2xl" />
        </div>
      ) : actions.length === 0 ? (
        <p className="rounded-2xl border border-border bg-card p-5 text-base leading-relaxed text-muted-foreground">{t("moves.none")}</p>
      ) : (
        <div>
          <ol aria-label={t("moves.listLabel")} className="flex flex-col gap-3">
            {visible.map((a) => (
              <MoveRow key={a.id} action={a} onDone={setDoneNote} onNotNow={() => hide(a.id)} />
            ))}
          </ol>
          {more > 0 && (
            <p className="mt-2">
              <button type="button" className={cn(btn.link, "min-h-11 text-base")} aria-expanded={expanded} onClick={() => setExpanded((v) => !v)}>
                {expanded ? t("moves.less") : t("moves.more", { count: more })}
              </button>
            </p>
          )}
        </div>
      )}
      <p role="status" aria-live="polite" className="sr-only">
        {doneNote}
      </p>
    </section>
  );
}

function MoveRow({ action: a, onDone, onNotNow }: { action: NextAction; onDone: (note: string) => void; onNotNow: () => void }) {
  const { t, locale } = useI18n();
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");
  const style = PARTNER_STYLE[a.partner];

  const run = async () => {
    if (!a.path) return;
    setError("");
    try {
      if (a.method === "PUT") await api.put(a.path, a.body ?? {});
      else if (a.method === "DELETE") await api.delete(a.path);
      else await api.post(a.path, a.body ?? undefined);
      setDone(true);
      onDone(a.done);
      // Every number can move after an action; the list refetches and this move leaves it.
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
      window.dispatchEvent(new Event(ALERTS_REFRESH_EVENT));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const source = [t(`moves.partner.${a.partner}` as keyof Messages), a.due_date ? t("moves.due", { date: formatDate(a.due_date, locale) }) : null]
    .filter(Boolean)
    .join(", ");

  return (
    <li data-testid="next-move" data-action-id={a.id} className="min-w-0">
      <DecisionCard
        as="div"
        source={source}
        title={a.title}
        why={
          <>
            {a.benefit_label && (
              <span className={cn("flex items-center gap-2 font-semibold tabular-nums", style.text)} data-testid="next-move-benefit">
                <span aria-hidden className={cn("inline-flex size-8 shrink-0 items-center justify-center rounded-lg", style.tile)}>
                  <MoveIcon action={a} />
                </span>
                {a.benefit_label}
              </span>
            )}
            {error && (
              <span role="alert" className="mt-1 block text-shortfall">
                {t("moves.failed", { reason: error })}
              </span>
            )}
          </>
        }
        primary={
          a.href
            ? { label: a.cta, href: a.href }
            : {
                label: a.cta,
                onClick: run,
                confirm: (
                  <>
                    <span className="block font-semibold">{a.title}</span>
                    {a.amount_cents != null && <span className="block">{t("moves.amount", { amount: formatMoney(a.amount_cents, locale) })}</span>}
                    <span className="mt-2 block text-base text-muted-foreground">{t("moves.confirmNote")}</span>
                  </>
                ),
              }
        }
        secondary={{ onClick: onNotNow, ariaLabel: t("moves.notNowLabel", { title: a.title }) }}
        details={<p className="max-w-prose text-base leading-relaxed text-ink">{a.why}</p>}
        done={done ? a.done : undefined}
      />
    </li>
  );
}
