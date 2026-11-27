import { api } from "@/lib/api";
import { DATA_CHANGED_EVENT } from "@/lib/use-api";
import type { MarketplaceOrder } from "@/lib/opportunities-api";

// Types mirrored from api/app/staff, api/app/personal/big_goals.py and the checkout endpoints.
export type GuideStep = {
  key: string;
  who: string;
  status: "done" | "next" | "todo";
  title_en: string;
  title_el: string;
  how_en: string;
  how_el: string;
  href: string | null;
};

export type Package = {
  free_months: number;
  salary_days_earlier: number;
  welcome_bonus_cents: number;
  headline_en: string;
  headline_el: string;
  items: { icon: "fee" | "fast" | "gift"; en: string; el: string }[];
  label_en: string;
  label_el: string;
};

export type StaffStatus = "not_invited" | "invited" | "joined" | "account_opened";
export type StaffPerson = {
  id: string;
  name: string;
  bank: "boc" | "other";
  status: StaffStatus;
  contact: string | null;
  channel: "phone" | "email" | null;
  code: string | null;
  link: string | null;
  text_en: string | null;
  text_el: string | null;
  payroll_switched: boolean;
};
export type StaffOverview = {
  business: string;
  business_el: string;
  payroll_paid: boolean;
  consent: { at: string } | null;
  people: StaffPerson[];
  counts: { total: number; invited: number; joined: number; accounts_opened: number; at_boc: number; switched: number };
  package: Package;
  owner_benefit: { at_boc: number; total: number; fee_waiver_min: number; fees_waived: boolean; lines_en: string[]; lines_el: string[]; label_en: string; label_el: string };
  headline_en: string;
  headline_el: string;
  offer_en: string;
  offer_el: string;
  shared_en: string[];
  shared_el: string[];
  not_shared_en: string;
  not_shared_el: string;
  steps: GuideStep[];
  demo: boolean;
};

export type JoinView = {
  first_name: string;
  employer: string;
  employer_el: string;
  joined: boolean;
  already_at_boc: boolean;
  account: { opened_at: string; iban_masked: string; name: string; demo: boolean } | null;
  intro_en: string;
  intro_el: string;
  package: Package;
  suggestions: { kind: string; title_en: string; title_el: string; body_en: string; body_el: string; done: boolean }[];
  steps: GuideStep[];
};

export type Factor = { key: string; status: "good" | "ok" | "weak" | "bad"; label_en: string; label_el: string; value_en: string; value_el: string; reason_en: string; reason_el: string };
export type Readiness = {
  goal_id: number;
  kind: "mortgage" | "car";
  score: number;
  ready: boolean;
  fits: boolean;
  grade: string;
  months_to_ready: number | null;
  ready_date: string | null;
  sentence_en: string;
  sentence_el: string;
  progress_pct: number;
  progress_en: string;
  progress_el: string;
  pace_cents: number;
  factors: Factor[];
  loan: { amount_cents: number; term_months: number; apr: number; monthly_cents: number; rent_replaced_cents: number; price_cents: number; deposit_pct: number; label_en: string; label_el: string };
  preapproval: { kind: "mortgage" | "car"; purpose: string; amount_cents: number; goal_id: number };
  application: { id: number; ref: string; status: string; status_en: string; status_el: string; decision: { decision: string; amount_cents: number } | null } | null;
  steps: GuideStep[];
};
export type BigGoal = {
  id: number;
  name: string;
  name_el: string;
  target_cents: number;
  saved_cents: number;
  target_date: string;
  standing_order: { amount_cents: number; start_date: string } | null;
  big: { template: "home" | "car"; kind: "mortgage" | "car"; price_cents: number; deposit_pct: number; loan_cents: number; monthly_cents: number; place: string };
  readiness: Readiness;
};
export type Template = {
  key: "home" | "car";
  kind: "mortgage" | "car";
  name_en: string;
  name_el: string;
  hint_en: string;
  hint_el: string;
  price_cents: number;
  place: string;
  deposit_pct: number;
  example: { deposit_cents: number; loan_cents: number; start_cents?: number; monthly_cents: number; months: number; ready_by: string };
};
export type BigGoals = {
  goals: BigGoal[];
  big: Template[];
  simple: { key: string; name_en: string; name_el: string; price_cents: number }[];
  rules_en: string;
  rules_el: string;
  capacity_cents: number;
  /** Cash sitting unused in the current account: the suggested head start. */
  start_cents?: number;
  today?: string;
};

export type CheckoutVerdict = {
  available: boolean;
  grade: string;
  sentence_en: string;
  sentence_el: string;
  merchant_paid_en: string;
  merchant_paid_el: string;
  alternative_en?: string;
  alternative_el?: string;
  max_price_cents?: number;
};
export type CheckoutQuote = {
  id: number;
  recommended_option_id: string;
  options: { id: string; term_months: number; apr: number; monthly_cents: number; total_interest_cents: number; product_en: string; product_el: string; risk: { grade: string } }[];
  checkout: CheckoutVerdict;
  shared: { en: string[]; el: string[]; not_shared_en: string; not_shared_el: string };
};

async function changed<T>(p: Promise<T>): Promise<T> {
  const res = await p;
  window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
  return res;
}

export const STAFF_PATH = "/staff";
export const BIG_GOALS_PATH = "/personal/goals/big";

export const b2cApi = {
  invite: (people: { id: string; contact: string }[], lang: string) =>
    changed(api.post<StaffOverview>("/staff/invitations", { consent: true, people, lang })),
  demoJoins: () => changed(api.post<StaffOverview>("/staff/demo-joins")),
  join: (code: string) => api.post<JoinView>(`/staff/join/${encodeURIComponent(code)}`),
  openAccount: (code: string, name: string, phone: string) =>
    api.post<JoinView>(`/staff/join/${encodeURIComponent(code)}/account`, { name, phone, consent: true }),
  createBig: (template: string, price_cents: number, place: string, start_cents = 0) =>
    changed(api.post<BigGoal>("/personal/goals/big", { template, price_cents, place, start_cents })),
  standingOrder: (goalId: number, amount_cents: number) =>
    changed(api.post(`/personal/goals/${goalId}/standing-order`, { amount_cents, frequency: "MONTHLY" })),
  check: (goalId: number) => changed(api.post<Readiness>(`/personal/goals/${goalId}/check`)),
  checkoutQuote: (purpose: string, amount_cents: number, merchant: string, offer_id: string) =>
    api.post<CheckoutQuote>("/loans/quote", { workspace: "personal", purpose, amount_cents, merchant, offer_id, kind: "checkout" }),
  checkout: (listing_id: string, quote_id: number, option_id: string, lang: string) =>
    changed(api.post<{ order: MarketplaceOrder | null; plan_id?: number; message: string; message_el: string }>("/marketplace/checkout", { listing_id, quote_id, option_id, consent: true, lang })),
};
