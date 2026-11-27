"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { HouseholdBills } from "@/components/banking/household-bills";
import { PersonalBriefing } from "@/components/home/personal-home";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { MobileDisclosure } from "@/components/ui/mobile-disclosure";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { pick, type PersonalOverview } from "@/lib/personal-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { CategoryBars } from "./category-bars";
import { btn, Panel, useMoney } from "./ui";

function UpcomingPanel({ data }: { data: PersonalOverview }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  return (
    <Panel title={t("p.upcoming.title")} subtitle={t("p.upcoming.subtitle")}>
      {data.upcoming.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("p.upcoming.empty")}</p>
      ) : (
        <ul className="divide-y divide-border">
          {data.upcoming.slice(0, 5).map((u, i) => (
            <li key={`${u.date}-${i}`} className="flex items-center gap-3 py-2.5">
              <span className="w-14 shrink-0 text-xs font-medium text-muted-foreground">{formatDate(u.date, locale)}</span>
              <span className="min-w-0 flex-1 truncate text-sm text-ink">{pick(u, "label", lang)}</span>
              <span className={cn("shrink-0 text-sm font-semibold tabular-nums", u.amount_cents > 0 ? "text-verdigris-deep" : "text-ink")}>
                {money(u.amount_cents, { sign: u.amount_cents > 0, precise: true })}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

export function PersonalOverviewView() {
  const { t } = useI18n();
  const overview = useApi<PersonalOverview>("/personal/overview");
  const data = overview.data;

  if (overview.error && !data) {
    return (
      <div className="pt-8">
        <LoadError error={overview.error} onRetry={overview.refresh} />
      </div>
    );
  }
  if (!data) {
    return (
      <div className="flex flex-col gap-6 pt-8" aria-busy="true" aria-label={t("p.loading")}>
        <Skeleton className="h-64 rounded-3xl" />
        <div className="grid gap-6 xl:grid-cols-3">
          <Skeleton className="h-52 rounded-2xl" />
          <Skeleton className="h-52 rounded-2xl" />
          <Skeleton className="h-52 rounded-2xl" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-8">
      <PersonalBriefing data={data} />
      <HouseholdBills />
      <MobileDisclosure
        summary={t("home.p.details")}
        desktopTitle={<h2 className="sr-only">{t("home.p.details")}</h2>}
      >
        <div className="mt-3 grid gap-6 sm:mt-0 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
          <Panel
            title={t("p.categories.title")}
            subtitle={t("p.categories.subtitle")}
            action={
              <Link href="/personal/spending" className={btn.link}>
                {t("p.tx.all")}
                <ArrowRight aria-hidden className="size-4" />
              </Link>
            }
          >
            <CategoryBars categories={data.categories.slice(0, 6)} />
          </Panel>
          <UpcomingPanel data={data} />
        </div>
      </MobileDisclosure>
    </div>
  );
}
