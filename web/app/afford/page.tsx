"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { AffordAnswer } from "@/components/afford/afford-answer";
import { AffordForm, type Draft, draftFromQuery, Suggestions } from "@/components/afford/afford-form";
import { AffordHistory, type HistoryItem } from "@/components/afford/afford-history";
import { AppShell, PageHeader, useShell } from "@/components/app-shell";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { type AffordQuery, type AffordResult, affordApi, dayOfMonthAhead } from "@/lib/afford-api";
import type { Forecast } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <PageHeader title={t("afford.title")} subtitle={t("afford.subtitle")} />
      <AffordPage />
    </AppShell>
  );
}

function AffordPage() {
  const { t, locale } = useI18n();
  const { connection } = useShell();
  // Only "today" is needed from the forecast (the demo date is pinned server-side).
  const fc = useApi<Forecast>(connection?.connected ? "/forecast" : null);
  const today = fc.data?.summary.today;

  const [draft, setDraft] = useState<Draft | null>(null);
  const [result, setResult] = useState<AffordResult | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [busy, setBusy] = useState(false);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const seq = useRef(0);
  const lastQuery = useRef<AffordQuery | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const { refresh } = fc;

  useEffect(() => {
    const onReset = () => {
      setResult(null);
      setHistory([]);
      void refresh();
    };
    window.addEventListener("tameio:reset", onReset);
    return () => window.removeEventListener("tameio:reset", onReset);
  }, [refresh]);

  const check = useCallback(
    async (q: AffordQuery) => {
      const id = ++seq.current;
      lastQuery.current = q;
      setBusy(true);
      setError(null);
      setDraft(draftFromQuery(q, locale));
      try {
        const r = await affordApi.check(q);
        if (id !== seq.current) return;
        setResult(r);
        setHistory((h) => [{ id, query: q, verdict: r.verdict }, ...h.filter((x) => JSON.stringify(x.query) !== JSON.stringify(q))].slice(0, 8));
        requestAnimationFrame(() => heading.current?.focus({ preventScroll: window.innerWidth >= 1024 }));
      } catch (e) {
        if (id === seq.current) setError(e as Error);
      } finally {
        if (id === seq.current) setBusy(false);
      }
    },
    [locale],
  );

  if (fc.error && !fc.data) return <LoadError error={fc.error} onRetry={refresh} />;
  if (!today) {
    return (
      <div className="grid gap-8 lg:grid-cols-[minmax(0,24rem)_minmax(0,1fr)]" aria-busy="true">
        <Skeleton className="h-96" />
        <Skeleton className="h-96" />
      </div>
    );
  }

  const current: Draft = draft ?? {
    label: "",
    amount: "",
    mode: "once",
    count: 3,
    date: dayOfMonthAhead(today, 1, 15),
  };

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,24rem)_minmax(0,1fr)] lg:gap-8">
      <div className="min-w-0 space-y-8">
        <AffordForm today={today} draft={current} onDraft={setDraft} onCheck={check} busy={busy} />
        <Suggestions today={today} onPick={check} busy={busy} />
        <AffordHistory items={history} onCheck={check} busy={busy} />
      </div>
      <div className="min-w-0" aria-busy={busy}>
        {error && (
          <div className="mb-4">
            <LoadError error={error} onRetry={() => lastQuery.current && void check(lastQuery.current)} />
          </div>
        )}
        {result ? (
          <div className={busy ? "opacity-60 transition-opacity" : undefined}>
            <AffordAnswer ref={heading} result={result} onCheck={check} busy={busy} />
          </div>
        ) : busy ? (
          <Skeleton className="h-96" />
        ) : (
          !error && (
            <div className="rounded-lg border border-dashed border-border p-6 sm:p-8">
              <h2 className="text-xl font-semibold text-ink">{t("afford.empty.title")}</h2>
              <p className="mt-2 max-w-xl text-muted-foreground">{t("afford.empty.body")}</p>
            </div>
          )
        )}
      </div>
    </div>
  );
}
