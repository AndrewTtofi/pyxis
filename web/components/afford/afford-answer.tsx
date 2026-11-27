"use client";

import Link from "next/link";
import { forwardRef, useState } from "react";

import { AffordChart } from "@/components/afford/afford-chart";
import { Button } from "@/components/ui/button";
import { type AffordQuery, type AffordResult, type Alternative, type Verdict, affordApi } from "@/lib/afford-api";
import { formatDate, formatMoney } from "@/lib/format";
import { loansHref } from "@/lib/loans-api";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { FundingNudge } from "@/components/funding/funding-nudge";

const TONE: Record<Verdict, { box: string; head: string; chip: string }> = {
  yes: {
    box: "border-verdigris/40 bg-verdigris/5 shadow-[inset_4px_0_0_var(--verdigris)]",
    head: "text-verdigris-deep",
    chip: "bg-verdigris/10 text-verdigris-deep",
  },
  tight: {
    box: "border-carob/40 bg-carob-soft shadow-[inset_4px_0_0_var(--carob)]",
    head: "text-carob-deep",
    chip: "bg-carob-soft text-carob-deep",
  },
  no: {
    box: "border-shortfall/30 bg-shortfall-soft shadow-[inset_4px_0_0_var(--shortfall)]",
    head: "text-ink",
    chip: "bg-shortfall-soft text-ink",
  },
};

export function VerdictChip({ verdict, className }: { verdict: Verdict; className?: string }) {
  const { t } = useI18n();
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap", TONE[verdict].chip, className)}>
      <span
        aria-hidden
        className={cn("size-2 rounded-full", verdict === "yes" ? "bg-verdigris" : verdict === "tight" ? "bg-carob" : "bg-shortfall")}
      />
      {t(`afford.verdict.${verdict}`)}
    </span>
  );
}

