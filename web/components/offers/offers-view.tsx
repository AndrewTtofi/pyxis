"use client";

import { PageHeader } from "@/components/app-shell";
import { JiniusSupplierInvites } from "@/components/jinius/supplier-invites";
import { LoadError } from "@/components/load-error";
import { MarketplaceOrders } from "@/components/marketplace/marketplace-offers";
import { Skeleton } from "@/components/section";
import { useI18n } from "@/lib/i18n";
import { type OfferWorkspace, type SavingsResponse, offersApi } from "@/lib/offers-api";
import { useApi } from "@/lib/use-api";

import { SavingsHero, SwapGroups } from "./savings";
import { CompareSearch } from "./search";

/** Business "/offers" and personal "/personal/offers": yearly savings, swaps and a price comparison. */
export function OffersView({ side }: { side: OfferWorkspace }) {
  const { t } = useI18n();
  const savings = useApi<SavingsResponse>(offersApi.savingsPath(side));
  const business = side === "business";
  return (
    <>
      <PageHeader
        title={t(business ? "offers.title.business" : "offers.title.personal")}
        subtitle={t(business ? "offers.subtitle.business" : "offers.subtitle.personal")}
      />
      <div className="flex max-w-5xl min-w-0 flex-col gap-10">
        {savings.error && !savings.data && <LoadError error={savings.error} onRetry={savings.refresh} />}
        {!savings.data && !savings.error && (
          <>
            <Skeleton className="h-56 rounded-3xl" />
            <Skeleton className="h-96 rounded-2xl" />
          </>
        )}
        {savings.data && (
          <>
            <SavingsHero data={savings.data} />
            <SwapGroups data={savings.data} onChanged={savings.refresh} />
          </>
        )}
        <CompareSearch side={side} swaps={savings.data?.items ?? []} />
        {business && <JiniusSupplierInvites />}
        {!business && <MarketplaceOrders />}
      </div>
    </>
  );
}
