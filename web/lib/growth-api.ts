// Types for the growth plan (mirrors api/app/growth/plan.py and api/app/routers/growth.py).
import { api } from "@/lib/api";

export type LeverId = "oven" | "marketplace" | "suppliers";
export const LEVER_IDS: LeverId[] = ["oven", "marketplace", "suppliers"];

export type GrowthLever = {
  id: LeverId;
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
};

export type GrowthApplication = {
  ref: string;
  status: "submitted";
  submitted_at: string;
  levers: LeverId[];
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
};

export const DEFAULT_GROWTH_INPUTS: GrowthInputs = {
  ovenUpliftPct: 8,
  marketplaceMonthCents: 90_000,
  include: { oven: true, marketplace: true, suppliers: true },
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
  return `/financing/growth?${q}`;
}

/** Records an application for a business banker to follow up. Changes nothing in the forecast. */
export function applyForGrowth(i: GrowthInputs) {
  return api.post<GrowthApplication>("/financing/growth/apply", {
    levers: LEVER_IDS.filter((id) => i.include[id]),
    oven_uplift_pct: i.ovenUpliftPct,
    marketplace_month_cents: i.marketplaceMonthCents,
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
