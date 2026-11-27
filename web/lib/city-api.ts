// Types for the Smart Nicosia page (mirrors api/app/routers/city.py, contract in docs/smart-nicosia.md).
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

export const cityPaths = {
  overview: (lang: Lang) => `/city/overview?lang=${lang}`,
  municipality: (lang: Lang) => `/city/municipality?lang=${lang}`,
};
