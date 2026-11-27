import { API_URL, api, ApiError } from "@/lib/api";
import { DATA_CHANGED_EVENT } from "@/lib/use-api";

// ---- Types mirrored from api/app/routers/opportunities.py and partner_jinius.py ----------------
export type OpportunityStatus =
  | "open"
  | "submitted"
  | "in_review"
  | "approved"
  | "needs_info"
  | "declined"
  | "won"
  | "dismissed"
  | "expired";

export type Flow = { date: string; amount_cents: number; kind: "cost" | "receipt"; label: string; label_el: string };
export type RiskFactor = { key: string; tone: "good" | "watch" | "risk"; text: string; text_el: string };
export type Risk = { grade: "A" | "B" | "C" | "D" | "E"; score: number; factors: RiskFactor[] };
export type SnippetPoint = { date: string; without_cents: number; with_cents: number };
export type CashEffect = {
  up_front_cents: number;
  first_cost_date: string | null;
  first_payment_date: string | null;
  days_waiting: number;
  net_in_horizon_cents: number;
  lowest_without_cents: number;
  lowest_without_date: string;
  lowest_with_cents: number;
  lowest_with_date: string;
  needs_financing: boolean;
  financing_cents: number;
  snippet: SnippetPoint[];
};
export type Assessment = {
  decision: "approved" | "needs_info" | "declined";
  terms: { payment_days?: number; credit_limit_cents?: number; fee_pct?: number; notes?: string; notes_el?: string };
  reason: string;
  by: "auto" | "portal";
  at: string;
  owner_confirmed_at?: string;
};
export type Buyer = { name: string; type: "private" | "public"; city: string; on_jinius: boolean; rating: number | null; orders_on_jinius: number };

export type Opportunity = {
  id: string;
  kind: "marketplace_order" | "tender" | "credit_terms";
  channel: string;
  channel_el: string;
  title: string;
  title_el: string;
  summary: string;
  summary_el: string;
  buyer: Buyer;
  received_on: string;
  expires_on: string;
  deliveries: { date: string; value_cents: number; pay_after_days: number; label: string; label_el: string }[];
  value_cents: number;
  cost_cents: number;
  margin_cents: number;
  margin_pct: number;
  review: "auto" | "manual";
  requested_terms: { payment_days?: number; credit_limit_cents?: number; channel?: string };
  status: OpportunityStatus;
  flows: Flow[];
  capacity: { ok: boolean; hours_needed_week: number; spare_hours_week: number };
  cash: CashEffect;
  risk: Risk;
  financing: {
    needed: boolean;
    amount_cents: number;
    quote: { workspace: "business"; purpose: string; amount_cents: number; merchant: string; offer_id: string };
  };
  shared: { key: string; label: string; label_el: string }[];
  not_shared: string;
  not_shared_el: string;
  partner_ref: string | null;
  submitted_at: string | null;
  assessment: Assessment | null;
  won: { at: string; adjustment_ids: number[]; cash: CashEffect } | null;
  message?: string;
  message_el?: string;
};

export type OpportunitiesResponse = {
  as_of: string;
  items: Opportunity[];
  open: number;
  waiting: number;
  answered: number;
  auto_assess_seconds: number;
};

export type Listing = {
  id: string;
  category: string;
  title: string;
  title_el: string;
  merchant: string;
  merchant_city: string;
  price_cents: number;
  delivery_days: number;
  delivery_fee_cents: number;
  total_cents: number;
  rating: number;
  reviews: number;
  label: string;
  label_el: string;
  cash_ok: boolean | null;
};
export type MarketplaceSearch = {
  query: string;
  category: string | null;
  category_label: string;
  category_label_el: string;
  items: Listing[];
  balance_cents: number | null;
};
export type OrderStatus = "placed" | "confirmed" | "shipped" | "delivered" | "cancelled";
export type MarketplaceOrder = {
  id: number;
  ref: string;
  status: OrderStatus;
  listing: Pick<Listing, "id" | "title" | "title_el" | "category" | "merchant" | "merchant_city" | "price_cents" | "delivery_fee_cents" | "delivery_days" | "rating">;
  amount_cents: number;
  pay_with: "cash" | "loan" | "instalments";
  application_id: string | null;
  merchant_payment?: { by: "boc" | "customer"; status: string; amount_cents: number; label_en: string; label_el: string };
  instalments?: { count: number; monthly_cents: number; apr: number; first_date: string | null } | null;
  delivery_by: string;
  buyer: { name: string; city: string };
  history: { status: OrderStatus; at: string; by: string; note?: string }[];
  placed_at: string;
  label: string;
  label_el: string;
  message?: string;
  message_el?: string;
};

