"use client";

import { Star, Truck } from "lucide-react";

import { formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { type Offer, tr } from "@/lib/offers-api";
import { cn } from "@/lib/utils";

/** Supplier initials, the way a banking app shows a payee. */
export function SupplierAvatar({ name, tone }: { name: string; tone: "today" | "new" }) {
  const initials = name
    .replace(/\b(Ltd|Co-op|Co|LLC)\b\.?/g, "")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase())
    .join("");
  return (
    <span
      aria-hidden
      className={cn(
        "grid size-10 shrink-0 place-items-center rounded-full text-sm font-bold",
        tone === "new" ? "bg-ink text-sea" : "bg-limestone-deep text-ink",
      )}
    >
      {initials}
    </span>
  );
}

/**
 * Today's cost as the full track; the part you keep after switching in copper. Decorative: callers give
 * the same figures as text.
 */
export function SplitBar({ today, after, dark, className }: { today: number; after: number; dark?: boolean; className?: string }) {
  const keep = today > 0 ? Math.max(0, Math.min(100, (after / today) * 100)) : 100;
  return (
    <div aria-hidden className={cn("flex h-2 w-full overflow-hidden rounded-full", dark ? "bg-white/10" : "bg-muted", className)}>
      <div className={cn("h-full", dark ? "bg-sea" : "bg-ink/70")} style={{ width: `${keep}%` }} />
      <div className="h-full flex-1 bg-copper-light" />
    </div>
  );
}

/** Business offers that are listed on the Jinius marketplace (Bank of Cyprus). */
export function JiniusTag({ offer, className }: { offer: Offer; className?: string }) {
  const { t } = useI18n();
  if (offer.marketplace !== "jinius") return null;
  return (
    <span className={cn("inline-flex shrink-0 items-center rounded-full bg-accent px-2 py-0.5 text-xs font-semibold text-verdigris-deep", className)}>
      {t("offers.jinius")}
    </span>
  );
}

const SPEC_KEYS = new Set([
  "protein_pct", "fat_pct", "decks", "trays", "capacity_l", "ram_gb", "storage_gb", "data_gb", "cover_eur", "items",
]);

/** Quality facts as short chips: grade, certifications, numeric specs, origin. */
export function QualitySpecs({ offer, className }: { offer: Offer; className?: string }) {
  const { t, lang, locale } = useI18n();
  const q = offer.quality ?? {};
  const chips: string[] = [];
  const grade = lang === "el" && typeof q.grade_el === "string" && q.grade_el ? q.grade_el : q.grade;
  if (grade) chips.push(t("offers.spec.grade", { v: String(grade) }));
  for (const c of q.certs ?? []) chips.push(c);
  for (const [k, v] of Object.entries(q)) {
    if (!SPEC_KEYS.has(k) || typeof v !== "number") continue;
    const text = k === "cover_eur" ? formatMoney(v * 100, locale) : v.toLocaleString(locale);
    chips.push(t(`offers.spec.${k}` as keyof Messages, { v: text }));
  }
  if (q.origin) chips.push(t("offers.spec.origin", { v: String(q.origin) }));
  if (chips.length === 0) return null;
  return (
    <ul className={cn("flex flex-wrap gap-1.5", className)}>
      {chips.map((c) => (
        <li key={c} className="rounded-md bg-limestone-deep px-2 py-0.5 text-xs font-medium break-words text-ink">
          {c}
        </li>
      ))}
    </ul>
  );
}

/** Delivery time and rating, the two facts people compare after price. */
export function OfferFacts({ offer, className }: { offer: Offer; className?: string }) {
  const { t, locale } = useI18n();
  return (
    <p className={cn("flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-foreground", className)}>
      {offer.delivery_days != null && offer.delivery_days > 0 && (
        <span className="inline-flex items-center gap-1.5">
          <Truck aria-hidden className="size-4 shrink-0" strokeWidth={1.8} />
          {offer.delivery_days === 1 ? t("offers.delivery1") : t("offers.delivery", { days: offer.delivery_days })}
        </span>
      )}
      {offer.rating != null && (
        <span className="inline-flex items-center gap-1.5">
          <Star aria-hidden className="size-4 shrink-0 fill-carob text-carob" strokeWidth={1.8} />
          {t("offers.rating", { rating: offer.rating.toLocaleString(locale, { maximumFractionDigits: 1 }) })}
        </span>
      )}
    </p>
  );
}

export function useOfferText() {
  const { lang } = useI18n();
  return {
    product: (o: Offer) => tr(o.product, o.product_el, lang),
    unit: (o: Offer) => tr(o.unit, o.unit_el, lang),
  };
}
