"use client";

import Link from "next/link";
import { useState } from "react";

import { NextMoves } from "@/components/actions/next-moves";
import { GoalNudge } from "@/components/b2c/nudges";
import { btn } from "@/components/personal/ui";
import { api } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { offersApi, type SavingsResponse } from "@/lib/offers-api";
import { pick, type Invest, type PersonalOverview, type Savings, type Suggestion } from "@/lib/personal-api";
import { DATA_CHANGED_EVENT, useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import {
  BriefingHeader,
  BriefingSection,
  type Metric,
  MetricList,
  type TeamReport,
  TeamList,
  useGreeting,
  useLocalName,
  useLongDay,
} from "./briefing";

const SHOWN = 3;

/**
 * The top of /personal: the money coach's briefing. Greeting, one status sentence about this month,
 * savings suggestions as decisions, the month's numbers, and a one-line report from each part of the team.
 */
export function PersonalBriefing({ data }: { data: PersonalOverview }) {
  const { t, lang, locale } = useI18n();
  const savings = useApi<Savings>("/personal/savings");
  const invest = useApi<Invest>("/personal/invest");
  const deals = useApi<SavingsResponse>(offersApi.savingsPath("personal"));
  const [busy, setBusy] = useState<string | null>(null);

  const name = useLocalName(data.source === "import" ? "" : data.person.first_name);
  const greeting = useGreeting(name);
  const day = useLongDay(data.as_of);
  const money = (c: number) => formatMoney(c, locale);

  const open = (savings.data?.suggestions ?? [])
    .filter((s) => s.status === "proposed")
    .sort((a, b) => b.yearly_saving_cents - a.yearly_saving_cents);
  const openTotal = open.reduce((sum, s) => sum + s.yearly_saving_cents, 0);

  const m = data.month;
  const spent = Math.abs(m.spent_cents);
  const first =
    spent <= m.income_cents
      ? t("home.p.status.spent", { spent: money(spent), income: money(m.income_cents), days: m.days_left })
      : t("home.p.status.over", { over: money(spent - m.income_cents), days: m.days_left });
  const second = open.length
    ? t(open.length === 1 ? "home.p.status.suggestion" : "home.p.status.suggestions", { count: open.length, amount: money(openTotal) })
    : t("home.p.status.calm");

  const decide = async (id: string, decision: "approve" | "dismiss") => {
    setBusy(id);
    try {
      await api.post(`/personal/suggestions/${encodeURIComponent(id)}/${decision}`);
    } finally {
      setBusy(null);
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
    }
  };

  const metrics: Metric[] = [
    {
      label: t("home.p.metrics.in"),
      value: money(m.income_cents),
      href: "/personal/spending",
      tone: "good",
      testId: "metric-in",
    },
    {
      label: t("home.p.metrics.out"),
      value: money(spent),
      href: "/personal/spending",
      tone: spent > m.income_cents ? "bad" : undefined,
      testId: "metric-out",
    },
    ...data.accounts.map<Metric>((a) => ({
      label: pick(a, "name", lang),
      value: formatMoney(a.balance_cents, locale, { precise: true }),
      href: "/personal/spending",
      tone: a.balance_cents < 0 ? "bad" : "quiet",
    })),
    {
      label: t("home.p.metrics.total"),
      value: formatMoney(data.net_worth_cents, locale, { precise: true }),
      href: "/personal/save",
      testId: "metric-total",
    },
  ];

  // Team reports
  const rising = [...data.categories]
    .map((c) => ({ c, up: Math.abs(c.spent_cents) - Math.abs(c.last_month_cents) }))
    .sort((a, b) => b.up - a.up)[0];
  const fund = savings.data?.emergency_fund;
  const dealsOpen = (deals.data?.items ?? []).filter((i) => i.status === "open").reduce((s, i) => s + i.saving_year_cents, 0);
  const team: TeamReport[] = [
    {
      key: "spending",
      name: t("home.p.team.spending"),
      href: "/personal/spending",
      state: rising && rising.up > 0 ? "waiting" : "watching",
      report:
        rising && rising.up > 0
          ? t("home.p.team.spending.up", { category: pick(rising.c, "label", lang), amount: money(rising.up) })
          : t("home.p.team.spending.calm", { amount: money(spent) }),
    },
    {
      key: "save",
      name: t("home.p.team.save"),
      href: "/personal/save",
      state: open.length ? "waiting" : "watching",
      report: fund
        ? t("home.p.team.save.fund", {
            months: new Intl.NumberFormat(locale, { maximumFractionDigits: 1 }).format(fund.months_covered),
            target: fund.target_months,
          })
        : t("home.metrics.unknown"),
    },
    {
      key: "invest",
      name: t("home.p.team.invest"),
      href: "/personal/invest",
      state: "watching",
      report: !invest.data
        ? t("home.metrics.unknown")
        : invest.data.investable_cents > 0
          ? t("home.p.team.invest.ready", { amount: money(invest.data.investable_cents) })
          : t("home.p.team.invest.none"),
    },
    {
      key: "offers",
      name: t("home.p.team.offers"),
      href: "/personal/offers",
      via: t("home.via.jinius"),
      state: dealsOpen > 0 ? "done" : "watching",
      report: dealsOpen > 0 ? t("home.p.team.offers.found", { amount: money(dealsOpen) }) : t("home.p.team.offers.idle"),
    },
  ];

  return (
    <div>
      <BriefingHeader
        day={data.data_until ? t("p.dataUntil", { date: formatDate(data.data_until, locale) }) : day}
        greeting={greeting}
        role={t("home.p.briefing")}
        status={`${first} ${second}`}
        primary={{ href: "/personal/spending", label: t("home.p.cta.spending") }}
      />
      <GoalNudge className="mt-6" />

      <div className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)] lg:gap-10">
        <BriefingSection
          id="p-home-decisions"
          title={t("home.p.decisions.title")}
          count={open.length}
          action={
            <Link href="/personal/save" className={btn.link}>
              {t("home.p.decisions.all")}
            </Link>
          }
        >
          {open.length === 0 ? (
            <p className="rounded-2xl border border-border bg-card p-5 text-sm leading-relaxed text-muted-foreground">
              {t("home.p.decisions.none")}
            </p>
          ) : (
            <div className="rounded-2xl border border-border bg-card">
              <ul className="divide-y divide-border" data-testid="p-home-decisions">
                {open.slice(0, SHOWN).map((s) => (
                  <SuggestionRow key={s.id} s={s} busy={busy} onDecide={decide} />
                ))}
              </ul>
              {open.length > SHOWN && (
                <p className="border-t border-border px-4 py-2.5 text-sm sm:px-5">
                  <Link href="/personal/save" className={btn.link}>
                    {t("home.p.decisions.more", { count: open.length - SHOWN })}
                  </Link>
                </p>
              )}
            </div>
          )}
        </BriefingSection>
        <BriefingSection id="p-home-numbers" title={t("home.metrics.title")}>
          <MetricList metrics={metrics} />
        </BriefingSection>
      </div>

      {/* Savings suggestions are in the decisions above; here: standing orders, bills, investing. */}
      <NextMoves
        workspace="personal"
        filter={(a) => !a.id.startsWith("suggestion:")}
        className="mt-8"
        testId="p-home-next-moves"
      />

      <div className="mt-8">
        <TeamList id="p-home-team" title={t("home.p.team.title")} members={team} />
      </div>
    </div>
  );
}

