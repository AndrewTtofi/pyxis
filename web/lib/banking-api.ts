// Bank of Cyprus operations and Jinius e-invoicing (docs/ideas.md B1, B2, B3, B4, B5, B7, B9, J1).
// Every POST here is the owner's tap on a proposal: the API runs the funds check, calls the bank
// and writes the audit log.

export type BankingSuggestion = {
  key: string;
  agent: string;
  kind: string;
  title: string;
  title_el: string;
  rationale: string;
  rationale_el: string;
  impact_cents: number;
  path: string;
  payload: Record<string, unknown>;
};

export type UtilityBill = {
  bill_id: string;
  label: string;
  label_el: string;
  biller_code: string;
  biller_name: string;
  bill_number: string;
  amount_cents: number;
  due_date: string;
  status: "due" | "paid";
  proposal_id?: number | null;
  bank_status?: string | null;
  path?: string;
};

export type BankingSuggestions = {
  einvoice: BankingSuggestion[];
  payroll: BankingSuggestion[];
  utilities: UtilityBill[];
  holds: BankingSuggestion[];
};

export type LoanFacts = {
  account_id: string;
  name: string;
  currency: string;
  balance_cents: number | null;
  interest_rate_pct: number | null;
  next_payment_date: string | null;
  last_payment_date: string | null;
  maturity_date: string | null;
  remaining_installments: number | null;
};

export type StandingOrder = {
  amount_cents: number;
  frequency: "WEEKLY" | "MONTHLY" | "QUARTERLY";
  start_date: string;
  last_date: string;
  reference: string;
  order_id: string;
  bank_status: string | null;
  authorization_needed: boolean;
  source: "boc" | "demo";
  created_on: string;
};

export type HouseholdBill = UtilityBill & { payment?: { bank_status?: string | null; source?: string } | null };

export const BANKING_SUGGESTIONS_PATH = "/banking/suggestions";
export const BANKING_LOANS_PATH = "/banking/loans";
export const HOUSEHOLD_BILLS_PATH = "/personal/bills";
export const LENDER_PACK_PATH = "/reports/pdf?kind=lender";
