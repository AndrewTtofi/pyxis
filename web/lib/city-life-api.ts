// Smart Nicosia inside the business and for a resident (mirrors api/app/signals/city_life.py,
// contract in docs/smart-nicosia.md → "Smart Nicosia everywhere").
import { api } from "@/lib/api";
import type { CityEventKind } from "@/lib/city-api";
import type { Lang } from "@/lib/i18n";

// ---- Business (GET /city/prep) ------------------------------------------------------------
export type CityMark = { id: string; kind: CityEventKind; name: string; start: string; end: string; uplift: number; direction: "up" | "down" };
export type PrepTip = { id: string; event_id: string; kind: "stock" | "staff" | "delivery"; text: string; href: string };
export type CityPrep = {
  today: string;
  lang: Lang;
  sample: boolean;
  source_label: string;
  signal_enabled: boolean;
  headline: string | null;
  headline_event_id: string | null;
  marks: CityMark[];
  tips: PrepTip[];
};

// ---- Resident (GET /city/resident, POST /city/resident/local/{id}/order) --------------------
export type ResidentCard = {
  id: string;
  kind: "fees" | "parking" | "route" | "events" | "transport" | "local";
  partner: "boc" | "jinius" | "nicosia" | "pyxis";
  title: string;
  body: string;
  amount_cents: number | null;
  href: string;
  cta: string;
  action: "pay_fee" | "order_local" | null;
  target_id: string | null;
};
export type WeekendEvent = { id: string; name: string; place: string; day: string; time: string; price_cents: number; free: boolean; url: string };
export type LocalShop = { id: string; name: string; street: string; what: string; basket_cents: number; pickup: string; ordered: boolean; reference: string | null };
export type Resident = {
  today: string;
  lang: Lang;
  sample: boolean;
  source_label: string;
  home_label: string;
  route_name: string;
  headline: string;
  cards: ResidentCard[];
  weekend_start: string;
  weekend_end: string;
  weekend: WeekendEvent[];
  closures: string[];
  works: { id: string; name: string; place: string; start: string; end: string }[];
  parking: {
    month_cents: number;
    trips_month: number;
    car_park: string;
    walk_minutes: number;
    street_cents_per_hour: number;
    car_park_cents_per_hour: number;
    saving_month_cents: number;
  };
  shops: LocalShop[];
  fees_total_cents: number;
  fees_next_due: string | null;
};

export const cityLifePaths = {
  prep: (lang: Lang) => `/city/prep?lang=${lang}`,
  resident: (lang: Lang) => `/city/resident?lang=${lang}`,
};

export function orderLocal(id: string) {
  return api.post<LocalShop>(`/city/resident/local/${encodeURIComponent(id)}/order`);
}
