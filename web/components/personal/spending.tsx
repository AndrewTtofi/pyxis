"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { PageHeader } from "@/components/app-shell";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { PageTabs } from "@/components/ui/page-tabs";
import { useI18n } from "@/lib/i18n";
import type { PersonalOverview, PersonalTransaction } from "@/lib/personal-api";
import { type Tip, picksPaths } from "@/lib/picks-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { CategoryBars } from "./category-bars";
import { SpendingTips, tipHints } from "./spending-tips";
import { TransactionList } from "./transactions";
import { Panel, monthName, useMoney } from "./ui";

const IN = "#2b8a7e"; // verdigris
const OUT = "#c98a1b"; // carob

function HistoryChart({ history }: { history: PersonalOverview["history"] }) {
  const { t, locale } = useI18n();
  const money = useMoney();
  const rows = history.map((h) => ({
    month: monthName(h.month, locale, "short"),
    in: h.income_cents / 100,
    out: Math.abs(h.spent_cents) / 100,
  }));
  const legend = [
    { color: IN, label: t("p.history.in") },
    { color: OUT, label: t("p.history.out") },
  ];
  return (
    <>
      <ul className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-base text-ink" aria-hidden>
        {legend.map((l) => (
          <li key={l.label} className="flex items-center gap-2">
            <span className="size-2.5 rounded-full" style={{ background: l.color }} />
            {l.label}
          </li>
        ))}
      </ul>
      <div className="h-64" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart accessibilityLayer={false} data={rows} barGap={2} barCategoryGap="28%" margin={{ top: 4, right: 4, bottom: 0, left: 4 }}>
            <CartesianGrid vertical={false} stroke="#e4eae8" />
            <XAxis dataKey="month" tickLine={false} axisLine={false} tick={{ fill: "#4b6166", fontSize: 12 }} />
            <YAxis
              tickLine={false}
              axisLine={false}
              width={56}
              tick={{ fill: "#4b6166", fontSize: 12 }}
              tickFormatter={(v: number) => money(v * 100)}
            />
            <Tooltip
              cursor={{ fill: "rgba(11,42,48,0.05)" }}
              formatter={(v, name) => [money(Number(v) * 100), name === "in" ? t("p.history.in") : t("p.history.out")]}
              contentStyle={{ borderRadius: 12, borderColor: "#d5dedc", fontSize: 13 }}
            />
            <Bar dataKey="in" fill={IN} radius={[4, 4, 0, 0]} />
            <Bar dataKey="out" fill={OUT} radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <table className="sr-only">
        <caption>{t("p.history.table")}</caption>
        <thead>
          <tr>
            <th scope="col">{t("p.history.month")}</th>
            <th scope="col">{t("p.history.in")}</th>
            <th scope="col">{t("p.history.out")}</th>
          </tr>
        </thead>
        <tbody>
          {history.map((h) => (
            <tr key={h.month}>
              <th scope="row">{monthName(h.month, locale)}</th>
              <td>{money(h.income_cents)}</td>
              <td>{money(Math.abs(h.spent_cents))}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

export function SpendingView() {
  const { t, lang } = useI18n();
  const overview = useApi<PersonalOverview>("/personal/overview");
  const [category, setCategory] = useState<string | null>(null);
  const tx = useApi<PersonalTransaction[]>(
    `/personal/transactions?limit=60${category ? `&category=${encodeURIComponent(category)}` : ""}`,
  );
  const tips = useApi<Tip[]>(picksPaths.tips);
  const data = overview.data;

  return (
    <>
      <PageHeader title={t("p.spending.title")} subtitle={t("p.spending.subtitle")} />
      {overview.error && !data ? (
        <LoadError error={overview.error} onRetry={overview.refresh} />
      ) : !data ? (
        <Skeleton className="h-96 rounded-2xl" />
      ) : (
        <PageTabs
          label={t("p.tabs.label")}
          tabs={[
            {
              id: "where",
              label: t("p.spending.tab.where"),
              anchors: ["tips"],
              content: (
                <div className="flex min-w-0 flex-col gap-6">
                  <Panel title={t("p.categories.title")} subtitle={t("p.categories.subtitle")}>
                    <CategoryBars
                      categories={data.categories}
                      pageSize={5}
                      selected={category}
                      hints={tipHints(tips.data, lang)}
                      onSelect={(k) => {
                        setCategory(k);
                        // Show that category's payments.
                        window.location.hash = "list";
                      }}
                    />
                  </Panel>
                  {tips.data && <SpendingTips tips={tips.data} onChanged={() => void tips.refresh()} />}
                </div>
              ),
            },
            {
              id: "months",
              label: t("p.spending.tab.months"),
              content: (
                <Panel title={t("p.history.title")} subtitle={t("p.history.subtitle")}>
                  <HistoryChart history={data.history} />
                </Panel>
              ),
            },
            {
              id: "list",
              label: t("p.spending.tab.list"),
              content: (
                <Panel
                  title={t("p.tx.title")}
                  action={
                    <Link
                      href="/personal/transactions"
                      className="inline-flex min-h-11 items-center gap-1.5 rounded text-base font-semibold text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-verdigris"
                    >
                      {t("allTx.seeAll")}
                      <ArrowRight aria-hidden className="size-4" />
                    </Link>
                  }
                >
                  <div role="group" aria-label={t("p.filter.label")} className="-mx-1 mb-3 flex gap-2 overflow-x-auto px-1 pb-1">
                    {[{ key: null as string | null, label: t("p.filter.all") }, ...data.categories.map((c) => ({ key: c.key as string | null, label: lang === "el" && c.label_el ? c.label_el : c.label }))].map((f) => (
                      <button
                        key={f.key ?? "all"}
                        type="button"
                        aria-pressed={category === f.key}
                        onClick={() => setCategory(f.key)}
                        className={cn(
                          "min-h-11 shrink-0 rounded-full border px-4 text-base font-medium whitespace-nowrap transition-colors",
                          "focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris",
                          category === f.key ? "border-ink bg-ink text-white" : "border-border bg-card text-ink hover:bg-muted",
                        )}
                      >
                        {f.label}
                      </button>
                    ))}
                  </div>
                  {tx.error && !tx.data ? (
                    <LoadError error={tx.error} onRetry={tx.refresh} />
                  ) : !tx.data ? (
                    <Skeleton className="h-64" />
                  ) : (
                    <TransactionList key={category ?? "all"} transactions={tx.data} categories={data.categories} pageSize={8} />
                  )}
                </Panel>
              ),
            },
          ]}
        />
      )}
    </>
  );
}
