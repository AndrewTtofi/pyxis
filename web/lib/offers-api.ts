import { api } from "@/lib/api";
import { DATA_CHANGED_EVENT } from "@/lib/use-api";

// ---- Types mirrored from api/app/routers/offers.py (see docs/offers-api.md, section 1) ----------
export type OfferWorkspace = "business" | "personal";

export type Quality = {
  grade?: string | null;
  certs?: string[] | null;
  origin?: string | null;
  [spec: string]: string | number | string[] | null | undefined;
};

export type Offer = {
  id: string;
  supplier: string;
  supplier_city?: string | null;
  category: string;
  product: string;
  product_el?: string | null;
  unit: string;
  unit_el?: string | null;
  unit_price_cents: number;
  quality: Quality;
  delivery_days: number | null;
  min_order_units?: number | null;
  rating: number | null;
  workspace: "business" | "personal" | "both";
  source: "demo" | "jinius" | string;
  /** Business offers listed on the Jinius marketplace. */
  marketplace?: "jinius" | string | null;
};

/** What POST /offers/savings/{id}/switch returns (a quote request through Jinius Tenders). */
export type SwitchResult = { status?: string; message?: string; message_el?: string };

export type SearchResult = Offer & { total_cents?: number; same_quality?: boolean | null; best?: boolean };

export type SearchResponse = {
  query: string;
  category: string | null;
  results: SearchResult[];
  source_note: string;
  source_note_el?: string;
};

export type SavingStatus = "open" | "switched" | "dismissed";

export type SavingItem = {
  id: string;
  category: string;
  current: Offer;
  candidate: Offer;
  same_quality: boolean;
  reasons: string[];
  reasons_el?: string[];
  units_per_year: number;
  saving_year_cents: number;
  saving_pct: number;
  status: SavingStatus;
  title: string;
  title_el?: string;
  /** Where the yearly volume comes from, e.g. "80 sacks every two weeks (bill €1,920)". */
  basis?: string;
  basis_el?: string;
};

export type SavingsResponse = {
  total_year_cents: number;
  items: SavingItem[];
  source_note?: string;
  source_note_el?: string;
};

export const offersApi = {
  savingsPath: (ws: OfferWorkspace) => `/offers/savings?workspace=${ws}`,
  search: (q: string, ws: OfferWorkspace, lang: "en" | "el") =>
    api.get<SearchResponse>(`/offers/search?q=${encodeURIComponent(q)}&workspace=${ws}&lang=${lang}`),
  /** Ask the cheaper supplier for a quote. Not a payment; the forecast does not change. */
  async decide(id: string, decision: "switch" | "dismiss") {
    const res = await api.post<SwitchResult>(`/offers/savings/${encodeURIComponent(id)}/${decision}`);
    window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
    return res;
  },
};

/** The Greek twin of a field when the language is Greek and it exists. */
export function tr(en: string, el: string | null | undefined, lang: "en" | "el"): string {
  return lang === "el" && el ? el : en;
}
