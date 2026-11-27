// Types for the growth plan (mirrors api/app/growth/plan.py and api/app/routers/growth.py).
import { api } from "@/lib/api";

export type LeverId = "oven" | "marketplace" | "suppliers";
export const LEVER_IDS: LeverId[] = ["oven", "marketplace", "suppliers"];
/** Optional lever from city data (a second counter at a high-footfall spot): off by default. */
export type OptionalLeverId = "counter";

export type CounterLocation = {
  id: string;
  name: string;
  name_el: string;
  when: string;
  when_el: string;
  place: string;
  lat: number | null;
  lon: number | null;
  url: string | null;
  fitout_cents: number;
  sales_year_cents: number;
  gain_year_cents: number;
  selected: boolean;
};

export type GrowthLever = {
  id: LeverId | OptionalLeverId;
  included: boolean;
  title: string;
  title_el: string;
  detail: string;
  detail_el: string;
  product: string;
  product_el: string;
  investment_cents: number;
  gain_year_cents: number;
  month_cents: number[];
  assumptions: Record<string, number | string | boolean | null>;
  source: "estimate" | "offers" | "unavailable";
};

export type WinWinItem = { id: string; label: string; label_el: string; value_cents: number };

export type GrowthPlan = {
  today: string;
  months: string[];
  baseline_month_cents: number[];
  with_plan_month_cents: number[];
  repayments_month_cents: number[];
  levers: GrowthLever[];
  loan: {
    product: string;
    product_el: string;
    amount_cents: number;
    apr: number;
    term_months: number;
    monthly_cents: number;
    total_interest_cents: number;
    payout_date: string | null;
    first_repayment_date: string | null;
  };
  summary: {
    gain_year_cents: number;
    repayments_year_cents: number;
    net_year_cents: number;
    coverage: number | null;
    payback_months: number | null;
  };
  win_win: { business: WinWinItem[]; bank: WinWinItem[] };
  baseline: {
    avg_net_month_cents: number;
    avg_sales_month_cents: number;
    peak_share_pct: number;
    margin_pct: number;
    thirteenth_salary_cents: number;
  };
  headline: string;
  headline_el: string;
  disclaimer: string;
  disclaimer_el: string;
  optional_levers?: GrowthLever[];
  counter_locations?: CounterLocation[];
  city_source?: { title: string; url: string; licence: string; fetched: string; attribution: string; live: boolean } | null;
};

export type GrowthApplication = {
  ref: string;
  status: "submitted";
  submitted_at: string;
  levers: (LeverId | OptionalLeverId)[];
  loan_amount_cents: number;
  monthly_cents: number;
  gain_year_cents: number;
  net_year_cents: number;
  message: string;
  message_el: string;
};

export type GrowthInputs = {
  ovenUpliftPct: number;
  marketplaceMonthCents: number;
  include: Record<LeverId, boolean>;
  counter: boolean; // optional lever, off by default
  counterLocation: string; // "" = the default spot
};

export const DEFAULT_GROWTH_INPUTS: GrowthInputs = {
  ovenUpliftPct: 8,
  marketplaceMonthCents: 90_000,
  include: { oven: true, marketplace: true, suppliers: true },
  counter: false,
  counterLocation: "",
};

export const GROWTH_APPLICATION_PATH = "/financing/growth/application";

export function growthPath(i: GrowthInputs) {
  const q = new URLSearchParams({
    oven_uplift_pct: String(i.ovenUpliftPct),
    marketplace_month_cents: String(i.marketplaceMonthCents),
    include_oven: String(i.include.oven),
    include_marketplace: String(i.include.marketplace),
    include_suppliers: String(i.include.suppliers),
  });
  // Only sent when switched on, so the default request is exactly as before.
  if (i.counter) q.set("include_counter", "true");
  if (i.counterLocation) q.set("counter_location", i.counterLocation);
  return `/financing/growth?${q}`;
}

/** Records an application for a business banker to follow up. Changes nothing in the forecast. */
export function applyForGrowth(i: GrowthInputs) {
  return api.post<GrowthApplication>("/financing/growth/apply", {
    levers: [...LEVER_IDS.filter((id) => i.include[id]), ...(i.counter ? ["counter"] : [])],
    oven_uplift_pct: i.ovenUpliftPct,
    marketplace_month_cents: i.marketplaceMonthCents,
    ...(i.counter && i.counterLocation ? { counter_location: i.counterLocation } : {}),
  });
}

// --- The 12-month path on the overview (GET /financing/growth/path) ---------------------------
export const GROWTH_TRAJECTORY_PATH = "/financing/growth/path";

export type TrajectoryPoint = {
  date: string;
  as_is_cents: number;
  plan_cents: number;
  growth_cents: number;
  source: "forecast" | "estimate";
};

export type GrowthTrajectory = {
  today: string;
  horizon_end: string;
  points: TrajectoryPoint[];
  plan_applied: boolean;
  bridge_applied: boolean;
  application: GrowthApplication | null;
  levers: LeverId[];
  summary: GrowthPlan["summary"];
  loan: GrowthPlan["loan"];
  win_win: GrowthPlan["win_win"];
  why: {
    busiest_month: number;
    busiest_month_uplift_pct: number;
    peak_share_pct: number;
    big_bill_supplier: string | null;
    big_bill_cents: number | null;
    big_bill_date: string | null;
    vat_cents: number | null;
    vat_date: string | null;
    overdue_cents: number;
  };
};
