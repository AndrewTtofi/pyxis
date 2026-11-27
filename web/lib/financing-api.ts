// Types and maths for the /financing page (mirrors api/app/routers/financing.py).
import { api, type Proposal } from "@/lib/api";

export type FinancingSituation = {
  gap_cents: number;
  lowest_balance_cents: number;
  lowest_date: string;
  first_negative_date: string | null;
  baseline_gap_cents: number;
  closed_by_plan_cents: number;
  pending_actions: number;
  gap_if_pending_approved_cents: number;
  cash_buffer_cents: number;
  below_buffer_cents: number;
  horizon_end: string;
};

export type ScheduleRow = {
  n: number;
  date: string;
  payment_cents: number;
  principal_cents: number;
  interest_cents: number;
  balance_cents: number;
};

export type PathPoint = { date: string; without_cents: number; with_cents: number };

export type FinancingOffer = {
  proposal_id: number;
  status: Proposal["status"];
  product: string;
  amount_cents: number;
  payout_date: string;
  apr: number;
  term_months: number;
  monthly_cents: number;
  total_interest_cents: number;
  total_repayable_cents: number;
  gap_cents: number;
  gap_date: string;
  application_ref: string | null;
  decided_at: string | null;
  lowest_without_cents: number;
  lowest_without_date: string;
  lowest_with_cents: number;
  lowest_with_date: string;
  schedule: ScheduleRow[];
  next_repayment: ScheduleRow | null;
  paid_cents: number;
  outstanding_cents: number;
  repayments_in_forecast: boolean;
  repayments_in_horizon_cents: number;
  path: PathPoint[];
};

export type FinancingOption = {
  id: "loan" | "overdraft" | "invoice";
  amount_cents: number;
  cost_cents: number;
  apr: number;
  covers_gap: boolean;
  months: number | null;
  monthly_cents: number | null;
  days_used: number | null;
  fee_cents: number | null;
  invoice_count: number | null;
  invoice_total_cents: number | null;
  chased_count: number | null;
  days: number | null;
};

export type LenderView = {
  months: { month: string; card_cents: number }[];
  avg_monthly_card_cents: number;
  lowest_month_share: number;
  card_days_share: number;
  invoices_paid: number;
  invoices_paid_on_time: number;
  avg_days_late: number;
  overdue_count: number;
  overdue_cents: number;
  vat_returns_paid: number;
  vat_returns_due: number;
  regular_months_paid: number;
  existing_loan_repayments: boolean;
  indicative_limit_cents: number;
};

export type Financing = {
  today: string;
  situation: FinancingSituation;
  offer: FinancingOffer | null;
  options: FinancingOption[];
  lender: LenderView;
};

export const FINANCING_PATH = "/financing";

/** Applying the offer is the same approval as on the overview, so the plan stays consistent. */
export function applyOffer(proposalId: number) {
  return api.post<Proposal>(`/proposals/${proposalId}/approve`);
}

/** Standard annuity: monthly payment in cents for a principal at an annual rate over n months. */
export function annuity(principalCents: number, apr: number, months: number) {
  if (months <= 0 || principalCents <= 0) return { monthly: 0, total: 0, interest: 0 };
  const r = apr / 12;
  const monthly = r === 0 ? principalCents / months : (principalCents * r) / (1 - (1 + r) ** -months);
  const total = Math.round(monthly) * months;
  return { monthly: Math.round(monthly), total, interest: total - principalCents };
}

export function formatRate(apr: number, locale: string) {
  return (apr * 100).toLocaleString(locale, { maximumFractionDigits: 1, minimumFractionDigits: 1 });
}
