// "Money Pyxis found you": GET /value (api/app/value.py, docs/value-api.md). Read only.
export type ValueWorkspace = "business" | "personal";

export type ValueItem = {
  source: "offers" | "plan" | "growth" | "suggestion" | "tip";
  ref: string;
  label: string;
  label_el: string;
  /** Euros a year, in cents (one-off overdraft costs count once). */
  yearly_cents: number;
  kind: "saved" | "avoided" | "earned";
  /** exact: a price that changed; estimate: Pyxis worked it out; expected: someone still has to confirm. */
  basis: "exact" | "estimate" | "expected";
  at: string | null;
  href: string;
};

export type Value = {
  found_year_cents: number;
  items: ValueItem[];
  waiting_cents: number;
  waiting_count: number;
  waiting: ValueItem[];
  next: { label: string; label_el: string; href: string } | null;
  /** Money reminders brought in sooner: the owner's own money, shown but never counted. */
  sooner_cents: number;
  explain: string;
  explain_el: string;
};

export const valuePath = (workspace: ValueWorkspace) => `/value?workspace=${workspace}`;
