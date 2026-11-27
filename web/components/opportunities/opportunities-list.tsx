"use client";

import { ArrowRight, Inbox } from "lucide-react";
import Link from "next/link";
import { useEffect } from "react";

import { JiniusMockBadge } from "@/components/jinius/mock-badge";
import { btn } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { ShowMore } from "@/components/ui/show-more";
import { useI18n } from "@/lib/i18n";
import { OPPORTUNITIES_PATH, type OpportunitiesResponse } from "@/lib/opportunities-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { OpportunityCard } from "./opportunity-card";

const POLL_MS = 2500;

/** Refetch while Jinius is checking something, so its answer appears by itself. */
function usePollWhileWaiting(data: OpportunitiesResponse | undefined, refresh: () => Promise<void>) {
  const waiting = data?.waiting ?? 0;
  useEffect(() => {
    if (!waiting) return;
    const timer = window.setInterval(() => void refresh(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [waiting, refresh]);
}

/** Opportunities on the Jinius page: shown to the owner first. */
export function OpportunitiesSection({ className }: { className?: string }) {
  const { t } = useI18n();
  const { data, error, refresh } = useApi<OpportunitiesResponse>(OPPORTUNITIES_PATH);
  usePollWhileWaiting(data, refresh);
  if (error && !data) return null; // no bank connection yet: the page shows its own state
  // Soonest reply-by first, and a card keeps its place when its status changes (so it stays on screen).
  const live = (data?.items.filter((o) => o.status !== "dismissed" && o.status !== "expired") ?? []).sort(
    (a, b) => a.expires_on.localeCompare(b.expires_on) || a.id.localeCompare(b.id),
  );
  return (
    <section id="opportunities" aria-labelledby="opps-title" className={cn("min-w-0 scroll-mt-24", className)}>
      <div className="mb-1 flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 id="opps-title" className="text-lg font-semibold text-ink">
          {t("opps.title")}
        </h2>
        <JiniusMockBadge />
      </div>
      <p className="mb-3 text-base text-muted-foreground">{t("opps.subtitle")}</p>
      {!data ? (
        <Skeleton className="h-48 rounded-2xl" />
      ) : live.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("opps.empty")}</p>
      ) : (
        // Two at a time, so the page stays short.
        <ShowMore
          items={live}
          pageSize={2}
          getKey={(o) => o.id}
          className="grid gap-3"
          label={t("opps.title")}
          render={(o) => <OpportunityCard o={o} onChanged={refresh} />}
        />
      )}
    </section>
  );
}

/** The compact Home view (inside Home's tabs): the most urgent opportunity, with its one main button. */
export function HomeOpportunities({ bare = false }: { bare?: boolean }) {
  const { t } = useI18n();
  const { data, error, refresh } = useApi<OpportunitiesResponse>(OPPORTUNITIES_PATH);
  usePollWhileWaiting(data, refresh);
  if (error || !data) return null;
  const live = data.items.filter((o) => !["dismissed", "expired", "won", "declined"].includes(o.status));
  return (
    <section aria-labelledby={bare ? undefined : "home-opps-title"} aria-label={bare ? t("opps.homeTitle") : undefined} className="min-w-0" data-testid="home-opportunities">
      {!bare && (
        <h2 id="home-opps-title" className="mb-3 flex items-center gap-2 text-lg font-semibold text-ink">
          <Inbox aria-hidden className="size-5 text-verdigris-deep" />
          {t("opps.homeTitle")}
        </h2>
      )}
      {live.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("opps.homeNone")}</p>
      ) : (
        <ul className="grid gap-3">
          <OpportunityCard o={live[0]} onChanged={refresh} compact />
        </ul>
      )}
      <Link href="/jinius#opportunities" className={cn(btn.link, "mt-3")}>
        {live.length > 1 ? `${t("opps.homeAll")} (${live.length})` : t("opps.homeAll")}
        <ArrowRight aria-hidden className="size-4" />
      </Link>
    </section>
  );
}
