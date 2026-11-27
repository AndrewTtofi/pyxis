"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { NextMoves, useNotNow } from "@/components/actions/next-moves";
import { ALERTS_REFRESH_EVENT } from "@/components/alerts/types";
import { LoadError } from "@/components/load-error";
import { HomeOpportunities } from "@/components/opportunities/opportunities-list";
import { OPPORTUNITIES_PATH, type OpportunitiesResponse } from "@/lib/opportunities-api";
import { btn } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { isPlanAction, type NextActions, nextActionsPath } from "@/lib/actions-api";
import { api, type Forecast, type Proposal } from "@/lib/api";
import { type CityOverview, cityPaths } from "@/lib/city-api";
import { formatDate, formatMoney } from "@/lib/format";
import { GROWTH_TRAJECTORY_PATH, type GrowthTrajectory } from "@/lib/growth-api";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { offersApi, type SavingsResponse } from "@/lib/offers-api";
import type { Reports } from "@/lib/reports-api";
import type { Profile } from "@/lib/settings-api";
import { GuidedNextStep } from "@/components/guided/next-step";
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

/** How many decisions Home shows before "N more in the plan" (keeps the page to about one screen). */
const SHOWN = 3;

type Via = "home.via.boc" | "home.via.jinius" | "home.via.tax";
const AGENT_VIA: Record<Proposal["agent"], Via> = {
  collections: "home.via.jinius",
  payments: "home.via.boc",
  compliance: "home.via.tax",
  financing: "home.via.boc",
  procurement: "home.via.jinius",
  funding: "home.via.boc",
};

