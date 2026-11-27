// Types and calls for the weekly brief (GET /brief, GET /brief/email.txt).
import { API_URL, ApiError } from "@/lib/api";
import type { Lang } from "@/lib/i18n";

export type BriefTone = "in" | "out" | "neutral" | "deadline" | "positive" | "shortfall";

export type BriefItem = {
  text: string;
  when: string | null;
  date: string | null;
  amount_cents: number | null;
  amount: string | null;
  detail: string | null;
  tone: BriefTone;
};

export type BriefSection = {
  id: "decisions" | "week" | "late" | "coming" | "good" | string;
  title: string;
  items: BriefItem[];
  note: string | null;
  link: { href: string; label: string } | null;
};

export type BriefWeek = {
  offset: number;
  start: string;
  end: string;
  send_date: string;
  label: string;
  range: string;
  sent: boolean;
};

export type BriefDelivery = {
  enabled: boolean;
  weekday: number;
  weekday_label: string;
  time: string;
  channel: "email";
  email: string | null;
  summary: string;
};

export type Brief = {
  lang: Lang;
  today: string;
  business_name: string;
  owner_name: string;
  week: BriefWeek;
  weeks: BriefWeek[];
  subject: string;
  preheader: string;
  greeting: string;
  intro: string[];
  sections: BriefSection[];
  signoff: string[];
  footer: string;
  delivery: BriefDelivery;
  headline: {
    status: "short" | "covered";
    balance_cents: number;
    week_end_balance_cents: number;
    gap_cents: number;
    first_negative_date: string | null;
    lowest_cents: number;
    lowest_date: string;
    baseline_gap_cents: number;
    pending_count: number;
  };
};

export function briefPath(lang: Lang, week: number | null): string {
  const params = new URLSearchParams({ lang });
  if (week !== null) params.set("week", String(week));
  return `/brief?${params.toString()}`;
}

/** The same brief as plain text, ready to paste into an email. */
export async function fetchBriefText(lang: Lang, week: number | null): Promise<string> {
  const path = briefPath(lang, week).replace("/brief?", "/brief/email.txt?");
  const res = await fetch(`${API_URL}${path}`, { cache: "no-store" });
  if (!res.ok) throw new ApiError(res.status, `GET ${path} failed (${res.status})`);
  return res.text();
}
