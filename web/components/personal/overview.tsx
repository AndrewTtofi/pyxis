"use client";

import { ArrowRight, CreditCard, Landmark, PiggyBank, Sparkles, TrendingUp, Wallet, type LucideIcon } from "lucide-react";
import Link from "next/link";

import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { pick, type AccountKind, type PersonalOverview, type PersonalTransaction } from "@/lib/personal-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { CategoryBars } from "./category-bars";
import { TransactionList } from "./transactions";
import { btn, Panel, useMoney, monthName } from "./ui";

const ACCOUNT_ICON: Record<AccountKind, LucideIcon> = {
  current: Wallet,
  savings: PiggyBank,
  card: CreditCard,
  investment: TrendingUp,
};

function greetingKey(named = true): keyof Messages {
  const h = new Date().getHours();
  const key = h < 12 ? "p.greeting.morning" : h < 18 ? "p.greeting.afternoon" : "p.greeting.evening";
  return (named ? key : `${key}Anon`) as keyof Messages;
}

/** The signature block: what Maria has, like the first screen of a banking app. */
function BalanceHero({ data }: { data: PersonalOverview }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  return (
    <section
      aria-labelledby="p-greeting"
      className="relative overflow-hidden rounded-3xl bg-ink p-6 text-white sm:p-8"
    >
      {/* Light on water: two soft discs, decoration only */}
      <div aria-hidden className="pointer-events-none absolute -top-24 -right-16 size-80 rounded-full bg-sea/12" />
      <div aria-hidden className="pointer-events-none absolute -bottom-32 right-40 size-72 rounded-full bg-verdigris/20" />

      <div className="relative grid gap-8 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)] xl:items-end">
        <div className="min-w-0">
          <h1 id="p-greeting" className="text-lg font-medium text-white/80">
            {t(greetingKey(!!data.person.first_name), { name: data.person.first_name })}
          </h1>
          {data.data_until && <p className="mt-1 text-xs text-white/75">{t("p.dataUntil", { date: formatDate(data.data_until, locale) })}</p>}
          <p className="mt-6 text-sm text-white/75">{t("p.netWorth")}</p>
          <p className="mt-1 text-4xl font-semibold tracking-tight tabular-nums sm:text-5xl">{money(data.net_worth_cents, { precise: true })}</p>
        </div>

        <div>
          <h2 className="sr-only">{t("p.accounts")}</h2>
          <ul className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] gap-3">
            {data.accounts.map((a) => {
              const Icon = ACCOUNT_ICON[a.kind] ?? Landmark;
              return (
                <li key={a.id} className="min-w-0 rounded-2xl bg-white/8 p-4 ring-1 ring-white/10">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-xs font-medium text-white/75">{t(`p.kind.${a.kind}` as keyof Messages)}</span>
                    <Icon aria-hidden className="size-4 shrink-0 text-sea" strokeWidth={1.8} />
                  </div>
                  <p className="mt-3 truncate text-sm font-medium">{pick(a, "name", lang)}</p>
                  <p className={cn("mt-0.5 text-xl font-semibold tabular-nums", a.balance_cents < 0 && "text-[#ffb4b4]")}>
                    {money(a.balance_cents, { precise: true })}
                  </p>
                  <p className="mt-1 truncate text-xs text-white/75">{a.iban_masked}</p>
                </li>
              );
            })}
          </ul>
        </div>
      </div>
    </section>
  );
}