function SuggestionRow({
  s,
  busy,
  onDecide,
}: {
  s: Suggestion;
  busy: string | null;
  onDecide: (id: string, d: "approve" | "dismiss") => void;
}) {
  const { t, lang, locale } = useI18n();
  const title = pick(s, "title", lang);
  return (
    <li className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:gap-5 sm:px-5">
      <div className="min-w-0 flex-1">
        <h3 className="text-[0.9375rem] leading-snug font-semibold text-ink">{title}</h3>
        <p className="mt-0.5 text-sm font-medium text-verdigris-deep tabular-nums">
          {t("home.p.decisions.perYear", { amount: formatMoney(s.yearly_saving_cents, locale) })}
        </p>
      </div>
      <div className="flex shrink-0 gap-2">
        <button
          type="button"
          disabled={busy !== null}
          onClick={() => onDecide(s.id, "approve")}
          aria-label={`${pick(s, "action_label", lang)}: ${title}`}
          className={cn(btn.primary, "px-3.5")}
        >
          {pick(s, "action_label", lang)}
        </button>
        <button
          type="button"
          disabled={busy !== null}
          onClick={() => onDecide(s.id, "dismiss")}
          aria-label={t("home.p.decisions.notNowLabel", { title })}
          className={cn(btn.secondary, "px-3.5")}
        >
          {t("home.p.decisions.notNow")}
        </button>
      </div>
    </li>
  );
}
