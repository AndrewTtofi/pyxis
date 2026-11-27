// Types for the /reports page (mirrors api/app/routers/reports.py).

export type ReportMonth = {
  month: string; // "2026-10"
  start: string;
  end: string;
  partial: boolean;
  in_cents: number;
  out_cents: number; // negative
  net_cents: number;
  sales_cents: number;
  running_costs_cents: number; // negative
  expected_in_cents: number;
  expected_out_cents: number; // negative
};

export type PeriodKey = "last_month" | "last_3_months" | "six_months";

export type CategoryAmount = { category: string; amount_cents: number; share: number };

export type SpendingPeriod = {
  key: PeriodKey;
  start: string;
  end: string;
  total_out_cents: number;
  categories: CategoryAmount[];
};

export type WeekdayAverage = { weekday: number; average_cents: number; days: number };

export type DailySales = { date: string; card_cents: number; average_7d_cents: number | null };

export type ReportCustomer = {
  name: string;
  invoiced_cents: number;
  invoices: number;
  share: number;
  avg_days_to_pay: number | null;
  avg_days_late: number | null;
  outstanding_cents: number;
  overdue_cents: number;
};

export type ReportSupplier = { name: string; spent_cents: number; payments: number; share: number };

export type KeyFigures = {
  full_months: number;
  first_full_month: string;
  last_full_month: string;
  avg_sales_cents: number;
  avg_running_costs_cents: number;
  avg_left_cents: number;
  avg_vat_cents: number;
  avg_drawings_cents: number;
  supplier_share: number;
  last_month_sales_cents: number;
  balance_cents: number;
  avg_daily_out_cents: number;
  runway_days: number;
  avg_days_to_pay: number | null;
  payment_terms_days: number;
  outstanding_cents: number;
  overdue_cents: number;
};

export type Reports = {
  today: string;
  history_start: string;
  months: ReportMonth[];
  spending: SpendingPeriod[];
  weekdays: WeekdayAverage[];
  daily: DailySales[];
  customers: ReportCustomer[];
  suppliers: ReportSupplier[];
  key: KeyFigures;
};

export const reportsApi = { path: "/reports" };
