// Cash or loan? and Can I hire? (api/app/routers/funding.py), guided plans (api/app/routers/plans.py).
// Money is integer cents.
import { api } from "@/lib/api";

export type OptionId = "cash" | "loan";

export type FundingOption = {
  id: OptionId;
  title: string;
  title_el: string;
  lowest_cents: number;
  lowest_date: string;
  year_end_cents: number;
  owed_cents: number;
  months_under_safety: number;
  hire_month: string | null;
  blocks: string[];
  blocks_el: string[];
};

export type FundingUse = {
  id: "hire" | "buffer" | "jinius" | "deposit";
  title: string;
  title_el: string;
  detail: string;
  detail_el: string;
  value_cents: number;
  possible_cash: boolean;
  possible_loan: boolean;
  best: boolean;
};

export type HirePlan = {
  role: string;
  role_el: string;
  cost: {
    salary_month_cents: number;
    employer_month_cents: number;
    employer_rates: Record<string, number>;
    thirteenth_cents: number;
    month_cents: number;
    year_cents: number;
  };
  with_oven: boolean;
  peak_pct: number;
  weekday_pct: number;
  oven_peak_pct: number;
  combined_peak_pct: number;
  gain_month_cents: number;
  start: string | null;
  payback_month: string | null;
  payback_months: number | null;
  cash_needed_cents: number;
  year_net_cents: number;
  months: { month: string; cost_cents: number; gain_cents: number; net_cents: number }[];
  pays_for_itself: boolean;
  payroll_now_cents: number;
  payroll_after_cents: number;
  headline: string;
  headline_el: string;
  detail: string;
  detail_el: string;
  product: { product: string; product_el: string; amount_cents: number; apr: number; why: string; why_el: string } | null;
  staff_invite_href: string | null;
  payroll_href: string;
  disclaimer: string;
  disclaimer_el: string;
};

export type Comparison = {
  today: string;
  purchase: { key: "oven" | "custom"; label: string; label_el: string; amount_cents: number; date: string; gains_year_cents: number };
  recommendation: OptionId;
  headline: string;
  headline_el: string;
  reason: string;
  reason_el: string;
  for_you: string;
  for_you_el: string;
  for_bank: string;
  for_bank_el: string;
  net_vs_cash_cents: number;
  bank_interest_cents: number;
  cash: FundingOption;
  loan: FundingOption;
  loan_terms: {
    product: string;
    product_el: string;
    amount_cents: number;
    apr: number;
    term_months: number;
    monthly_cents: number;
    total_interest_cents: number;
    interest_year_cents: number;
    first_payment: string;
    grade: string | null;
    submittable: boolean;
  };
  uses: FundingUse[];
  best_use: FundingUse["id"] | null;
  hire: HirePlan | null;
  path: { date: string; cash_cents: number; loan_cents: number; source: "forecast" | "estimate" }[];
  floor_cents: number;
  fixed_month_cents: number;
  pre_approve_href: string;
  disclaimer: string;
  disclaimer_el: string;
};

export type Nudge = { show: boolean; recommendation: OptionId | null; text: string; text_el: string; href: string };

export type StepAction = { label: string; label_el: string; href: string | null; method: "POST" | null; path: string | null; body: unknown };
export type GuidedStep = {
  id: string;
  n: number;
  title: string;
  title_el: string;
  how: string;
  how_el: string;
  who: "you" | "pyxis" | "boc" | "jinius";
  who_label: string;
  who_label_el: string;
  due: string | null;
  status: "locked" | "ready" | "done";
  done_at: string | null;
  done_by: string | null;
  action: StepAction | null;
  draft: string | null;
  draft_el: string | null;
};
export type GuidedPlan = {
  id: number;
  kind: string;
  workspace: "business" | "personal";
  status: "active" | "done" | "cancelled";
  title: string;
  title_el: string;
  summary: string;
  summary_el: string;
  source: string;
  done: number;
  total: number;
  next_step_id: string | null;
  steps: GuidedStep[];
};
export type NextStep = { plan_id: number; title: string; title_el: string; done: number; total: number; step: GuidedStep };

export type PurchaseQuery = { purchase?: "oven" | "custom"; label?: string; amount?: number; date?: string };

export function compareQuery(q: PurchaseQuery): string {
  const p = new URLSearchParams();
  if (q.purchase === "custom") {
    p.set("purchase", "custom");
    if (q.label) p.set("label", q.label);
    if (q.amount) p.set("amount_cents", String(q.amount));
    if (q.date) p.set("date", q.date);
  }
  const s = p.toString();
  return `/funding/compare${s ? `?${s}` : ""}`;
}

export const fundingApi = {
  accept: (q: PurchaseQuery) =>
    api.post<{ proposal_id: number | null; plan: GuidedPlan }>("/funding/accept", {
      purchase: q.purchase ?? "oven",
      ...(q.purchase === "custom" ? { label: q.label, amount_cents: q.amount, date: q.date } : {}),
    }),
  completeStep: (planId: number, stepId: string) => api.post<GuidedPlan>(`/plans/${planId}/steps/${stepId}/complete`),
  cancel: (planId: number) => api.post<GuidedPlan>(`/plans/${planId}/cancel`),
};
