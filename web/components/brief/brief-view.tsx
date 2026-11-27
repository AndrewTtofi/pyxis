"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { BriefEmail, longDate } from "@/components/brief/brief-email";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { Button } from "@/components/ui/button";
import { type Brief, type BriefWeek, briefPath, fetchBriefText } from "@/lib/brief-api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

export function BriefView() {
  const { t, lang } = useI18n();
  // null = let the server pick the next brief to arrive
  const [week, setWeek] = useState<number | null>(null);
  const brief = useApi<Brief>(briefPath(lang, week));
  const data = brief.data;

  const { refresh } = brief;
  useEffect(() => {
    const onReset = () => void refresh();
    window.addEventListener("tameio:reset", onReset);
    return () => window.removeEventListener("tameio:reset", onReset);
  }, [refresh]);

  return (
    <>
      <PageHeader title={t("brief.title")} subtitle={t("brief.subtitle")} />

      {data && <WeekPicker weeks={data.weeks} selected={data.week.offset} busy={brief.loading} onSelect={setWeek} />}

      {brief.error && !data && <LoadError error={brief.error} onRetry={brief.refresh} />}

      {!data && !brief.error && (
        <div aria-live="polite" className="space-y-4">
          <p className="text-sm text-muted-foreground">{t("brief.loading")}</p>
          <Skeleton className="h-10 w-full max-w-md" />
          <Skeleton className="h-[32rem] w-full max-w-3xl" />
        </div>
      )}

      {data && (
        <div className="mt-6 grid min-w-0 gap-6 lg:grid-cols-[minmax(0,1fr)_18rem] xl:gap-10">
          <div className={cn("min-w-0 max-w-3xl transition-opacity", brief.loading && "opacity-60")} aria-busy={brief.loading}>
            {brief.error && (
              <div className="mb-4">
                <LoadError error={brief.error} onRetry={brief.refresh} />
              </div>
            )}
            {data.week.sent && (
              <p className="mb-4 rounded-lg border border-border bg-card px-4 py-3 text-sm text-muted-foreground">
                {t("brief.sentNote")}
              </p>
            )}
            <BriefEmail brief={data} />
          </div>
          <SideNotes brief={data} week={week} />
        </div>
      )}
    </>
  );
}

function WeekPicker({
  weeks,
  selected,
  busy,
  onSelect,
}: {
  weeks: BriefWeek[];
  selected: number;
  busy: boolean;
  onSelect: (offset: number) => void;
}) {
  const { t } = useI18n();
  return (
    <div role="group" aria-label={t("brief.weeks")} className="flex flex-wrap gap-2">
      {weeks.map((w) => {
        const active = w.offset === selected;
        return (
          <button
            key={w.offset}
            type="button"
            aria-pressed={active}
            disabled={busy && !active}
            onClick={() => onSelect(w.offset)}
            className={cn(
              "flex min-h-12 min-w-0 flex-col items-start justify-center rounded-lg border px-3 py-1.5 text-left transition-colors",
              "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-60",
              active ? "border-ink bg-ink text-white" : "border-border bg-card text-ink hover:bg-muted",
            )}
          >
            <span className="text-sm font-medium">{w.label}</span>
            <span className={cn("text-xs", active ? "text-white/80" : "text-muted-foreground")}>{w.range}</span>
          </button>
        );
      })}
    </div>
  );
}

function SideNotes({ brief, week }: { brief: Brief; week: number | null }) {
  const { t, lang, locale } = useI18n();
  const [copy, setCopy] = useState<"idle" | "done" | "failed">("idle");
  const d = brief.delivery;
  const when = longDate(brief.week.send_date, locale);

  async function copyText() {
    try {
      const text = await fetchBriefText(lang, week ?? brief.week.offset);
      await navigator.clipboard.writeText(text);
      setCopy("done");
    } catch {
      setCopy("failed");
    }
    window.setTimeout(() => setCopy("idle"), 3000);
  }

  return (
    <aside className="min-w-0 space-y-4 lg:pt-0">
      <div className="rounded-xl bg-card p-4 ring-1 ring-foreground/10">
        <h2 className="text-sm font-semibold text-ink">{t("brief.delivery.title")}</h2>
        <p className="mt-2 text-sm font-medium text-ink">
          {!d.enabled
            ? t("brief.delivery.off")
            : brief.week.sent
              ? t("brief.sentOn", { date: when })
              : t("brief.arrivesOn", { date: when, time: d.time })}
        </p>
        <p className="mt-1 break-words text-sm text-muted-foreground">{d.summary}</p>
        <p className="mt-3 text-sm text-muted-foreground">{t("brief.delivery.demo")}</p>
        <div className="mt-3 flex flex-col items-start gap-2">
          <Button variant="outline" onClick={copyText} className="min-h-9">
            {t("brief.copy")}
          </Button>
          <p aria-live="polite" className="text-sm text-verdigris-deep">
            {copy === "done" ? t("brief.copied") : copy === "failed" ? t("brief.copyFailed") : ""}
          </p>
          <Link
            href="/settings"
            className="inline-flex min-h-8 items-center rounded-sm text-sm font-medium text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
          >
            {t("brief.delivery.settings")}
          </Link>
        </div>
      </div>
      <div className="rounded-xl border border-dashed border-border p-4">
        <h2 className="text-sm font-semibold text-ink">{t("brief.how.title")}</h2>
        <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{t("brief.how.body")}</p>
      </div>
    </aside>
  );
}