export const OPPORTUNITIES_PATH = "/opportunities";
export const marketplacePaths = {
  search: (q: string, workspace: "personal" | "business" = "personal") =>
    `/marketplace/search?q=${encodeURIComponent(q)}&workspace=${workspace}`,
  orders: "/marketplace/orders",
};

async function changed<T>(p: Promise<T>): Promise<T> {
  const res = await p;
  window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
  return res;
}

export const opportunitiesApi = {
  accept: (id: string) => changed(api.post<Opportunity>(`/opportunities/${encodeURIComponent(id)}/accept`, { consent: true })),
  dismiss: (id: string) => changed(api.post<Opportunity>(`/opportunities/${encodeURIComponent(id)}/dismiss`)),
  confirm: (id: string) => changed(api.post<Opportunity>(`/opportunities/${encodeURIComponent(id)}/confirm`)),
  order: (listingId: string, payWith: "cash" | "loan", applicationId?: string) =>
    changed(
      api.post<MarketplaceOrder>("/marketplace/orders", {
        listing_id: listingId,
        pay_with: payWith,
        ...(applicationId ? { application_id: applicationId } : {}),
      }),
    ),
};

// ---- Partner portal (Jinius) -----------------------------------------------------------------
export type PartnerOpportunity = {
  id: number;
  ref: string;
  opportunity_id: string;
  status: "submitted" | "in_review" | "approved" | "needs_info" | "declined";
  kind: Opportunity["kind"];
  channel: string;
  title: string;
  title_el: string;
  buyer: string;
  business: string;
  value_cents: number;
  risk_grade: Risk["grade"];
  needs_financing: boolean;
  review: "auto" | "manual";
  submitted_at: string;
  decided_at: string | null;
  updated_at: string | null;
  owner_confirmed: boolean;
};
export type InvoiceHistory = {
  invoices: number;
  invoiced_cents: number;
  paid: number;
  paid_on_time_pct: number | null;
  avg_days_to_pay: number | null;
  overdue: number;
  public_sector: number;
};
export type PartnerOpportunityDetail = PartnerOpportunity & {
  submission: {
    opportunity_id: string;
    opportunity: Pick<Opportunity, "id" | "kind" | "channel" | "title" | "title_el" | "summary" | "summary_el" | "buyer" | "deliveries" | "value_cents" | "cost_cents" | "margin_cents" | "margin_pct" | "requested_terms" | "received_on" | "expires_on">;
    business: { name: string; city: string; sector: string };
    verified: {
      invoice_history: InvoiceHistory;
      delivery_record: { marketplace_orders_90d: number; marketplace_cents_90d: number; disputes: number; mock: boolean };
    };
    forecast: Pick<CashEffect, "lowest_without_cents" | "lowest_without_date" | "lowest_with_cents" | "lowest_with_date" | "up_front_cents" | "first_cost_date" | "first_payment_date" | "needs_financing" | "financing_cents" | "snippet">;
    capacity: Opportunity["capacity"];
    risk: Risk;
    consent: { at: string; shared: string[]; shared_labels?: { key: string; label: string; label_el: string }[]; as_of: string };
  };
  assessment: Assessment | null;
};

/** Calls with the partner key (the portal never uses the customer's session). */
async function partnerRequest<T>(key: string, method: "GET" | "POST", path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${API_URL}/partner/v1/jinius${path}`, {
    method,
    cache: "no-store",
    headers: { "X-Partner-Key": key, ...(body === undefined ? {} : { "Content-Type": "application/json" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = `${method} ${path} failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      /* non-JSON */
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

export const jiniusPartnerApi = {
  opportunities: (key: string) => partnerRequest<{ items: PartnerOpportunity[]; count: number }>(key, "GET", "/opportunities"),
  opportunity: (key: string, id: number) => partnerRequest<PartnerOpportunityDetail>(key, "GET", `/opportunities/${id}`),
  assess: (
    key: string,
    id: number,
    body: { decision: Assessment["decision"]; reason: string; terms?: { payment_days?: number; credit_limit_cents?: number; notes?: string } },
  ) => partnerRequest<PartnerOpportunityDetail>(key, "POST", `/opportunities/${id}/assessment`, body),
  orders: (key: string) => partnerRequest<{ items: MarketplaceOrder[]; count: number }>(key, "GET", "/orders"),
  orderStatus: (key: string, id: number, status: Exclude<OrderStatus, "placed">, note = "") =>
    partnerRequest<MarketplaceOrder>(key, "POST", `/orders/${id}/status`, { status, note }),
};
