// Types for the Smart Nicosia page (mirrors api/app/routers/city.py, contract in docs/smart-nicosia.md).
import { api } from "@/lib/api";
import type { Lang } from "@/lib/i18n";

export type CityEventKind = "market" | "festival" | "sales" | "roadworks" | "parking";
export type Partner = "boc" | "jinius" | "pyxis";
export type Level = "ok" | "watch" | "squeezed";

export type CityWeek = {
  start: string;
  end: string;
  footfall_index: number;
  expected_sales_cents: number;
  normal_sales_cents: number;
  effect_cents: number;
};

export type CityEvent = {
  id: string;
  kind: CityEventKind;
  name: string;
  place: string;
  start: string;
  end: string;
  source: string;
  in_forecast: boolean;
  footfall_index: number | null;
  uplift: number | null;
  effect_cents: number | null;
};

export type CitySuggestion = { id: string; partner: Partner; title: string; body: string; href: string; cta: string };

export type CityOverview = {
  today: string;
  horizon_end: string;
  lang: Lang;
  sample: boolean;
  source_label: string;
  source_note: string;
  shop: { street: string; area: string; sector: string };
  signal_enabled: boolean;
  weeks: CityWeek[];
  events: CityEvent[];
  expected_sales_cents: number;
  normal_sales_cents: number;
  total_effect_cents: number;
  suggestions: CitySuggestion[];
};

export type StreetWeek = { start: string; footfall_index: number; tight_pct: number; tight_count: number; level: Level };

export type Street = {
  id: string;
  name: string;
  district: string;
  businesses: number;
  is_your_street: boolean;
  weeks: StreetWeek[];
  worst_week: string;
  worst_tight_pct: number;
  squeezed_weeks: number;
};

export type EventReach = {
  id: string;
  kind: CityEventKind;
  name: string;
  start: string;
  end: string;
  streets: number;
  businesses: number;
  street_ids: string[];
  direction: "up" | "down";
};

export type Municipality = {
  today: string;
  lang: Lang;
  sample: boolean;
  source_label: string;
  cohort_note: string;
  k_min: number;
  businesses: number;
  streets_shown: number;
  groups_hidden: number;
  week_starts: string[];
  streets: Street[];
  events: EventReach[];
  insights: { id: string; text: string }[];
};

// ---- What you owe the city (GET /city/fees, POST /city/fees/{id}/pay) ----------------------
export type FeePayer = "business" | "household";
export type FeePayment = { method: "boc" | "jcc"; reference: string; execution_date: string | null; pay_url: string | null; at: string };
export type FeeItem = {
  id: string;
  payer: FeePayer;
  kind: "refuse" | "licence" | "professional_tax";
  period: string;
  name: string;
  basis: string;
  amount_cents: number;
  estimate: boolean;
  due: string;
  days_left: number;
  inside_horizon: boolean;
  in_forecast: boolean;
  status: "due" | "scheduled" | "link";
  payment: FeePayment | null;
};
export type CityFees = {
  today: string;
  lang: Lang;
  payer: FeePayer;
  horizon_end: string;
  payee: string;
  payee_account: string;
  items: FeeItem[];
  total_cents: number;
  next_due: string | null;
  not_owed: { id: string; name: string; reason: string }[];
  facts: { id: string; text: string; source: string; url: string }[];
  due_note: string;
  forecast_note: string;
};

export function payFee(id: string, method: "boc" | "jcc") {
  return api.post<FeeItem>(`/city/fees/${encodeURIComponent(id)}/pay`, { method });
}