function addDays(iso: string, days: number): string {
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/**
 * Home for the business: the CFO's briefing. A greeting, one status sentence from the forecast, the open
 * proposals as a decision queue, the numbers a CFO watches, and what each agent did or watches.
 * Every figure comes from the API; nothing is hard-coded.
 */
export function BusinessHome() {
  const { t, lang, locale } = useI18n();
  const forecast = useApi<Forecast>("/forecast");
  const reports = useApi<Reports>("/reports");
  const path = useApi<GrowthTrajectory>(GROWTH_TRAJECTORY_PATH);
  const savings = useApi<SavingsResponse>(offersApi.savingsPath("business"));
  const city = useApi<CityOverview>(cityPaths.overview(lang));
  const profile = useApi<Profile>("/profile");
  const sources = useApi<{ business: { source: string } }>("/import/status");
  const moves = useApi<NextActions>(nextActionsPath("business", lang));
  const [tabChoice, setTabChoice] = useState<HomeTab | null>(null);
  const opps = useApi<OpportunitiesResponse>(OPPORTUNITIES_PATH);
  const oppCount = opps.data?.open;
  const notNow = useNotNow();

  const [proposals, setProposals] = useState<Proposal[]>();
  const [planError, setPlanError] = useState<Error>();
  const [busy, setBusy] = useState<number | null>(null);

  // The agents look at the latest data each time the owner opens Home (as the overview did).
  const runAgents = useCallback(async () => {
    setPlanError(undefined);
    try {
      setProposals(await api.post<Proposal[]>("/agents/run"));
    } catch (e) {
      setPlanError(e as Error);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- start the agents once on arrival
    void runAgents();
  }, [runAgents]);

  useEffect(() => {
    const onChange = () => void api.get<Proposal[]>("/proposals").then(setProposals, setPlanError);
    window.addEventListener(DATA_CHANGED_EVENT, onChange);
    return () => window.removeEventListener(DATA_CHANGED_EVENT, onChange);
  }, []);

  const approve = useCallback(
    async (id: number) => {
      setBusy(id);
      try {
        await api.post(`/proposals/${id}/approve`);
      } catch (e) {
        setPlanError(e as Error);
      }
      setBusy(null);
      // Every number on Home can move after an approval.
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
      window.dispatchEvent(new Event(ALERTS_REFRESH_EVENT));
    },
    [],
  );

  const imported = sources.data?.business.source === "import";
  const name = useLocalName(imported ? "" : profile.data?.owner_name);
  const greeting = useGreeting(name);
  const day = useLongDay(forecast.data?.summary.today);

  if (forecast.error && !forecast.data) return <LoadError error={forecast.error} onRetry={forecast.refresh} />;
  if (!forecast.data || (!proposals && !planError) || (!profile.data && !profile.error)) {
    return (
      <div className="flex flex-col gap-6 pt-9" aria-busy="true" aria-label={t("home.loading")}>
        <Skeleton className="h-10 w-2/3" />
        <Skeleton className="h-6 w-1/2" />
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
          <Skeleton className="h-80 rounded-2xl" />
          <Skeleton className="h-80" />
        </div>
      </div>
    );
  }

  const s = forecast.data.summary;
  const money = (c: number) => formatMoney(c, locale);
  const longDate = (d: string) => formatDate(d, locale, "long").replace(/ \d{4}$/, "");
  const open = (proposals ?? [])
    .filter((p) => p.status === "proposed")
    .sort((a, b) => b.impact_cents - a.impact_cents || a.id - b.id);
  const growth = path.data;
  const growthReady = !!growth && growth.loan.amount_cents > 0 && !growth.application;

  // ---- One status sentence ----
  const short = s.gap_cents > 0;
  const first = short
    ? t("home.status.short", { date: longDate(addDays(s.first_negative_date ?? s.lowest_date, -1)), amount: money(s.gap_cents) })
    : t("home.status.ok", { amount: money(s.lowest_balance_cents), date: longDate(s.lowest_date) });
  const n = open.length;
  // Bank of Cyprus and Jinius services beyond the plan (the plan's own steps are the decisions).
  const extra = moves.data ? { ...moves.data, actions: moves.data.actions.filter((a) => !isPlanAction(a) && !notNow.hidden.includes(a.id)) } : undefined;
  const tab = tabChoice ?? (n > 0 || !extra?.actions.length ? "decisions" : "moves");
  const second = short
    ? n > 0
      ? t(n === 1 ? "home.status.planDecision" : "home.status.planDecisions", { count: n })
      : t("home.status.shortNoPlan")
    : n > 0
      ? t(n === 1 ? "home.status.decision" : "home.status.decisions", { count: n })
      : growth?.application
        ? t("home.status.growthSent")
        : growthReady
          ? t("home.status.growthReady")
          : t("home.status.calm");

  // ---- The numbers ----
  const today = s.today;
  const in30 = addDays(today, 30);
  const window30 = forecast.data.points.filter((p) => p.date > today && p.date <= in30);
  const inflow = window30.reduce((sum, p) => sum + Math.abs(p.inflow_cents), 0);
  const outflow = window30.reduce((sum, p) => sum + Math.abs(p.outflow_cents), 0);
  const key = reports.data?.key;
  const lastFull = reports.data?.months.filter((m) => !m.partial).at(-1);
  const unknown = t("home.metrics.unknown");
  const pct = (x: number) => new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 1 }).format(x);
  const monthName = (ym: string) => {
    const [y, m] = ym.split("-").map(Number);
    return new Intl.DateTimeFormat(locale, { month: "long" }).format(new Date(y, m - 1, 15));
  };
  const openSavings = (savings.data?.items ?? []).filter((i) => i.status === "open").reduce((sum, i) => sum + i.saving_year_cents, 0);

  const metrics: Metric[] = [
    {
      label: t("home.metrics.lowest"),
      value: t("home.metrics.lowestValue", { amount: money(s.lowest_balance_cents), date: formatDate(s.lowest_date, locale) }),
      href: "/cashflow",
      tone: s.lowest_balance_cents < 0 ? "bad" : undefined,
      testId: "metric-lowest",
    },
    {
      label: t("home.metrics.next30"),
      value: t("home.metrics.next30Value", { in: money(inflow), out: money(outflow) }),
      href: "/cashflow",
      testId: "metric-next30",
    },
    {
      label: t("home.metrics.dso"),
      value: key?.avg_days_to_pay != null ? t("home.metrics.dsoValue", { days: Math.round(key.avg_days_to_pay), terms: key.payment_terms_days }) : unknown,
      href: "/reports",
      testId: "metric-dso",
    },
    {
      label: lastFull ? t("home.metrics.margin", { month: monthName(lastFull.month) }) : t("home.metrics.margin", { month: "" }),
      value: lastFull && lastFull.sales_cents > 0 ? pct(lastFull.net_cents / lastFull.sales_cents) : unknown,
      href: "/reports",
      tone: lastFull && lastFull.net_cents < 0 ? "bad" : undefined,
      testId: "metric-margin",
    },
    {
      label: t("home.metrics.owed"),
      value: key ? t("home.metrics.owedValue", { amount: money(key.outstanding_cents), overdue: money(key.overdue_cents) }) : unknown,
      href: "/invoices",
      via: t("home.via.jinius"),
      testId: "metric-owed",
    },
    {
      label: t("home.metrics.savings"),
      value: savings.data ? t("home.metrics.savingsValue", { amount: money(openSavings) }) : unknown,
      href: "/offers",
      tone: openSavings > 0 ? "good" : undefined,
      via: t("home.via.jinius"),
      testId: "metric-savings",
    },
    {
      label: t("home.metrics.growth"),
      value: !growth
        ? unknown
        : growth.application
          ? t("home.metrics.growthSent")
          : growth.loan.amount_cents > 0
            ? t("home.metrics.growthReady", { amount: money(growth.loan.amount_cents) })
            : t("home.metrics.growthNone"),
      href: "/financing#grow",
      via: t("home.via.boc"),
      testId: "metric-growth",
    },
    {
      label: t("home.metrics.cash"),
      value: money(s.opening_balance_cents),
      href: "/cashflow",
      tone: "quiet",
      via: t("home.via.boc"),
      testId: "metric-cash",
    },
  ];

  // ---- The team's one-line reports ----
  const byAgent = (agent: Proposal["agent"], status: Proposal["status"]) =>
    (proposals ?? []).filter((p) => p.agent === agent && p.status === status);
  const title = (p: Proposal) => (lang === "el" ? p.title_el : p.title) || p.title;
  const listNames = (names: string[]) =>
    new Intl.ListFormat(locale, { style: "long", type: "conjunction" }).format(names);
  const firstOf = (ps: Proposal[]) =>
    ps.length > 1 ? t("home.team.more", { first: title(ps[0]), count: ps.length - 1 }) : title(ps[0]);

  const team: TeamReport[] = [];
  {
    const waiting = byAgent("collections", "proposed");
    const done = byAgent("collections", "executed");
    const names = [...new Set(waiting.map((p) => String(p.payload.customer ?? "")).filter(Boolean))];
    team.push({
      key: "collections",
      name: t("home.team.collections"),
      via: t("home.via.jinius"),
      href: "/agents",
      state: waiting.length ? "waiting" : done.length ? "done" : "watching",
      report: waiting.length
        ? t(waiting.length === 1 ? "home.team.collections.readyOne" : "home.team.collections.ready", {
            count: waiting.length,
            names: listNames(names),
          })
        : done.length
          ? t("home.team.collections.done", { count: done.length })
          : t("home.team.collections.idle"),
    });
  }
  {
    const waiting = byAgent("payments", "proposed");
    const done = byAgent("payments", "executed");
    team.push({
      key: "payments",
      name: t("home.team.payments"),
      via: t("home.via.boc"),
      href: "/agents",
      state: waiting.length ? "waiting" : done.length ? "done" : "watching",
      report: waiting.length
        ? firstOf(waiting)
        : done.length
          ? t("home.team.payments.done", { count: done.length })
          : t("home.team.payments.idle"),
    });
  }
  {
    const waiting = byAgent("compliance", "proposed");
    const done = byAgent("compliance", "executed").length > 0;
    const vat = s.vat;
    team.push({
      key: "compliance",
      name: t("home.team.compliance"),
      via: t("home.via.tax"),
      href: "/agents",
      state: waiting.length ? "waiting" : done ? "done" : "watching",
      report: waiting.length
        ? firstOf(waiting)
        : vat
          ? t(done ? "home.team.compliance.done" : "home.team.compliance.idle", {
              amount: money(vat.amount_cents),
              date: formatDate(vat.due, locale),
            })
          : t("home.team.compliance.none"),
    });
  }
  {
    const waiting = byAgent("financing", "proposed");
    const done = byAgent("financing", "executed").length > 0;
    team.push({
      key: "financing",
      name: t("home.team.financing"),
      via: t("home.via.boc"),
      href: waiting.length ? "/cashflow#plan" : "/financing",
      state: waiting.length || growthReady ? "waiting" : done || growth?.application ? "done" : "watching",
      report: waiting.length
        ? firstOf(waiting)
        : growth?.application
          ? t("home.team.financing.growthSent")
          : done && !growthReady
            ? t("home.team.financing.done")
            : growthReady
              ? t("home.team.financing.growthReady", { amount: money(growth.loan.amount_cents) })
              : t("home.team.financing.idle"),
    });
  }
  {
    const waiting = byAgent("procurement", "proposed");
    team.push({
      key: "procurement",
      name: t("home.team.procurement"),
      via: t("home.via.jinius"),
      href: "/offers",
      state: waiting.length ? "waiting" : openSavings > 0 ? "done" : "watching",
      report: waiting.length
        ? firstOf(waiting)
        : openSavings > 0
          ? t("home.team.procurement.found", { amount: money(openSavings) })
          : t("home.team.procurement.idle"),
    });
  }
  {
    const next = (city.data?.events ?? [])
      .filter((e) => e.end >= today && e.effect_cents)
      .sort((a, b) => a.start.localeCompare(b.start))[0];
    const up = (next?.effect_cents ?? 0) >= 0;
    team.push({
      key: "city",
      name: t("home.team.city"),
      via: t("home.via.nicosia"),
      href: "/city",
      state: "watching",
      report: next
        ? t(up ? "home.team.city.event" : "home.team.city.eventDown", {
            name: next.name,
            date: formatDate(next.start, locale),
            amount: money(Math.abs(next.effect_cents ?? 0)),
          })
        : t("home.team.city.idle"),
    });
  }

  return (
    <div className="pb-4">
      <BriefingHeader
        day={day}
        greeting={greeting}
        role={t("home.briefing")}
        status={`${first} ${second}`}
        primary={{ href: "/cashflow", label: t("home.cta.cashflow") }}
      />

      {/* A guided plan is running (app/plans_guided): its next step comes first. */}
      <GuidedNextStep />

      <div className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)] lg:gap-10">
        {/* Decisions and next best moves share one place (tabs), so Home stays about one screen. */}
        <div className="min-w-0" role="tabpanel" id="home-tabpanel" aria-labelledby={`home-${tab}`}>
          {tab === "decisions" ? (
            <BriefingSection
              id="home-decisions"
              title={t("home.decisions.title")}
              count={n}
              action={
                <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                  <HomeTabs tab={tab} onChange={setTabChoice} decisions={n} moves={extra?.actions.length} opps={oppCount} />
                  <Link href="/cashflow#plan" className={btn.link}>
                    {t("home.decisions.all")}
                  </Link>
                </div>
              }
            >
              {planError && !proposals ? (
                <LoadError error={planError} onRetry={runAgents} />
              ) : (
                <Decisions
                  open={open}
                  busy={busy}
                  onApprove={approve}
                  title={title}
                  money={money}
                  via={(p) => t(AGENT_VIA[p.agent])}
                />
              )}
            </BriefingSection>
          ) : tab === "opps" ? (
            <BriefingSection
              id="home-opps"
              title={t("opps.homeTitle")}
              count={oppCount}
              action={<HomeTabs tab={tab} onChange={setTabChoice} decisions={n} moves={extra?.actions.length} opps={oppCount} />}
            >
              <HomeOpportunities bare />
            </BriefingSection>
          ) : (
            <BriefingSection
              id="home-moves"
              title={t("moves.title")}
              count={extra?.actions.length}
              action={<HomeTabs tab={tab} onChange={setTabChoice} decisions={n} moves={extra?.actions.length} opps={oppCount} />}
            >
              <NextMoves workspace="business" data={extra} bare notNow={notNow} testId="home-next-moves" />
            </BriefingSection>
          )}
        </div>

        <BriefingSection id="home-numbers" title={t("home.metrics.title")}>
          <MetricList metrics={metrics} />
        </BriefingSection>
      </div>

      <div className="mt-8">
        <TeamList id="home-team" title={t("home.team.title")} members={team} />
      </div>

      <Partners />
    </div>
  );
}

