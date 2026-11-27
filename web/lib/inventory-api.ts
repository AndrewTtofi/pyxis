import { api } from "@/lib/api";

// ---- Types mirrored from api/app/routers/inventory.py ----
export type Condition = "new" | "good" | "fair" | "worn" | "poor";

export type Asset = {
  id: string;
  kind: string;
  category: string;
  name: string;
  name_el: string;
  purchase_date: string;
  purchase_price_cents: number;
  expected_life_years: number;
  condition: Condition;
  service_interval_months: number | null;
  next_service: string | null;
  service_cost_cents: number;
  service_provider: string | null;
  warranty_until: string | null;
  energy_kwh_day: number | null;
  issue?: string | null;
  issue_el?: string | null;
  age_years: number;
  end_of_life: string;
  years_left: number;
  life_used_pct: number;
  book_value_cents: number;
  warranty_active: boolean;
  service_trend_pct: number | null;
  service_year_cents: number;
  energy_kwh_year: number | null;
};

export type StockItem = {
  id: string;
  category: string;
  name: string;
  name_el: string;
  unit: string;
  unit_el: string;
  level: number;
  lead_days: number;
  safety_days: number;
  supplier: string | null;
  unit_price_cents: number;
  usage_per_day: number;
  usage_week: number;
  usage_basis: string;
  usage_basis_el: string;
  days_cover: number | null;
  run_out_date: string | null;
  reorder_point: number;
  below_reorder_point: boolean;
  next_delivery: string | null;
  next_delivery_bill_id: string | null;
  value_cents: number;
  status: "ok" | "low" | "reorder";
};

export type InventoryResponse = {
  today: string;
  assets: Asset[];
  stock: StockItem[];
  totals: {
    assets: number;
    book_value_cents: number;
    service_year_cents: number;
    stock_items: number;
    stock_value_cents: number;
    stock_to_reorder: number;
  };
};

export type Level = "ok" | "soon" | "now";
export type Verdict = "yes" | "tight" | "gap" | "no" | "unknown";
export type Recommendation = "free_fix" | "cash" | "in_plan" | "loan" | "gap_first" | "cash_tight" | "later";

export type CashCheck = {
  verdict: Verdict;
  date: string;
  moved: boolean;
  worst_cents: number | null;
  worst_date: string | null;
  text: string;
  text_el: string;
  floor_cents: number;
};

export type Listing = {
  id: string;
  supplier: string;
  supplier_city: string;
  product: string;
  product_el: string;
  price_cents: number;
  rating: number;
  delivery_days: number;
  same_quality: boolean;
  upgrade: boolean;
  growth_plan: boolean;
  reasons: string[];
  reasons_el: string[];
};

type Base = { enabled: boolean; method: "POST"; path: string | null; body: Record<string, unknown> | null };
export type FreeFixOption = Base & { kind: "free_fix" };
export type CashOption = Base & { kind: "cash"; in_plan: boolean; verdict: Verdict; date: string; moved: boolean; amount_cents: number };
export type LoanOptionInv = Base & {
  kind: "loan";
  product: string;
  product_el: string;
  amount_cents: number;
  apr: number;
  term_months: number;
  monthly_cents: number;
  total_interest_cents: number;
  quote_available: boolean;
  growth_plan: boolean;
  growth_applied: boolean;
  note: string | null;
  note_el: string | null;
};
export type TenderOption = Base & {
  kind: "jinius_tender";
  requested?: boolean;
  free_fix?: boolean;
  saving_id?: string;
  saving_year_cents?: number;
  supplier?: string;
  invitees?: string[];
};
export type BuyOption = Base & { kind: "jinius_buy"; listings: Listing[]; ordered_listing_id: string | null };
export type NeedOption = FreeFixOption | CashOption | LoanOptionInv | TenderOption | BuyOption;

