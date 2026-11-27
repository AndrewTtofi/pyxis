// Types and calls for the "Can I afford it?" page (mirrors api/app/routers/afford.py),
// plus a small deterministic parser for questions like "€6,500 oven in January".
import { api } from "@/lib/api";
import type { PlanRow } from "@/lib/cashflow-api";

export type Verdict = "yes" | "tight" | "no";

export type AffordQuery = {
  label: string;
  amount_cents: number;
  start_date: string;
  instalments: number;
};

export type AffordPayment = { date: string; amount_cents: number; in_horizon: boolean };
export type Low = { cents: number; date: string };
export type AffordPoint = { date: string; current_cents: number; with_cents: number };

export type Alternative = {
  kind: "later" | "split" | "smaller" | "financing";
  verdict: Verdict;
  start_date: string;
  instalments: number;
  amount_cents: number;
  instalment_cents: number;
  worst_cents: number;
};

export type AffordResult = {
  today: string;
  horizon_end: string;
  label: string;
  amount_cents: number;
  instalments: number;
  payments: AffordPayment[];
  payments_beyond_horizon: number;
  verdict: Verdict;
  buffer_cents: number;
  floor_cents: number;
  current_lowest: Low;
  with_lowest: Low;
  worst: Low;
  current_worst: Low;
  already_short: boolean;
  short_cents: number;
  max_comfortable_cents: number;
  earliest_comfortable_date: string | null;
  earliest_possible_date: string | null;
  headline_en: string;
  headline_el: string;
  detail_en: string;
  detail_el: string;
  reasons_en: string[];
  reasons_el: string[];
  points: AffordPoint[];
  alternatives: Alternative[];
};

export const affordApi = {
  check: (q: AffordQuery) => api.post<AffordResult>("/afford/check", q),
  /** Saves the purchase as owner what-ifs: one per payment inside the forecast window. */
  addToCashflow: async (r: AffordResult) => {
    const inside = r.payments.filter((p) => p.in_horizon);
    const rows: PlanRow[] = [];
    for (const [i, p] of inside.entries()) {
      rows.push(
        await api.post<PlanRow>("/cashflow/what-ifs", {
          kind: "one_off",
          on_date: p.date,
          amount_cents: -p.amount_cents,
          label: (r.instalments > 1 ? `${r.label} (${i + 1}/${r.instalments})` : r.label).slice(0, 120),
          note: "Can I afford it?",
        }),
      );
    }
    return rows;
  },
};

