// Base URL of the FastAPI backend. NEXT_PUBLIC_ vars are inlined at build time.
// Production uses "/api" (same origin, routed by Caddy).
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(detail);
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    method,
    cache: "no-store",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = `${method} ${path} failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") detail = data.detail;
      // Errors the owner reads come in both languages (e.g. the funds check): use the page's.
      if (typeof data?.detail_el === "string" && typeof document !== "undefined" && document.documentElement.lang === "el")
        detail = data.detail_el;
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  put: <T>(path: string, body: unknown) => request<T>("PUT", path, body),
  delete: <T>(path: string) => request<T>("DELETE", path),
};

// ---- Types mirrored from the API -------------------------------------------------
export type Health = { status: string; database: "up" | "down"; mock_mode: boolean };

export type Connection = {
  connected: boolean;
  status: string | null;
  subscription_id: string | null;
  account_count: number;
  mock_mode: boolean;
  /** "bank" (a consent) or "import" (an uploaded statement); null when not connected. */
  source?: "bank" | "import" | null;
  story?: "demo" | "overlay" | "sandbox";
};

export type Account = { account_id: string; iban: string | null; name: string; type: string; currency: string };
export type Balance = { account_id: string; available_cents: number; current_cents: number; currency: string };
export type AccountWithBalance = { account: Account; balance: Balance };

export type Transaction = {
  transaction_id: string;
  account_id: string;
  amount_cents: number;
  currency: string;
  description: string;
  posting_date: string;
  value_date: string | null;
  type: string | null;
};

export type AuditEntry = {
  id: number;
  created_at: string;
  actor: string;
  action: string;
  entity_type: string | null;
  entity_id: string | null;
  summary: string;
  details: Record<string, unknown>;
};

export type ForecastPoint = {
  date: string;
  balance_cents: number;
  baseline_cents: number;
  inflow_cents: number;
  outflow_cents: number;
};
export type ForecastEvent = { date: string; amount_cents: number; label: string; category: string; source: string };
export type ForecastSummary = {
  today: string;
  opening_balance_cents: number;
  lowest_balance_cents: number;
  lowest_date: string;
  first_negative_date: string | null;
  gap_cents: number;
  baseline_lowest_cents: number;
  baseline_lowest_date: string;
  baseline_gap_cents: number;
  at_risk_cents: number;
  vat: { period: string; due: string; amount_cents: number; effective_rate: number } | null;
  /** The owner's cash safety buffer (0 = none) and the first forecast day below it. */
  buffer_cents: number;
  first_below_buffer_date: string | null;
};
export type Signal = { id: string; name: string; name_el: string; start: string; end: string; footfall_index: number; uplift: number };
export type Forecast = { summary: ForecastSummary; points: ForecastPoint[]; events: ForecastEvent[]; signals: Signal[] };
export type Integrations = { mock_mode: boolean; story?: "demo" | "overlay" | "sandbox"; bank: string; jinius: "demo" | "overlay" | "live" | "missing"; smart_city_signal: boolean };

export type Proposal = {
  id: number;
  agent: "collections" | "payments" | "compliance" | "financing" | "procurement" | "funding";
  kind: string;
  status: "proposed" | "approved" | "executed" | "rejected" | "failed";
  title: string;
  title_el: string;
  rationale: string;
  rationale_el: string;
  impact_cents: number;
  payload: Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  result: Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  created_at: string;
  decided_at: string | null;
  executed_at: string | null;
};
