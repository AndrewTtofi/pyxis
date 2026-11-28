"use client";

import { type KeyboardEvent, useEffect, useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { CityPrepTips } from "@/components/city/city-prep";
import { MoreDetails } from "@/components/ui/decision";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { useI18n } from "@/lib/i18n";
import { type InventoryResponse, type NeedsResponse, inventoryApi } from "@/lib/inventory-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { EquipmentPanel } from "./equipment";
import { NeedsPanel } from "./needs";
import { Runway } from "./runway";
import { StockPanel } from "./stock";

const TABS = ["equipment", "stock", "needs"] as const;
type Tab = (typeof TABS)[number];
const DEFAULT: Tab = "needs";

function fromHash(): Tab {
  const h = window.location.hash.slice(1).toLowerCase();
  return (TABS as readonly string[]).includes(h) ? (h as Tab) : DEFAULT;
}

/** "/inventory": the 90-day runway of what the kit will cost, then Equipment · Stock · Upcoming needs. */
export function InventoryView() {
  const { t } = useI18n();
  const inv = useApi<InventoryResponse>(inventoryApi.path);
  const needs = useApi<NeedsResponse>(inventoryApi.needsPath);
  const [tab, setTab] = useState<Tab>(DEFAULT);

  useEffect(() => {
    const sync = () => setTab(fromHash());
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  const select = (next: Tab, focus = false) => {
    setTab(next);
    const url = new URL(window.location.href);
    url.hash = next === DEFAULT ? "" : next;
    window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
    if (focus) document.getElementById(`inv-tab-${next}`)?.focus();
  };

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const i = TABS.indexOf(tab);
    const n = TABS.length;
    const next = e.key === "ArrowRight" ? (i + 1) % n : e.key === "ArrowLeft" ? (i - 1 + n) % n : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : null;
    if (next === null) return;
    e.preventDefault();
    select(TABS[next], true);
  };

  const refresh = async () => {
    await Promise.all([inv.refresh(), needs.refresh()]);
  };

  const error = inv.error ?? needs.error;
  return (
    <>
      <PageHeader title={t("inv.title")} subtitle={t("inv.subtitle")} />
      <div className="flex max-w-5xl min-w-0 flex-col gap-8">
        {error && !(inv.data && needs.data) && <LoadError error={error} onRetry={refresh} />}
        {needs.data ? <Runway data={needs.data} /> : !error && <Skeleton className="h-52 rounded-3xl" />}
        {/* Smart Nicosia: what the city's busy (or quiet) weeks mean for stock and deliveries. */}
        <MoreDetails summary={t("cityLife.prep.stockTitle")} testId="inventory-city-more">
          <CityPrepTips kinds={["stock", "delivery"]} title={t("cityLife.prep.stockTitle")} testId="inventory-city-tips" />
        </MoreDetails>

        <div className="min-w-0">
          <div role="tablist" aria-label={t("inv.tabs")} onKeyDown={onKeyDown} className="grid grid-cols-3 border-b border-border sm:flex sm:gap-2">
            {TABS.map((k) => {
              const selected = k === tab;
              const count = k === "needs" ? (needs.data?.totals.open ?? 0) : k === "stock" ? (inv.data?.totals.stock_to_reorder ?? 0) : 0;
              return (
                <button
                  key={k}
                  id={`inv-tab-${k}`}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  aria-controls={`inv-panel-${k}`}
                  tabIndex={selected ? 0 : -1}
                  onClick={() => select(k)}
                  className={cn(
                    "-mb-px inline-flex min-h-11 min-w-0 items-center justify-center gap-1.5 border-b-2 px-1 text-sm font-semibold sm:px-4 sm:text-base",
                    "focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-verdigris",
                    selected ? "border-ink text-ink" : "border-transparent text-muted-foreground hover:text-ink",
                  )}
                >
                  {k === "needs" ? (
                    <>
                      <span className="truncate sm:hidden">{t("inv.tab.needsShort")}</span>
                      <span className="hidden truncate sm:inline">{t("inv.tab.needs")}</span>
                    </>
                  ) : (
                    <span className="truncate">{t(`inv.tab.${k}`)}</span>
                  )}
                  {count > 0 && (
                    <span className="rounded-full bg-copper-deep px-1.5 text-xs leading-5 font-bold text-white tabular-nums">{count}</span>
                  )}
                </button>
              );
            })}
          </div>
          {TABS.map((k) => (
            <div
              key={k}
              id={`inv-panel-${k}`}
              role="tabpanel"
              aria-labelledby={`inv-tab-${k}`}
              tabIndex={0}
              hidden={k !== tab}
              className="pt-6 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-verdigris"
            >
              {k === tab &&
                (k === "needs" ? (
                  needs.data ? (
                    <NeedsPanel data={needs.data} onChanged={refresh} />
                  ) : (
                    <Skeleton className="h-96 rounded-2xl" />
                  )
                ) : inv.data ? (
                  k === "equipment" ? (
                    <EquipmentPanel data={inv.data} needs={needs.data} onChanged={refresh} />
                  ) : (
                    <StockPanel data={inv.data} onChanged={refresh} />
                  )
                ) : (
                  <Skeleton className="h-96 rounded-2xl" />
                ))}
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