// ---- Dates ----------------------------------------------------------------------------
export function isoDate(d: Date): string {
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

export function fromIso(iso: string): Date {
  return new Date(`${iso.slice(0, 10)}T12:00:00`);
}

export function addDays(iso: string, days: number): string {
  const d = fromIso(iso);
  d.setDate(d.getDate() + days);
  return isoDate(d);
}

/** The given day of the month `months` after today's month (clamped to the month's length). */
export function dayOfMonthAhead(todayIso: string, months: number, day: number): string {
  const t = fromIso(todayIso);
  const d = new Date(t.getFullYear(), t.getMonth() + months, 1, 12);
  const last = new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate();
  d.setDate(Math.min(day, last));
  return isoDate(d);
}

// ---- Free-text parsing ------------------------------------------------------------------
// JavaScript's \b only knows ASCII letters, so Greek words need explicit letter boundaries.
function words(src: string, flags = "iu"): RegExp {
  return new RegExp(`(?<![\\p{L}\\p{N}])(?:${src})(?![\\p{L}\\p{N}])`, flags);
}

// Month stems in English and Greek (nominative, genitive, accusative and spoken forms).
const MONTHS: [RegExp, number][] = [
  [words("jan(?:uary)?|ιαν(?:ου[αά]ρ\\p{L}*)?|γεν[αά]ρη\\p{L}*"), 0],
  [words("feb(?:ruary)?|φεβ(?:ρου[αά]ρ\\p{L}*)?|φλεβ[αά]ρη\\p{L}*"), 1],
  [words("mar(?:ch)?|μ[αά]ρτ\\p{L}*"), 2],
  [words("apr(?:il)?|απρ(?:[ιί]λ\\p{L}*)?"), 3],
  [words("may|μ[αά][ιΐϊί]\\p{L}*"), 4],
  [words("june?|ιο[υύ]ν\\p{L}*"), 5],
  [words("july?|ιο[υύ]λ\\p{L}*"), 6],
  [words("aug(?:ust)?|α[υύ]γο[υύ]στ\\p{L}*"), 7],
  [words("sep(?:t(?:ember)?)?|σεπτ\\p{L}*"), 8],
  [words("oct(?:ober)?|οκτ[ωώ]β\\p{L}*"), 9],
  [words("nov(?:ember)?|νο[εέ]μ\\p{L}*"), 10],
  [words("dec(?:ember)?|δεκ[εέ]μ\\p{L}*"), 11],
];

const FILLER = words(
  "can i afford|could i afford|should i|i want to|i'd like to|buy(?:ing)?|get(?:ting)?|spend(?:ing)?|" +
    "pay(?:ing)? for|on|in|for|from|at|by|starting|of|with|" +
    "μπορώ να|να|αγορ[αά]\\p{L}*|πάρω|ένα|μια|μία|ένας|το|τον|την|τη|τα|σε|στις|στο|στον|στην|από|για|με|ξεκιν\\p{L}*",
  "giu",
);

export type ParseResult = { query: Partial<AffordQuery>; found: ("amount" | "date" | "instalments" | "label")[] };

/** Parses "4500", "4,500.50", "4.500", "4.500,50" or "6.5k" into cents; NaN if not an amount. */
export function parseEuros(text: string): number {
  let s = text.replace(/[\s€]|eur(o|os)?|ευρώ/giu, "");
  let mult = 1;
  if (/k$/i.test(s)) {
    mult = 1000;
    s = s.slice(0, -1);
  }
  const commas = (s.match(/,/g) ?? []).length;
  const dots = (s.match(/\./g) ?? []).length;
  if (commas && dots) {
    const dec = s.lastIndexOf(",") > s.lastIndexOf(".") ? "," : ".";
    s = s.split(dec === "," ? "." : ",").join("").replace(",", ".");
  } else if (commas || dots) {
    const sep = commas ? "," : ".";
    const thousands = (commas || dots) > 1 || new RegExp(`\\${sep}\\d{3}$`).test(s);
    s = thousands ? s.split(sep).join("") : s.replace(sep, ".");
  }
  if (!/^\d+(\.\d{1,2})?$/.test(s) && !(mult > 1 && /^\d+(\.\d+)?$/.test(s))) return Number.NaN;
  return Math.round(parseFloat(s) * mult * 100);
}

/**
 * Deterministic parsing of a short question, in English or Greek. Examples:
 * "€6,500 oven in January", "seasonal assistant €1,200 a month for 3 months",
 * "φούρνος 6.500€ σε 3 δόσεις από 15 Ιανουαρίου".
 */
export function parseQuestion(text: string, todayIso: string): ParseResult {
  let rest = ` ${text} `;
  const query: Partial<AffordQuery> = {};
  const found: ParseResult["found"] = [];
  const today = fromIso(todayIso);

  // Recurring: "€1,200 a month for 3 months" / "1.200€ το μήνα για 3 μήνες"
  const monthly = rest.match(
    /(?:a|per|each|every|\/|το|τον|ανά|κάθε)\s*(?:month|mo|μήνα)\s*(?:for|x|για)?\s*(\d{1,2})\s*(?:months|μήνες)/iu,
  );
  // Instalments: "in 3 instalments", "3 monthly payments", "σε 3 δόσεις"
  const split = rest.match(/(\d{1,2})\s*(?:monthly\s*)?(?:instal?lments?|payments|μηνιαίες\s*δόσεις|δόσεις)/iu);
  let perMonth = false;
  if (monthly) {
    query.instalments = Number(monthly[1]);
    perMonth = true;
    rest = rest.replace(monthly[0], " ");
  } else if (split) {
    query.instalments = Number(split[1]);
    rest = rest.replace(split[0], " ");
  }
  if (query.instalments !== undefined) {
    query.instalments = Math.min(12, Math.max(1, query.instalments));
    found.push("instalments");
  }

  // Amount: the first money-looking number (with €, k, or 3+ digits).
  const money = rest.match(/(€\s?\d[\d.,]*k?|\d[\d.,]*\s?k\b|\d[\d.,]*\s?(?:€|eur(?:os?)?\b|ευρώ)|\b\d{3,}(?:[.,]\d+)*)/iu);
  if (money) {
    const cents = parseEuros(money[0]);
    if (Number.isFinite(cents) && cents > 0) {
      query.amount_cents = perMonth && query.instalments ? cents * query.instalments : cents;
      found.push("amount");
      rest = rest.replace(money[0], " ");
    }
  }

  // Date: "today", "tomorrow", "next week", "next month", "in 3 weeks", "15 January", "15/1", "January"
  let date: Date | undefined;
  const rel: [RegExp, () => Date][] = [
    [words("today|now|σήμερα|τώρα"), () => new Date(today)],
    [words("tomorrow|αύριο"), () => new Date(today.getFullYear(), today.getMonth(), today.getDate() + 1, 12)],
    [words("next week|την άλλη εβδομάδα|την επόμενη εβδομάδα"), () => new Date(today.getFullYear(), today.getMonth(), today.getDate() + 7, 12)],
    [words("next month|τον άλλο μήνα|τον επόμενο μήνα"), () => new Date(today.getFullYear(), today.getMonth() + 1, 1, 12)],
  ];
  for (const [re, make] of rel) {
    const m = rest.match(re);
    if (m) {
      date = make();
      rest = rest.replace(m[0], " ");
      break;
    }
  }
  if (!date) {
    const weeks = rest.match(/\bin\s*(\d{1,2})\s*weeks?\b|σε\s*(\d{1,2})\s*εβδομάδες/iu);
    if (weeks) {
      const n = Number(weeks[1] ?? weeks[2]);
      date = new Date(today.getFullYear(), today.getMonth(), today.getDate() + 7 * n, 12);
      rest = rest.replace(weeks[0], " ");
    }
  }
  if (!date) {
    const numeric = rest.match(/\b(\d{1,2})\/(\d{1,2})(?:\/(\d{2,4}))?\b/);
    if (numeric) {
      date = nextOccurrence(today, Number(numeric[2]) - 1, Number(numeric[1]));
      rest = rest.replace(numeric[0], " ");
    }
  }
  if (!date) {
    for (const [re, month] of MONTHS) {
      const m = rest.match(re);
      if (!m) continue;
      // A day number right before or after the month name: "15 January", "January 15th".
      const around = new RegExp(`(\\d{1,2})(?:st|nd|rd|th|η)?\\s*(?:of\\s*)?${escape(m[0])}|${escape(m[0])}\\s*(\\d{1,2})(?:st|nd|rd|th)?\\b`, "iu");
      const dm = rest.match(around);
      const dayNum = dm ? Number(dm[1] ?? dm[2]) : undefined;
      date = nextOccurrence(today, month, dayNum);
      rest = rest.replace(dm ? dm[0] : m[0], " ");
      break;
    }
  }
  if (date) {
    query.start_date = isoDate(date);
    found.push("date");
  }

  const label = rest
    .replace(/[€?!.,;:]/g, " ")
    .replace(FILLER, " ")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/^(?:a|an|the)\s+/i, "");
  if (label && /\p{L}/u.test(label)) {
    query.label = (label.charAt(0).toLocaleUpperCase() + label.slice(1)).slice(0, 120);
    found.push("label");
  }
  return { query, found };
}

function escape(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** The next date with this month (and day, or the 1st) that isn't in the past. */
function nextOccurrence(today: Date, month: number, day?: number): Date {
  const y = today.getFullYear();
  const make = (year: number) => {
    const last = new Date(year, month + 1, 0).getDate();
    return new Date(year, month, Math.min(Math.max(day ?? 1, 1), last), 12);
  };
  let d = make(y);
  if (isoDate(d) < isoDate(today)) {
    // This month without a day means "this month": today. Otherwise next year.
    d = day === undefined && month === today.getMonth() ? new Date(today) : make(y + 1);
  }
  return d;
}
