"use client";

import { Check, ShoppingBag, Store } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { btn, useMoney } from "@/components/personal/ui";
import { useI18n } from "@/lib/i18n";
import { JINIUS, type ShopResponse, jiniusApi } from "@/lib/jinius-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { JiniusMockBadge } from "./mock-badge";

/** J4: "Create my shop draft" under the growth plan's Marketplace lever. */
export function JiniusShopButton({ className }: { className?: string }) {
  const { t } = useI18n();
  const { data, refresh } = useApi<ShopResponse>(JINIUS.shop);
  const [state, setState] = useState<"idle" | "confirm" | "busy">("idle");
  const [error, setError] = useState("");
  if (!data) return null;

  const create = async () => {
    setState("busy");
    setError("");
    try {
      await jiniusApi.createShop();
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setState("idle");
    }
  };

  return (
    <div className={cn("rounded-xl border border-border bg-limestone/60 p-3", className)} data-testid="jinius-shop-cta">
      {data.shop ? (
        <div role="status" className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <p className="inline-flex items-center gap-1.5 text-sm font-semibold text-verdigris-deep">
            <Check aria-hidden className="size-4" />
            {t("jinius.shop.ready")}
          </p>
          <Link href={data.shop.preview_path} className={btn.link}>
            {t("jinius.shop.view")}
          </Link>
        </div>
      ) : state === "confirm" ? (
        <div>
          <p className="text-sm break-words text-ink">{t("jinius.shop.confirm", { count: data.draft.products.length })}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <button type="button" className={btn.primary} onClick={() => void create()}>
              <Check aria-hidden className="size-4" />
              {t("jinius.shop.create")}
            </button>
            <button type="button" className={btn.ghost} onClick={() => setState("idle")}>
              {t("jinius.shop.cancel")}
            </button>
          </div>
        </div>
      ) : (
        <div>
          <button type="button" className={btn.secondary} disabled={state === "busy"} onClick={() => setState("confirm")}>
            <Store aria-hidden className="size-4" />
            {t("jinius.shop.cta")}
          </button>
          <p className="mt-1.5 text-xs text-muted-foreground">{t("jinius.shop.ctaNote")}</p>
        </div>
      )}
      <JiniusMockBadge className="mt-2" />
      {error && (
        <p role="alert" className="mt-2 text-sm text-shortfall">
          {t("jinius.failed", { reason: error })}
        </p>
      )}
    </div>
  );
}

/** The shop draft as customers would see it on Jinius Marketplace (Pyxis-styled, labelled mock). */
export function JiniusShopPreview() {
  const { t, lang } = useI18n();
  const money = useMoney();
  const { data } = useApi<ShopResponse>(JINIUS.shop);
  if (!data) return null;
  const el = lang === "el";
  const shop = data.shop;
  return (
    <section id="shop" aria-labelledby="jinius-shop-title" className="min-w-0 scroll-mt-24">
      <div className="mb-1 flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 id="jinius-shop-title" className="text-lg font-semibold text-ink">
          {t("jinius.shop.title")}
        </h2>
        <JiniusMockBadge />
      </div>
      <p className="mb-3 text-sm text-muted-foreground">{t("jinius.shop.subtitle")}</p>
      {!shop ? (
        <div className="rounded-2xl border border-dashed border-border p-5">
          <p className="mb-3 text-sm text-muted-foreground">{t("jinius.shop.empty")}</p>
          <JiniusShopButton />
        </div>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-border bg-card" data-testid="jinius-shop-preview">
          <div className="flex flex-wrap items-center justify-between gap-3 bg-ink px-4 py-3 text-white sm:px-5">
            <div className="min-w-0">
              <p className="text-xs font-medium tracking-wide text-white/80 uppercase">{t("jinius.shop.label")}</p>
              <p className="text-lg font-semibold break-words">{el ? shop.name_el : shop.name}</p>
              <p className="text-sm text-white/80">{shop.city}</p>
            </div>
            <span className="rounded-full bg-white/15 px-3 py-1 text-xs font-semibold">{t(`jinius.shop.status.${shop.status}`)}</span>
          </div>
          <ul className="grid gap-3 p-4 sm:grid-cols-2 sm:p-5 lg:grid-cols-3">
            {shop.products.map((p) => (
              <li key={p.product_id} className="flex min-w-0 flex-col rounded-xl border border-border p-3">
                <div className="mb-2 flex aspect-[3/1] items-center justify-center rounded-lg bg-limestone">
                  <ShoppingBag aria-hidden className="size-6 text-copper-deep" />
                </div>
                <p className="font-medium break-words text-ink">{el ? p.name_el : p.name}</p>
                <p className="mt-auto pt-2 text-sm text-ink">
                  <span className="font-semibold tabular-nums">{money(p.price_cents, { precise: true })}</span>{" "}
                  <span className="text-muted-foreground">{t("jinius.shop.per", { unit: el ? p.unit_el : p.unit })}</span>
                </p>
                <button type="button" disabled className={cn(btn.secondary, "mt-2 w-full")} aria-disabled="true">
                  {t("jinius.shop.add")}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
