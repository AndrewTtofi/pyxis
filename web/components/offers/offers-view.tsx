"use client";

import { useSearchParams } from "next/navigation";
import { type ReactNode, Suspense, useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { JiniusSupplierInvites } from "@/components/jinius/supplier-invites";
import { LoadError } from "@/components/load-error";
import { MarketplaceOrders } from "@/components/marketplace/marketplace-offers";
import { PicksForYou } from "@/components/marketplace/picks";
import { Skeleton } from "@/components/section";
import { PageTabs } from "@/components/ui/page-tabs";
import { useI18n } from "@/lib/i18n";
import { type OfferWorkspace, type SavingsResponse, offersApi } from "@/lib/offers-api";
import { useApi } from "@/lib/use-api";

import { SavingsHero, SwapGroups } from "./savings";
import { CompareSearch } from "./search";

/**
 * Business "/offers" and personal "/personal/offers", one thing per tab: ways to save (same-quality swaps),
 * compare prices, and Jinius (business: suppliers to invite and tenders; personal: marketplace orders).
 * `extra` is shown on the Jinius tab (the business page's best moves).
 */
export function OffersView({ side, extra }: { side: OfferWorkspace; extra?: ReactNode }) {
  return (
    <Suspense fallback={<Skeleton className="mt-8 h-96" />}>
      <Offers side={side} extra={extra} />
    </Suspense>
  );
}

function Offers({ side, extra }: { side: OfferWorkspace; extra?: ReactNode }) {
  const { t } = useI18n();
  const savings = useApi<SavingsResponse>(offersApi.savingsPath(side));
  const business = side === "business";
  const query = useSearchParams().get("q");
  // A link with ?q=… (e.g. from a loan or the assistant) opens straight on "Compare prices".
  useState(() => {
    if (query && typeof window !== "undefined" && !window.location.hash) {
      window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}#compare`);
    }
    return null;
  });
  return (
    <>
      <PageHeader
        title={t(business ? "offers.title.business" : "offers.title.personal")}
        subtitle={t(business ? "offers.subtitle.business" : "offers.subtitle.personal")}
      />
      <div className="max-w-5xl min-w-0">
        <PageTabs
          label={t("offers.tabs.label")}
          tabs={[
            // Personal: Jinius Marketplace picks from what the person already does come first.
            ...(business ? [] : [{ id: "picks", label: t("picks.tab"), content: <PicksForYou /> }]),
            {
              id: "save",
              label: t("offers.tabs.save"),
              content: (
                <div className="flex min-w-0 flex-col gap-8">
                  {savings.error && !savings.data && <LoadError error={savings.error} onRetry={savings.refresh} />}
                  {!savings.data && !savings.error && (
                    <>
                      <Skeleton className="h-40 rounded-3xl" />
                      <Skeleton className="h-72 rounded-2xl" />
                    </>
                  )}
                  {savings.data && (
                    <>
                      <SavingsHero data={savings.data} />
                      <SwapGroups data={savings.data} onChanged={savings.refresh} />
                    </>
                  )}
                </div>
              ),
            },
            {
              id: "compare",
              label: t("offers.tabs.compare"),
              content: <CompareSearch side={side} swaps={savings.data?.items ?? []} />,
            },
            business
              ? {
                  id: "jinius",
                  label: t("offers.tabs.jinius"),
                  anchors: ["jinius-suppliers"],
                  content: (
                    <div className="flex min-w-0 flex-col gap-10">
                      <JiniusSupplierInvites />
                      {extra}
                    </div>
                  ),
                }
              : { id: "orders", label: t("offers.tabs.orders"), content: <MarketplaceOrders empty={t("offers.orders.empty")} /> },
          ]}
        />
      </div>
    </>
  );
}