function MonthPanel({ data }: { data: PersonalOverview }) {
  const { t, locale } = useI18n();
  const money = useMoney();
  const m = data.month;
  const rows: { label: keyof Messages; cents: number; tone: string }[] = [
    { label: "p.month.in", cents: m.income_cents, tone: "text-verdigris-deep" },
    { label: "p.month.out", cents: -Math.abs(m.spent_cents), tone: "text-ink" },
    { label: "p.month.saved", cents: m.saved_cents, tone: m.saved_cents < 0 ? "text-shortfall" : "text-ink" },
  ];
  const spentShare = m.income_cents > 0 ? Math.min(100, (Math.abs(m.spent_cents) / m.income_cents) * 100) : 100;
  return (
    <Panel title={t("p.month.title")} subtitle={t("p.month.subtitle", { days: m.days_left, month: monthName(m.label, locale) })}>
      <dl className="grid grid-cols-3 gap-3">
        {rows.map((r) => (
          <div key={r.label} className="min-w-0">
            <dt className="truncate text-xs text-muted-foreground">{t(r.label)}</dt>
            <dd className={cn("mt-1 truncate text-lg font-semibold tabular-nums sm:text-xl", r.tone)}>
              {money(r.cents, { sign: r.label !== "p.month.out" && r.cents !== 0 })}
            </dd>
          </div>
        ))}
      </dl>
      <div className="mt-5 flex h-3 overflow-hidden rounded-full bg-verdigris/25" aria-hidden>
        <div className="h-full rounded-full bg-ink" style={{ width: `${spentShare}%` }} />
      </div>
      <p className="mt-3 text-sm text-muted-foreground">
        {m.saved_cents >= 0 ? t("p.month.rate", { pct: Math.round(m.savings_rate_pct) }) : t("p.month.rateLow")}
      </p>
    </Panel>
  );
}

function InsightsPanel({ data }: { data: PersonalOverview }) {
  const { t, lang } = useI18n();
  const money = useMoney();
  const total = data.insights.reduce((s, i) => s + i.yearly_saving_cents, 0);
  return (
    <Panel className="border-verdigris/30 bg-accent">
      <div className="flex items-start gap-3">
        <span aria-hidden className="grid size-9 shrink-0 place-items-center rounded-xl bg-verdigris-deep text-white">
          <Sparkles className="size-4.5" strokeWidth={1.8} />
        </span>
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-ink">{t("p.insights.title")}</h2>
          {data.insights.length > 0 && (
            <p className="mt-0.5 text-sm text-ink/75">{t("p.insights.total", { amount: money(total) })}</p>
          )}
        </div>
      </div>
      {data.insights.length === 0 ? (
        <p className="mt-4 text-sm text-ink/75">{t("p.insights.empty")}</p>
      ) : (
        <>
          <ul className="mt-4 divide-y divide-verdigris/15">
            {data.insights.map((i) => (
              <li key={i.id} className="flex items-baseline justify-between gap-4 py-2.5">
                <span className="min-w-0 text-sm text-ink">{pick(i, "title", lang)}</span>
                <span className="shrink-0 text-sm font-semibold text-verdigris-deep tabular-nums">
                  {t("p.insights.perYear", { amount: money(i.yearly_saving_cents) })}
                </span>
              </li>
            ))}
          </ul>
          <Link href="/personal/save" className={cn(btn.primary, "mt-4 w-full sm:w-auto")}>
            {t("p.insights.review")}
            <ArrowRight aria-hidden className="size-4" />
          </Link>
        </>
      )}
    </Panel>
  );
}

function UpcomingPanel({ data }: { data: PersonalOverview }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  return (
    <Panel title={t("p.upcoming.title")} subtitle={t("p.upcoming.subtitle")}>
      {data.upcoming.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("p.upcoming.empty")}</p>
      ) : (
        <ul className="divide-y divide-border">
          {data.upcoming.slice(0, 8).map((u, i) => (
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
  const tx = useApi<PersonalTransaction[]>("/personal/transactions?limit=8");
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
    <div className="flex flex-col gap-6 pt-8">
      <BalanceHero data={data} />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1fr)]">
        <MonthPanel data={data} />
        <div className="xl:col-span-2">
          <InsightsPanel data={data} />
        </div>
      </div>
      <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Panel title={t("p.categories.title")} subtitle={t("p.categories.subtitle")}>
          <CategoryBars categories={data.categories} />
        </Panel>
        <UpcomingPanel data={data} />
      </div>
      <Panel
        title={t("p.tx.title")}
        action={
          <Link href="/personal/spending" className={btn.link}>
            {t("p.tx.all")}
            <ArrowRight aria-hidden className="size-4" />
          </Link>
        }
      >
        {tx.error && !tx.data ? (
          <LoadError error={tx.error} onRetry={tx.refresh} />
        ) : !tx.data ? (
          <Skeleton className="h-40" />
        ) : (
          <TransactionList transactions={tx.data} categories={data.categories} />
        )}
      </Panel>
    </div>
  );
}
