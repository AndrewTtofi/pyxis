// Types for GET /ledger (api/app/routers/ledger.py). Money is integer cents EUR, dates are ISO.

export type ProposalRef = { id: number; kind: string; status: string; title: string; title_el: string };

export type Bucket = { key: string; amount_cents: number; count: number };

export type InvoiceState = "open" | "overdue" | "reminder_sent" | "expected";
export type BillState = "due" | "overdue" | "scheduled" | "moved";

export type InvoiceItem = {
  invoice_id: string;
  number: string;
  customer_id: string | null;
  customer_name: string;
  issue_date: string;
  due_date: string;
  amount_cents: number;
  state: InvoiceState;
  days_overdue: number;
  expected_date: string | null;
  reminder_sent_on: string | null;
  pending_proposal: ProposalRef | null;
};

export type BillItem = {
  bill_id: string;
  supplier_id: string;
  supplier_name: string;
  description: string;
  due_date: string;
  latest_date: string;
  amount_cents: number;
  state: BillState;
  days_overdue: number;
  pay_date: string;
  pending_proposal: ProposalRef | null;
};

export type PaidInvoice = {
  number: string;
  issue_date: string;
  due_date: string;
  paid_date: string;
  amount_cents: number;
  days_late: number;
};

export type LedgerCustomer = {
  customer_id: string;
  name: string;
  email: string | null;
  usual_delay_days: number | null;
  paid_count: number;
  on_time_count: number;
  open_cents: number;
  history: PaidInvoice[];
};

export type Ledger = {
  today: string;
  source: "demo" | "jinius";
  receivables: {
    total_cents: number;
    overdue_cents: number;
    expected_30d_cents: number;
    at_risk_cents: number;
    count: number;
    ageing: Bucket[];
    items: InvoiceItem[];
    customers: LedgerCustomer[];
  };
  payables: {
    total_cents: number;
    due_14d_cents: number;
    scheduled_cents: number;
    count: number;
    ageing: Bucket[];
    items: BillItem[];
  };
  sales: { days: number; total_cents: number; count: number };
};

export const LEDGER_PATH = "/ledger";
