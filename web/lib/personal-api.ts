// Types for the personal finance API (see docs/personal-api.md).

export type AccountKind = "current" | "savings" | "card" | "investment";

export type PersonalAccount = {
  id: string;
  kind: AccountKind;
  name: string;
  name_el: string;
  iban_masked: string;
  balance_cents: number;
};

export type Category = {
  key: string;
  label: string;
  label_el: string;
  spent_cents: number;
  budget_cents: number;
  last_month_cents: number;
};

export type PersonalOverview = {
  person: { name: string; first_name: string };
  as_of: string;
  net_worth_cents: number;
  accounts: PersonalAccount[];
  month: {
    label: string;
    income_cents: number;
    spent_cents: number;
    saved_cents: number;
    savings_rate_pct: number;
    days_left: number;
  };
  categories: Category[];
  history: { month: string; income_cents: number; spent_cents: number }[];
  upcoming: { date: string; label: string; label_el: string; amount_cents: number }[];
  insights: { id: string; title: string; title_el: string; yearly_saving_cents: number; href: string }[];
  /** Present when the data is an uploaded statement (docs/own-data.md). */
  source?: "import";
  data_until?: string | null;
};

export type PersonalTransaction = {
  id: string;
  date: string;
  merchant: string;
  category: string;
  amount_cents: number;
};

export type SuggestionKind = "cancel_subscription" | "move_idle_cash" | "round_up" | "budget" | "switch_plan";

export type Suggestion = {
  id: string;
  kind: SuggestionKind;
  title: string;
  title_el: string;
  body: string;
  body_el: string;
  yearly_saving_cents: number;
  action_label: string;
  action_label_el: string;
  status: "proposed" | "approved" | "dismissed";
};

export type Goal = {
  id: number;
  name: string;
  target_cents: number;
  saved_cents: number;
  target_date: string;
  monthly_needed_cents: number;
  on_track: boolean;
};

export type Savings = {
  emergency_fund: { target_cents: number; current_cents: number; months_covered: number; target_months: number };
  goals: Goal[];
  subscriptions: {
    merchant: string;
    monthly_cents: number;
    last_used_days_ago: number | null;
    flag: "unused" | "duplicate" | "price_rise" | null;
  }[];
  suggestions: Suggestion[];
  round_up: { enabled: boolean; monthly_estimate_cents: number };
};

export type Risk = "cautious" | "balanced" | "growth";

export type Product = {
  id: string;
  name: string;
  name_el: string;
  provider: string;
  kind: string;
  risk: number;
  expected_return_pct: number;
  min_cents: number;
  liquidity: string;
  liquidity_el: string;
  description: string;
  description_el: string;
  fits: boolean;
};

export type Invest = {
  investable_cents: number;
  profile: { risk: Risk; horizon_years: number; monthly_cents: number };
  allocation: { key: string; label: string; label_el: string; pct: number }[];
  expected_return_pct: number;
  projection: { year: number; cash_cents: number; invested_cents: number }[];
  products: Product[];
  holdings: { product_id: string; amount_cents: number; since: string }[];
  disclaimer: string;
  disclaimer_el: string;
};

/** Pick the English or Greek variant of a field pair like `title` / `title_el`. */
export function pick<T extends Record<string, unknown>>(obj: T, key: keyof T & string, lang: "en" | "el"): string {
  const el = obj[`${key}_el` as keyof T];
  return String(lang === "el" && typeof el === "string" && el ? el : obj[key]);
}