type HomeTab = "decisions" | "moves" | "opps";

/** Tabs in the left column of Home: the plan's decisions, the next best moves and Jinius opportunities. */
function HomeTabs({
  tab,
  onChange,
  decisions,
  moves,
  opps,
}: {
  tab: HomeTab;
  onChange: (tab: HomeTab) => void;
  decisions: number;
  moves?: number;
  opps?: number;
}) {
  const { t } = useI18n();
  const tabs: [HomeTab, string, number | undefined][] = [
    ["decisions", t("moves.tab.decisions"), decisions],
    ["moves", t("moves.tab.moves"), moves],
    ["opps", t("opps.homeTitle"), opps],
  ];
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const i = tabs.findIndex(([id]) => id === tab);
    const next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length][0];
    onChange(next);
    requestAnimationFrame(() => document.getElementById(`home-tab-${next}`)?.focus());
  };
  return (
    <div role="tablist" aria-label={t("moves.tabsLabel")} className="inline-flex rounded-xl border border-border bg-card p-0.5" onKeyDown={onKey}>
      {tabs.map(([id, label, count]) => (
        <button
          key={id}
          id={`home-tab-${id}`}
          type="button"
          role="tab"
          aria-selected={tab === id}
          aria-controls="home-tabpanel"
          tabIndex={tab === id ? 0 : -1}
          onClick={() => onChange(id)}
          className={cn(
            "inline-flex min-h-8 items-center gap-1.5 rounded-[0.6rem] px-2.5 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris",
            tab === id ? "bg-ink text-white" : "text-muted-foreground hover:text-ink",
          )}
        >
          {label}
          {count !== undefined && <span className="tabular-nums">{count}</span>}
        </button>
      ))}
    </div>
  );
}