export type Need = {
  id: string;
  kind: "service" | "replace" | "warranty" | "reorder";
  item_type: "asset" | "stock";
  item_id: string;
  item_name: string;
  item_name_el: string;
  title: string;
  title_el: string;
  why: string;
  why_el: string;
  /** One plain sentence for the owner. */
  plain: string;
  plain_el: string;
  /** OK (done or nothing to do), Now (within two weeks) or Soon. */
  level: Level;
  /** The one main action: an option kind, or "fix_gap" (close the forecast gap on Home first). */
  primary: NeedOption["kind"] | "fix_gap" | null;
  date: string;
  days_away: number;
  cost_cents: number;
  in_forecast: boolean;
  bill_id: string | null;
  quantity: number | null;
  unit: string | null;
  unit_el: string | null;
  supplier: string | null;
  cash: CashCheck | null;
  recommendation: Recommendation;
  status: "open" | "paid" | "claimed" | "ordered";
  options: NeedOption[];
  growth_plan: boolean;
};

export type NeedsResponse = {
  today: string;
  horizon_end: string;
  balance_today_cents: number;
  lowest_cents: number;
  lowest_date: string;
  buffer_cents: number;
  floor_cents: number;
  loan_quote_available: boolean;
  needs: Need[];
  totals: { count: number; open: number; cost_cents: number; cash_ok: number; loans: number };
  source_note: string;
  source_note_el: string;
};

// The loans feature's quote (api/app/loans/service.py QuoteOut), only the fields shown here.
export type LoanQuote = {
  id: number;
  amount_cents: number;
  recommended_option_id: string;
  affordability: { headline_en: string; headline_el: string; detail_en: string; detail_el: string };
  options: {
    id: string;
    product_en: string;
    product_el: string;
    term_months: number;
    apr: number;
    monthly_cents: number;
    total_interest_cents: number;
  }[];
  risk: { grade: string; submittable: boolean; headline_en: string; headline_el: string; improve_en: string[]; improve_el: string[] };
  shared: { en: string[]; el: string[]; not_shared_en: string; not_shared_el: string };
};

export type ActionResult = { status?: string; message?: string; message_el?: string; tender_id?: string | null };

export type AssetInput = Partial<
  Pick<
    Asset,
    | "name"
    | "kind"
    | "purchase_date"
    | "purchase_price_cents"
    | "expected_life_years"
    | "condition"
    | "next_service"
    | "service_cost_cents"
    | "service_provider"
    | "warranty_until"
    | "energy_kwh_day"
  >
>;
export type StockInput = Partial<Pick<StockItem, "name" | "unit" | "level" | "unit_price_cents" | "supplier" | "lead_days">> & {
  usage_per_day?: number | null;
};

export const inventoryApi = {
  path: "/inventory",
  needsPath: "/inventory/needs",
  act: (path: string, body?: Record<string, unknown> | null) => api.post<ActionResult>(path, body ?? {}),
  quote: (path: string, body: Record<string, unknown>) => api.post<LoanQuote>(path, body),
  apply: (quoteId: number, optionId: string, lang: string) =>
    api.post<{ id?: number; status?: string }>("/loans/applications", {
      workspace: "business",
      quote_id: quoteId,
      option_id: optionId,
      consent: true,
      lang,
    }),
  addAsset: (body: AssetInput) => api.post<Asset>("/inventory/assets", body),
  editAsset: (id: string, body: AssetInput) => api.put<Asset>(`/inventory/assets/${encodeURIComponent(id)}`, body),
  removeAsset: (id: string) => api.delete<{ removed: string }>(`/inventory/assets/${encodeURIComponent(id)}`),
  addStock: (body: StockInput) => api.post<StockItem>("/inventory/stock", body),
  editStock: (id: string, body: StockInput) => api.put<StockItem>(`/inventory/stock/${encodeURIComponent(id)}`, body),
  removeStock: (id: string) => api.delete<{ removed: string }>(`/inventory/stock/${encodeURIComponent(id)}`),
};

export const tr = (en: string, el: string | null | undefined, lang: string) => (lang === "el" && el ? el : en);