// ---- Roadworks policy simulator (GET /city/roadworks, POST /city/roadworks/bridge) ---------
export type WorksScenario = {
  start: string;
  end: string;
  shift_weeks: number;
  streets: number;
  businesses: number;
  below_buffer: number;
  pushed_below: number;
  sales_at_risk_cents: number;
  bridge_cents: number;
};
export type StreetResult = { below_buffer: number; pushed_below: number; worst_pct: number; sales_at_risk_cents: number; bridge_cents: number };
export type BridgeRequest = { ref: string; audience: "shop" | "street"; works_id: string; shift_weeks: number; amount_cents: number; businesses: number; at: string };
export type Roadworks = {
  today: string;
  lang: Lang;
  sample: boolean;
  source: string;
  k_min: number;
  works: { id: string; name: string; place: string; start: string; end: string; streets: number; businesses: number }[];
  selected: string;
  shift_min: number;
  shift_max: number;
  planned: WorksScenario;
  moved: WorksScenario;
  best: WorksScenario;
  streets: { id: string; name: string; businesses: number; is_your_street: boolean; footfall_index: number; planned: StreetResult; moved: StreetResult }[];
  groups_hidden: number;
  insight: string;
  car_parks: { name: string; distance_m: number; url: string | null }[];
  car_parks_source: { title: string; url: string; licence: string; fetched: string; attribution: string; live: boolean };
  closures: Closure[];
  closures_total: number;
  closures_source: OpenDataSource;
  shop_offer: {
    product: string;
    amount_cents: number;
    term_months: number;
    apr: number;
    monthly_cents: number;
    lost_sales_cents: number;
    start: string;
    end: string;
  } | null;
  requests: BridgeRequest[];
};

export type Closure = { street: string; distance_m: number; reported: string | null };
export type OpenDataSource = { title: string; url: string; licence: string; fetched: string; live: boolean };

// ---- Real Nicosia data around the shop (GET /city/live) -------------------------------------
export type CityLive = {
  today: string;
  live: boolean;
  events: { name: string; start: string; end: string; time: string; venue: string; url: string }[];
  events_source: OpenDataSource;
  closures_total: number;
  closures_near_shop: Closure[];
  closures_source: OpenDataSource;
};

// ---- Weather risk, parking pricing, bus nudge (separate from the base forecast) --------------
export type CityWeather = {
  today: string;
  days: { date: string; rain_mm: number; temp_max_c: number; market_day: boolean; impact_pct: number; takings_cents: number; effect_cents: number }[];
  total_effect_cents: number;
  in_forecast: boolean;
  summary: string;
  source: OpenDataSource;
};
export type ParkingPricing = {
  today: string;
  base_cents: number;
  areas: {
    car_park: string;
    url: string | null;
    street: string;
    distance_m: number;
    closures_nearby: number;
    weeks: { start: string; demand_index: number; price_cents: number; change_cents: number; reasons: string[] }[];
  }[];
  summary: string;
  sources: Record<string, OpenDataSource>;
};
export type Mobility = {
  today: string;
  fuel_month_cents: number;
  parking_month_cents: number;
  bus_days_per_week: number;
  fare_cents: number;
  saved_month_cents: number;
  fares_month_cents: number;
  net_month_cents: number;
  home_label: string;
  stop_home: { name: string; distance_m: number } | null;
  stop_work: { name: string; distance_m: number } | null;
  bike_work: { name: string; distance_m: number; bikes: number | null } | null;
  headline: string;
  sources: Record<string, OpenDataSource>;
};

export function requestBridge(worksId: string, shiftWeeks: number, audience: "shop" | "street") {
  return api.post<BridgeRequest>("/city/roadworks/bridge", { works_id: worksId, shift_weeks: shiftWeeks, audience });
}

export const cityPaths = {
  overview: (lang: Lang) => `/city/overview?lang=${lang}`,
  municipality: (lang: Lang) => `/city/municipality?lang=${lang}`,
  live: (lang: Lang) => `/city/live?lang=${lang}`,
  weather: (lang: Lang) => `/city/weather?lang=${lang}`,
  parking: (lang: Lang) => `/city/parking-pricing?lang=${lang}`,
  mobility: (lang: Lang) => `/city/mobility?lang=${lang}`,
  pulsePdf: (lang: Lang) => `/city/pulse.pdf?lang=${lang}`,
  fees: (lang: Lang, payer: FeePayer) => `/city/fees?lang=${lang}&payer=${payer}`,
  roadworks: (lang: Lang, worksId: string, shiftWeeks: number) =>
    `/city/roadworks?lang=${lang}&works_id=${encodeURIComponent(worksId)}&shift_weeks=${shiftWeeks}`,
};

export const DEFAULT_WORKS = "roadworks-onasagorou-2027";