export const AffordAnswer = forwardRef<HTMLHeadingElement, { result: AffordResult; onCheck: (q: AffordQuery) => void; busy: boolean }>(
  function AffordAnswer({ result: r, onCheck, busy }, headingRef) {
    const { t, lang, locale } = useI18n();
    const el = lang === "el";
    const money = (c: number) => formatMoney(c, locale);
    const tone = TONE[r.verdict];

    return (
      <div className="min-w-0 space-y-8">
        <section aria-labelledby="afford-verdict" className={cn("rounded-lg border p-5 sm:p-6", tone.box)}>
          <h2
            id="afford-verdict"
            ref={headingRef}
            tabIndex={-1}
            className={cn("text-3xl leading-tight font-bold outline-none sm:text-4xl", tone.head)}
          >
            {el ? r.headline_el : r.headline_en}
          </h2>
          <p className="mt-3 max-w-2xl text-base leading-relaxed text-ink sm:text-lg">{el ? r.detail_el : r.detail_en}</p>
          <ul className="mt-3 max-w-2xl space-y-1 text-sm text-muted-foreground">
            {(el ? r.reasons_el : r.reasons_en).map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>

          <dl className="mt-5 grid gap-x-8 gap-y-3 sm:grid-cols-3">
            <Stat label={t("afford.stat.now")} value={money(r.current_worst.cents)} sub={t("afford.stat.on", { date: formatDate(r.current_worst.date, locale) })} />
            <Stat label={t("afford.stat.with")} value={money(r.worst.cents)} sub={t("afford.stat.on", { date: formatDate(r.worst.date, locale) })} />
            <Stat
              label={t("afford.stat.floor")}
              value={money(r.floor_cents)}
              sub={r.buffer_cents >= r.floor_cents ? t("afford.stat.floorBuffer") : t("afford.stat.floorDefault")}
            />
          </dl>

          <AddToCashflow key={`${r.label}-${r.amount_cents}-${r.payments[0]?.date}-${r.instalments}`} result={r} />
          {/* €1,000 and up: Pyxis compares cash with a loan (app/funding). */}
          {r.amount_cents >= 100_000 && (
            <FundingNudge context="afford" label={r.label} amountCents={r.amount_cents} date={r.payments[0]?.date} className="mt-3" />
          )}
          {r.verdict !== "yes" && (
            <Link
              href={loansHref("business", { purpose: r.label, amount_cents: r.amount_cents })}
              className="mt-3 inline-flex min-h-11 items-center rounded-xl border border-border bg-card px-4 text-base font-semibold text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-verdigris"
            >
              {t("loans.entry.options")}
            </Link>
          )}
        </section>

        <section aria-labelledby="afford-chart-title">
          <h2 id="afford-chart-title" className="mb-3 text-lg font-semibold text-ink">
            {t("afford.chart.title")}
          </h2>
          <AffordChart result={r} />
        </section>

        {r.alternatives.length > 0 && (
          <section aria-labelledby="afford-alt-title">
            <h2 id="afford-alt-title" className="mb-3 text-lg font-semibold text-ink">
              {t("afford.alt.title")}
            </h2>
            <ul className="grid gap-3 sm:grid-cols-2">
              {r.alternatives.map((a) => (
                <AlternativeCard key={`${a.kind}-${a.start_date}-${a.instalments}-${a.amount_cents}`} alt={a} result={r} onCheck={onCheck} busy={busy} />
              ))}
            </ul>
          </section>
        )}
      </div>
    );
  },
);

function Stat({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="text-xl font-semibold tabular-nums text-ink">{value}</dd>
      <dd className="text-sm text-muted-foreground">{sub}</dd>
    </div>
  );
}

export function altText(a: Alternative, t: ReturnType<typeof useI18n>["t"], locale: string): string {
  const date = formatDate(a.start_date, locale);
  switch (a.kind) {
    case "split":
      return t("afford.alt.split", { n: a.instalments, each: formatMoney(a.instalment_cents, locale), date });
    case "later":
      return t("afford.alt.later", { date });
    case "smaller":
      return t("afford.alt.smaller", { amount: formatMoney(a.amount_cents, locale), date });
    case "financing":
      return t("afford.alt.financing", { amount: formatMoney(a.amount_cents, locale), date });
  }
}

function AlternativeCard({ alt, result, onCheck, busy }: { alt: Alternative; result: AffordResult; onCheck: (q: AffordQuery) => void; busy: boolean }) {
  const { t, locale } = useI18n();
  const text = altText(alt, t, locale);
  return (
    <li className="flex min-w-0 flex-col gap-3 rounded-lg border border-border bg-card p-4">
      <div className="flex flex-wrap items-center gap-2">
        <VerdictChip verdict={alt.verdict} />
        {alt.kind !== "financing" && (
          <span className="text-sm text-muted-foreground">{t("afford.alt.lowest", { amount: formatMoney(alt.worst_cents, locale) })}</span>
        )}
      </div>
      <p className="text-base font-medium break-words text-ink">{text}</p>
      <div className="mt-auto">
        {alt.kind === "financing" ? (
          <Link
            href="/financing"
            className="inline-flex min-h-11 items-center rounded-lg border border-border bg-background px-3 text-sm font-medium text-verdigris-deep hover:bg-muted"
          >
            {t("afford.alt.financingLink")}
          </Link>
        ) : (
          <Button
            variant="outline"
            size="lg"
            disabled={busy}
            aria-label={t("afford.alt.checkLabel", { text })}
            onClick={() =>
              onCheck({
                label: result.label,
                amount_cents: alt.amount_cents,
                start_date: alt.start_date,
                instalments: alt.instalments,
              })
            }
          >
            {t("afford.alt.check")}
          </Button>
        )}
      </div>
    </li>
  );
}

function AddToCashflow({ result }: { result: AffordResult }) {
  const { t, locale } = useI18n();
  const [state, setState] = useState<"idle" | "busy" | "done">("idle");
  const [error, setError] = useState("");
  const [added, setAdded] = useState(0);

  async function add() {
    setState("busy");
    setError("");
    try {
      const rows = await affordApi.addToCashflow(result);
      setAdded(rows.length);
      setState("done");
    } catch (e) {
      setError((e as Error).message);
      setState("idle");
    }
  }

  if (state === "done") {
    return (
      <div role="status" className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-border/70 pt-4">
        <p className="text-sm font-medium text-verdigris-deep">
          {added > 1 ? t("afford.add.doneMany", { n: added }) : t("afford.add.done")}
          {result.payments_beyond_horizon > 0 && (
            <span className="block font-normal text-muted-foreground">
              {t("afford.add.skipped", { n: result.payments_beyond_horizon, date: formatDate(result.horizon_end, locale) })}
            </span>
          )}
        </p>
        <Link
          href="/cashflow"
          className="inline-flex min-h-11 items-center rounded-lg bg-verdigris-deep px-3 text-sm font-medium text-white hover:bg-ink"
        >
          {t("afford.add.open")}
        </Link>
      </div>
    );
  }
  return (
    <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-border/70 pt-4">
      <Button variant="outline" size="lg" onClick={add} disabled={state === "busy"}>
        {state === "busy" ? t("afford.add.adding") : t("afford.add.button")}
      </Button>
      <p className="min-w-0 flex-1 basis-60 text-sm text-muted-foreground">{t("afford.add.hint")}</p>
      {error && (
        <p role="alert" className="w-full rounded-md bg-carob-soft px-3 py-2 text-sm text-ink">
          {error}
        </p>
      )}
    </div>
  );
}
