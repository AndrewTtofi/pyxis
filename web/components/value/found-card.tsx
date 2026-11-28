"use client";

import { ArrowRight, PiggyBank } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { btn } from "@/components/personal/ui";
import { MoreDetails } from "@/components/ui/decision";
import { formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";
import { type Value, type ValueItem, valuePath, type ValueWorkspace } from "@/lib/value-api";

const SETTLE_MS = 700;
const seenKey = (ws: ValueWorkspace) => `pyxis.valueSeen.${ws}`;

function readSeen(ws: ValueWorkspace): number | null {
  try {
    const v = window.localStorage.getItem(seenKey(ws));
    return v == null ? null : Number(v);
  } catch {
    return null;
  }
}

function writeSeen(ws: ValueWorkspace, cents: number) {
  try {
    window.localStorage.setItem(seenKey(ws), String(cents));
  } catch {
    // private mode: the count simply doesn't animate next time
  }
}

/** The found amount, counting up from what the owner last saw, only when it changed (and never with reduced motion). */
function useSettle(ws: ValueWorkspace, target: number | undefined): number | undefined {
  const [shown, setShown] = useState<number | undefined>(undefined);
  const frame = useRef(0);
  useEffect(() => {
    if (target == null) return;
    const from = readSeen(ws);
    writeSeen(ws, target);
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (from == null || from === target || reduce) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- show the settled figure straight away
      setShown(target);
      return;
    }
    const start = performance.now();
    const step = (now: number) => {
      const p = Math.min(1, (now - start) / SETTLE_MS);
      const eased = 1 - (1 - p) ** 3;
      setShown(Math.round(from + (target - from) * eased));
      if (p < 1) frame.current = requestAnimationFrame(step);
    };
    frame.current = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame.current);
  }, [ws, target]);
  return shown;
}

/**
 * "Pyxis has found you €2,664 a year": the money from what the owner said yes to, and what more is waiting.
 * Compact (two lines); what's counted sits behind "See what's counted". Every euro comes from GET /value.
 */
export function FoundCard({ workspace, className }: { workspace: ValueWorkspace; className?: string }) {
  const { t, lang, locale } = useI18n();
  const { data } = useApi<Value>(valuePath(workspace));
  const shown = useSettle(workspace, data?.found_year_cents);
  if (!data) return null;
  const money = (c: number) => formatMoney(c, locale);
  const found = data.found_year_cents > 0;
  const label = (i: { label: string; label_el: string }) => (lang === "el" ? i.label_el || i.label : i.label);
  const waitingKey: keyof Messages = found
    ? data.waiting_count === 1
      ? "value.waitingOne"
      : "value.waiting"
    : data.waiting_count === 1
      ? "value.waitingFirstOne"
      : "value.waitingFirst";

  return (
    <section
      aria-label={t("value.label")}
      data-testid={`value-card-${workspace}`}
      className={cn("rounded-2xl border border-verdigris/40 bg-verdigris/5 px-4 py-3 sm:px-5", className)}
    >
      <div className="flex items-start gap-3">
        <PiggyBank aria-hidden className="mt-0.5 size-6 shrink-0 text-verdigris-deep" />
        <div className="min-w-0 flex-1">
          <p className="text-lg leading-snug font-semibold text-ink" data-testid="value-found" aria-live="polite">
            {found ? (
              <FoundLine text={t("value.found", { amount: "\u0000" })} amount={money(shown ?? data.found_year_cents)} final={money(data.found_year_cents)} />
            ) : (
              t("value.empty")
            )}
          </p>
          <div className="flex flex-wrap items-center gap-x-5">
            {data.waiting_count > 0 && data.next && (
              <Link href={data.next.href} className={cn(btn.link, "min-h-11 text-base")} data-testid="value-waiting">
                {t(waitingKey, { count: data.waiting_count, amount: money(data.waiting_cents) })}
                <ArrowRight aria-hidden className="size-4 shrink-0" />
              </Link>
            )}
            {found && (
              <MoreDetails summary={t("value.details")} testId="value-details">
                <ul className="flex flex-col gap-1.5 pb-1 text-base text-ink">
                  {data.items.map((i) => (
                    <Row key={`${i.source}:${i.ref}`} item={i} label={label(i)} money={money} />
                  ))}
                </ul>
                {data.sooner_cents > 0 && <p className="mt-2 text-base text-muted-foreground">{t("value.sooner", { amount: money(data.sooner_cents) })}</p>}
                <p className="mt-2 text-base text-muted-foreground">{lang === "el" ? data.explain_el : data.explain}</p>
              </MoreDetails>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}

/** The sentence with the amount in bold; screen readers get the settled figure only (no counting). */
function FoundLine({ text, amount, final }: { text: string; amount: string; final: string }) {
  const [before, after] = text.split("\u0000");
  return (
    <>
      <span aria-hidden>
        {before}
        <span className="text-verdigris-deep tabular-nums">{amount}</span>
        {after}
      </span>
      <span className="sr-only">
        {before}
        {final}
        {after}
      </span>
    </>
  );
}

function Row({ item, label, money }: { item: ValueItem; label: string; money: (c: number) => string }) {
  const { t } = useI18n();
  const amount = item.source === "plan" ? money(item.yearly_cents) : t("value.perYear", { amount: money(item.yearly_cents) });
  return (
    <li className="flex flex-wrap items-baseline justify-between gap-x-3">
      <Link href={item.href} className="min-w-0 underline-offset-4 hover:underline">
        {label}
      </Link>
      <span className="text-muted-foreground">
        <span className="font-semibold text-ink tabular-nums">{amount}</span> · {t(`value.kind.${item.kind}` as keyof Messages)}
        {item.basis !== "exact" && <>, {t(`value.basis.${item.basis}` as keyof Messages)}</>}
      </span>
    </li>
  );
}