function Decisions({
  open,
  busy,
  onApprove,
  title,
  money,
  via,
}: {
  open: Proposal[];
  busy: number | null;
  onApprove: (id: number) => void;
  title: (p: Proposal) => string;
  money: (c: number) => string;
  via: (p: Proposal) => string;
}) {
  const { t, lang } = useI18n();
  if (open.length === 0) {
    return (
      <p className="rounded-2xl border border-border bg-card p-5 text-sm leading-relaxed text-muted-foreground">
        {t("home.decisions.none")}
      </p>
    );
  }
  const shown = open.slice(0, SHOWN);
  const more = open.length - shown.length;
  return (
    <div className="rounded-2xl border border-border bg-card">
      <ul className="divide-y divide-border" data-testid="home-decisions">
        {shown.map((p) => {
          const name = title(p);
          return (
            <li key={p.id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:gap-5 sm:px-5">
              <div className="min-w-0 flex-1">
                <p className="flex flex-wrap items-baseline gap-x-2 text-xs">
                  <span className="font-semibold text-verdigris-deep">{t(`home.team.${p.agent}` as keyof Messages)}</span>
                  <span className="text-muted-foreground">{via(p)}</span>
                </p>
                <h3 className="mt-0.5 text-[0.9375rem] leading-snug font-semibold text-ink">{name}</h3>
                <p className={cn("mt-0.5 line-clamp-1 text-sm", p.impact_cents > 0 ? "font-medium text-verdigris-deep tabular-nums" : "text-muted-foreground")}>
                  {p.impact_cents > 0
                    ? t("home.decisions.lowest", { amount: money(p.impact_cents) })
                    : lang === "el"
                      ? p.rationale_el || p.rationale
                      : p.rationale}
                </p>
              </div>
              <div className="flex shrink-0 gap-2">
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={() => onApprove(p.id)}
                  aria-label={t("home.decisions.approveLabel", { title: name })}
                  className={cn(btn.primary, "min-h-10 px-3.5")}
                >
                  {busy === p.id ? t("home.decisions.approving") : t("home.decisions.approve")}
                </button>
                <Link
                  href="/cashflow#plan"
                  aria-label={t("home.decisions.reviewLabel", { title: name })}
                  className={cn(btn.secondary, "min-h-10 px-3.5")}
                >
                  {t("home.decisions.review")}
                </Link>
              </div>
            </li>
          );
        })}
      </ul>
      {more > 0 && (
        <p className="border-t border-border px-4 py-2.5 text-sm sm:px-5">
          <Link href="/cashflow#plan" className={btn.link}>
            {t("home.decisions.more", { count: more })}
          </Link>
        </p>
      )}
    </div>
  );
}

/** Quiet partner note: what each partner provides here. */
export function Partners() {
  const { t } = useI18n();
  const items: (keyof Messages)[] = ["home.partners.boc", "home.partners.jinius", "home.partners.nicosia"];
  return (
    <aside aria-label={t("home.partners.label")} className="mt-8 border-t border-border pt-4">
      <ul className="flex flex-col gap-1 text-xs text-muted-foreground sm:flex-row sm:flex-wrap sm:gap-x-6">
        {items.map((k) => (
          <li key={k}>{t(k)}</li>
        ))}
      </ul>
    </aside>
  );
}
