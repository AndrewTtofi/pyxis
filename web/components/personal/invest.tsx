"use client";

import { Check, Info } from "lucide-react";
import { useEffect, useState } from "react";
import { Area, AreaChart, CartesianGrid, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { PageHeader } from "@/components/app-shell";
import { MoreDetails } from "@/components/ui/decision";
import { PageTabs } from "@/components/ui/page-tabs";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { pick, type Invest, type Product, type Risk } from "@/lib/personal-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { Panel, btn, input, useMoney } from "./ui";
import { ShowMore } from "@/components/ui/show-more";

// Validated categorical order (dataviz validator, light surface): assigned by position, never cycled.
const MIX_COLORS = ["#1f9484", "#d08a12", "#4a78b5", "#b5527f", "#6f6fc9"];
const INVESTED = "#1f9484";
const CASH = "#4b6166";
const RISKS: Risk[] = ["cautious", "balanced", "growth"];

function ProfileForm({ data, onSaved }: { data: Invest; onSaved: (next: Invest) => void }) {
  const { t } = useI18n();
  const [risk, setRisk] = useState<Risk>(data.profile.risk);
  const [years, setYears] = useState(data.profile.horizon_years);
  const [monthly, setMonthly] = useState(String(Math.round(data.profile.monthly_cents / 100)));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error>();

  const save = async (next: { risk: Risk; years: number; monthly: string }) => {
    setBusy(true);
    setError(undefined);
    try {
      onSaved(
        await api.put<Invest>("/personal/invest/profile", {
          risk: next.risk,
          horizon_years: next.years,
          monthly_cents: Math.max(0, Math.round(Number(next.monthly || 0) * 100)),
        }),
      );
    } catch (e) {
      setError(e as Error);
    }
    setBusy(false);
  };

  return (
    <Panel title={t("p.invest.profile")}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void save({ risk, years, monthly });
        }}
      >
        <fieldset>
          <legend className="sr-only">{t("p.invest.profile")}</legend>
          <div className="grid gap-2">
            {RISKS.map((r) => (
              <label
                key={r}
                className={cn(
                  "flex cursor-pointer items-start gap-3 rounded-xl border p-3 transition-colors",
                  "has-focus-visible:outline-2 has-focus-visible:outline-offset-1 has-focus-visible:outline-verdigris",
                  risk === r ? "border-ink bg-limestone" : "border-border hover:bg-muted",
                )}
              >
                <input
                  type="radio"
                  name="risk"
                  value={r}
                  checked={risk === r}
                  onChange={() => {
                    setRisk(r);
                    void save({ risk: r, years, monthly });
                  }}
                  className="mt-1 accent-ink"
                />
                <span className="min-w-0">
                  <span className="block text-sm font-semibold text-ink">{t(`p.invest.risk.${r}` as keyof Messages)}</span>
                  <span className="block text-sm text-muted-foreground">{t(`p.invest.riskBody.${r}` as keyof Messages)}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>
        <label className="mt-5 block text-sm font-medium text-ink">
          <span className="flex justify-between gap-2">
            {t("p.invest.horizon")}
            <span className="tabular-nums text-muted-foreground">{t("p.invest.horizonValue", { years })}</span>
          </span>
          <input
            type="range"
            min={1}
            max={40}
            value={years}
            onChange={(e) => setYears(Number(e.target.value))}
            onPointerUp={() => void save({ risk, years, monthly })}
            onKeyUp={(e) => e.key.startsWith("Arrow") && void save({ risk, years, monthly })}
            className="mt-2 w-full accent-ink"
          />
        </label>
        <div className="mt-4 flex items-end gap-2">
          <label className="min-w-0 flex-1 text-sm font-medium text-ink">
            {t("p.invest.monthly")}
            <input
              className={cn(input, "mt-1")}
              type="number"
              inputMode="decimal"
              min={0}
              max={10000}
              value={monthly}
              onChange={(e) => setMonthly(e.target.value)}
            />
          </label>
          <button type="submit" className={btn.primary} disabled={busy}>
            {t("p.invest.save")}
          </button>
        </div>
        {error && (
          <div className="mt-3">
            <LoadError error={error} onRetry={() => void save({ risk, years, monthly })} />
          </div>
        )}
      </form>
    </Panel>
  );
}

function Mix({ data }: { data: Invest }) {
  const { t, lang } = useI18n();
  return (
    <Panel title={t("p.invest.mix")} subtitle={t("p.invest.expected", { pct: data.expected_return_pct.toLocaleString(undefined, { maximumFractionDigits: 1 }) })}>
      <div className="flex h-4 gap-0.5 overflow-hidden rounded-full" aria-hidden>
        {data.allocation.map((a, i) => (
          <div key={a.key} className="h-full first:rounded-l-full last:rounded-r-full" style={{ width: `${a.pct}%`, background: MIX_COLORS[i % MIX_COLORS.length] }} />
        ))}
      </div>
      <ul className="mt-4 grid gap-2 sm:grid-cols-2">
        {data.allocation.map((a, i) => (
          <li key={a.key} className="flex items-center gap-2 text-sm text-ink">
            <span aria-hidden className="size-2.5 shrink-0 rounded-full" style={{ background: MIX_COLORS[i % MIX_COLORS.length] }} />
            <span className="min-w-0 flex-1 truncate">{pick(a, "label", lang)}</span>
            <span className="font-semibold tabular-nums">{a.pct}%</span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function Projection({ data }: { data: Invest }) {
  const { t } = useI18n();
  const money = useMoney();
  const last = data.projection.at(-1);
  const rows = data.projection.map((p) => ({ year: p.year, invested: p.invested_cents / 100, cash: p.cash_cents / 100 }));
  const compact = (cents: number) =>
    new Intl.NumberFormat(undefined, { style: "currency", currency: "EUR", notation: "compact", maximumFractionDigits: 0 }).format(cents / 100);
  return (
    <Panel
      title={t("p.invest.projection", { amount: money(data.profile.monthly_cents) })}
      subtitle={
        last
          ? t("p.invest.projectionBody", { years: last.year, invested: money(last.invested_cents), cash: money(last.cash_cents) })
          : undefined
      }
    >
      <ul className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink" aria-hidden>
        <li className="flex items-center gap-2">
          <span className="size-2.5 rounded-full" style={{ background: INVESTED }} />
          {t("p.invest.series.invested")}
        </li>
        <li className="flex items-center gap-2">
          <span className="h-0.5 w-4 rounded-full" style={{ background: CASH }} />
          {t("p.invest.series.cash")}
        </li>
      </ul>
      <div className="h-64" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart accessibilityLayer={false} data={rows} margin={{ top: 4, right: 8, bottom: 0, left: 4 }}>
            <defs>
              <linearGradient id="investFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={INVESTED} stopOpacity={0.28} />
                <stop offset="100%" stopColor={INVESTED} stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} stroke="#e4eae8" />
            <XAxis dataKey="year" tickLine={false} axisLine={false} tick={{ fill: "#4b6166", fontSize: 12 }} />
            <YAxis tickLine={false} axisLine={false} width={56} tick={{ fill: "#4b6166", fontSize: 12 }} tickFormatter={(v: number) => compact(v * 100)} />
            <Tooltip
              labelFormatter={(y) => t("p.invest.yearN", { n: String(y) })}
              formatter={(v, name) => [money(Number(v) * 100), name === "invested" ? t("p.invest.series.invested") : t("p.invest.series.cash")]}
              contentStyle={{ borderRadius: 12, borderColor: "#d5dedc", fontSize: 13 }}
            />
            <Area type="monotone" dataKey="invested" stroke={INVESTED} strokeWidth={2} fill="url(#investFill)" />
            <Line type="monotone" dataKey="cash" stroke={CASH} strokeWidth={2} strokeDasharray="5 4" dot={false} />
          </AreaChart>
        </ResponsiveContainer>
      </div>
      <table className="sr-only">
        <thead>
          <tr>
            <th scope="col">{t("p.invest.year")}</th>
            <th scope="col">{t("p.invest.series.invested")}</th>
            <th scope="col">{t("p.invest.series.cash")}</th>
          </tr>
        </thead>
        <tbody>
          {data.projection.map((p) => (
            <tr key={p.year}>
              <th scope="row">{p.year}</th>
              <td>{money(p.invested_cents)}</td>
              <td>{money(p.cash_cents)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  );
}

function ProductCard({ p, onBought }: { p: Product; onBought: (next: Invest) => void }) {
  const { t, lang } = useI18n();
  const money = useMoney();
  const [open, setOpen] = useState(false);
  const [amount, setAmount] = useState(String(Math.round(p.min_cents / 100)));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error>();
  const cents = Math.round(Number(amount || 0) * 100);

  return (
    <li className={cn("flex min-w-0 flex-col rounded-2xl border p-4 sm:p-5", p.fits ? "border-verdigris/40 bg-card" : "border-border bg-card")}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="text-sm font-semibold text-ink">{pick(p, "name", lang)}</h3>
          <p className="text-sm text-muted-foreground">{p.provider}</p>
        </div>
        {p.fits && (
          <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-accent px-2 py-0.5 text-sm font-semibold text-verdigris-deep">
            <Check aria-hidden className="size-3.5" />
            {t("p.invest.fits")}
          </span>
        )}
      </div>
      <p className="mt-2 flex-1 text-sm text-muted-foreground">{pick(p, "description", lang)}</p>
      <div className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1 text-sm text-ink">
        <p className="text-base font-semibold text-verdigris-deep">{t("p.invest.return", { pct: p.expected_return_pct })}</p>
        <p className="flex items-center justify-end gap-0.5" title={t("p.invest.riskLevel", { n: p.risk })}>
          <span className="sr-only">{t("p.invest.riskLevel", { n: p.risk })}</span>
          {Array.from({ length: 7 }, (_, i) => (
            <span key={i} aria-hidden className={cn("h-3 w-1.5 rounded-sm", i < p.risk ? "bg-ink" : "bg-muted")} />
          ))}
        </p>
        <p>{t("p.invest.minimum", { amount: money(p.min_cents) })}</p>
        <p className="text-right">{t("p.invest.liquidity", { value: pick(p, "liquidity", lang) })}</p>
      </div>
      {open ? (
        <form
          className="mt-4 flex flex-wrap items-end gap-2"
          onSubmit={async (e) => {
            e.preventDefault();
            setBusy(true);
            setError(undefined);
            try {
              onBought(await api.post<Invest>("/personal/invest/orders", { product_id: p.id, amount_cents: cents }));
              setOpen(false);
            } catch (err) {
              setError(err as Error);
            }
            setBusy(false);
          }}
        >
          <label className="min-w-0 flex-1 text-sm font-medium text-ink">
            {t("p.invest.amount")}
            <input
              className={cn(input, "mt-1")}
              type="number"
              inputMode="decimal"
              min={p.min_cents / 100}
              required
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
          </label>
          <button type="submit" className={btn.primary} disabled={busy || cents <= 0}>
            {t("p.invest.confirm", { amount: money(cents) })}
          </button>
          {error && (
            <p role="alert" className="w-full text-sm text-shortfall">
              {error.message}
            </p>
          )}
        </form>
      ) : (
        <button type="button" className={cn(btn.secondary, "mt-4")} onClick={() => setOpen(true)}>
          {t("p.invest.buy")}
        </button>
      )}
    </li>
  );
}

export function InvestView() {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const res = useApi<Invest>("/personal/invest");
  const [data, setData] = useState<Invest>();
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- mirror the fetched value; writes replace it
    if (res.data) setData(res.data);
  }, [res.data]);

  const names = new Map(data?.products.map((p) => [p.id, pick(p, "name", lang)]));
  const products = data ? [...data.products].sort((a, b) => Number(b.fits) - Number(a.fits)) : [];

  return (
    <>
      <PageHeader title={t("p.invest.title")} subtitle={t("p.invest.subtitle")} />
      {res.error && !data ? (
        <LoadError error={res.error} onRetry={res.refresh} />
      ) : !data ? (
        <Skeleton className="h-96 rounded-2xl" />
      ) : (
        <div className="flex flex-col gap-6">
          <PageTabs
            label={t("p.tabs.label")}
            tabs={[
              {
                id: "start",
                label: t("p.invest.tab.start"),
                content: (
                  <div className="grid gap-6 lg:grid-cols-2">
                    <section className="rounded-2xl bg-ink p-5 text-white sm:p-6">
                      <h2 className="text-base font-medium text-white/80">{t("p.invest.investable")}</h2>
                      <p className="mt-1 text-4xl font-semibold tracking-tight tabular-nums">{money(data.investable_cents)}</p>
                      <p className="mt-2 text-base text-white/80">{t("p.invest.investableBody")}</p>
                    </section>
                    <Panel title={t("p.invest.holdings")}>
                      {data.holdings.length === 0 ? (
                        <p className="text-base text-muted-foreground">{t("p.invest.holdingsEmpty")}</p>
                      ) : (
                        <ShowMore
                          items={data.holdings}
                          pageSize={4}
                          getKey={(h) => `${h.product_id}-${h.since}`}
                          className="divide-y divide-border"
                          render={(h) => (
                            <li className="flex items-baseline justify-between gap-3 py-2.5">
                              <span className="min-w-0">
                                <span className="block truncate text-base font-medium text-ink">{names.get(h.product_id) ?? h.product_id}</span>
                                <span className="block text-sm text-muted-foreground">{t("p.invest.since", { date: formatDate(h.since, locale) })}</span>
                              </span>
                              <span className="shrink-0 text-base font-semibold text-ink tabular-nums">{money(h.amount_cents)}</span>
                            </li>
                          )}
                        />
                      )}
                    </Panel>
                  </div>
                ),
              },
              {
                id: "plan",
                label: t("p.invest.tab.plan"),
                content: (
                  <div className="grid gap-6 lg:grid-cols-2">
                    <ProfileForm key={`${data.profile.risk}-${data.profile.horizon_years}-${data.profile.monthly_cents}`} data={data} onSaved={setData} />
                    <div className="flex min-w-0 flex-col gap-6">
                      <Mix data={data} />
                      <MoreDetails summary={t("p.invest.projection", { amount: money(data.profile.monthly_cents) })}>
                        <Projection data={data} />
                      </MoreDetails>
                    </div>
                  </div>
                ),
              },
              {
                id: "products",
                label: t("p.invest.tab.products"),
                content: (
                  <Panel title={t("p.invest.products")} subtitle={t("p.invest.productsBody")}>
                    <ShowMore
                      items={products}
                      pageSize={2}
                      getKey={(p) => p.id}
                      className="grid gap-4 md:grid-cols-2"
                      render={(p) => <ProductCard p={p} onBought={setData} />}
                    />
                  </Panel>
                ),
              },
            ]}
          />
          <p className="flex items-start gap-2 text-sm text-muted-foreground">
            <Info aria-hidden className="mt-0.5 size-4 shrink-0" />
            {pick(data, "disclaimer", lang)}
          </p>
        </div>
      )}
    </>
  );
}
