// Types and calls for the /cashflow page (mirrors api/app/routers/cashflow.py).
import { api } from "@/lib/api";

export type CashflowSummary = {
  today: string;
  horizon_end: string;
  opening_balance_cents: number;
  total_in_cents: number;
  total_out_cents: number;
  closing_balance_cents: number;
  lowest_balance_cents: number;
  lowest_date: string;
  first_negative_date: string | null;
  gap_cents: number;
  at_risk_cents: number;
  lowest_without_what_ifs_cents: number;
  what_if_count: number;
};

export type CashWeek = {
  start: string;
  end: string;
  in_cents: number;
  out_cents: number;
  net_cents: number;
  closing_cents: number;
  lowest_cents: number;
  lowest_date: string;
  short: boolean;
};

export type EventOrigin = "sales_model" | "recurring" | "invoice" | "bill" | "vat" | "rule" | "plan" | "what_if";

export type CashEvent = {
  id: string;
  date: string;
  end_date: string | null;
  amount_cents: number;
  label: string;
  category: string;
  origin: EventOrigin;
  changed_by: "plan" | "what_if" | null;
  adjustment_id: number | null;
};

export type PlanRow = {
  id: number;
  kind: string;
  source: "agent" | "user";
  ref_id: string | null;
  on_date: string | null;
  amount_cents: number;
  label: string;
  note: string;
  created_at: string;
  removable: boolean;
};

export type InvoiceOption = {
  id: string;
  customer: string;
  number: string;
  amount_cents: number;
  status: "open" | "overdue";
  expected_date: string | null;
};

export type BillOption = {
  id: string;
  supplier: string;
  description: string;
  amount_cents: number;
  due_date: string;
  latest_date: string;
  planned_date: string | null;
};

export type Cashflow = {
  summary: CashflowSummary;
  weeks: CashWeek[];
  events: CashEvent[];
  adjustments: PlanRow[];
  invoices: InvoiceOption[];
  bills: BillOption[];
};

export type WhatIfKind = "collection" | "bill_date" | "one_off";

export type WhatIfInput = {
  kind: WhatIfKind;
  on_date: string;
  ref_id?: string;
  amount_cents?: number;
  label?: string;
  note?: string;
};

export const cashflowApi = {
  path: "/cashflow",
  addWhatIf: (body: WhatIfInput) => api.post<PlanRow>("/cashflow/what-ifs", body),
  removeWhatIf: (id: number) => api.delete<PlanRow>(`/cashflow/what-ifs/${id}`),
};
