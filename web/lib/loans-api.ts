// Smart loans (customer side, api/app/routers/loans.py) and the Bank of Cyprus partner API
// (api/app/routers/partner_boc.py). Money is integer cents.
import { API_URL, ApiError, api } from "@/lib/api";

export type Workspace = "business" | "personal";
export type Grade = "A" | "B" | "C" | "D" | "E";
export type FactorStatus = "good" | "ok" | "weak" | "bad";

export type Factor = {
  key: string;
  status: FactorStatus;
  label_en: string;
  label_el: string;
  value_en: string;
  value_el: string;
  reason_en: string;
  reason_el: string;
};

export type Risk = {
  grade: Grade;
  score: number;
  submittable: boolean;
  headline_en: string;
  headline_el: string;
  factors: Factor[];
  improve_en: string[];
  improve_el: string[];
};

export type LoanOption = {
  id: string;
  kind: "equipment" | "working_capital" | "consumer" | "instalments" | "mortgage" | "car";
  product_en: string;
  product_el: string;
  amount_cents: number;
  term_months: number;
  apr: number;
  monthly_cents: number;
  total_interest_cents: number;
  total_repayable_cents: number;
  first_payment: string;
  lowest_cents: number | null;
  lowest_date: string | null;
  free_monthly_after_cents: number | null;
  risk: Risk;
  summary_en: string;
  summary_el: string;
};

export type FreeFix = { title_en: string; title_el: string; cents: number; href: string };

export type Quote = {
  id: number;
  workspace: Workspace;
  purpose: string;
  amount_cents: number;
  merchant: string | null;
  offer_id: string | null;
  today: string;
  affordability: {
    cash_verdict: "yes" | "tight" | "no";
    recommend: "cash" | "fix_first" | "loan";
    headline_en: string;
    headline_el: string;
    detail_en: string;
    detail_el: string;
    cash_lowest_cents: number;
    cash_lowest_date: string | null;
    floor_cents: number;
    free_fixes: FreeFix[];
  };
  options: LoanOption[];
  recommended_option_id: string;
  risk: Risk;
  shared: { en: string[]; el: string[]; not_shared_en: string; not_shared_el: string };
};

export type Decision = {
  decision: "preapproved" | "conditional" | "declined";
  amount_cents: number;
  term_months: number;
  apr: number;
  monthly_cents: number;
  conditions: string[];
  conditions_el: string[];
  expires_at: string;
  reason: string;
  reason_el: string;
  auto: boolean;
  by?: string;
  decided_at?: string;
  accepted_at?: string;
};

export type AppStatus = "submitted" | "in_review" | "decided" | "accepted";

export type Application = {
  id: number;
  ref: string;
  workspace: Workspace;
  status: AppStatus;
  status_en: string;
  status_el: string;
  purpose: string;
  amount_cents: number;
  merchant: string | null;
  option: Omit<LoanOption, "risk">;
  risk_grade: Grade;
  submitted_at: string;
  updated_at: string;
  decision: Decision | null;
  can_accept: boolean;
  shared_en: string[];
  shared_el: string[];
  pack_url: string;
  risk: Risk;
};

export type PartnerApplication = Application & {
  customer: Record<string, string | number>;
  consent: { given: boolean; at: string; lang: string; shared: string[]; shared_el: string[] };
  affordability: Quote["affordability"];
  projection: {
    months: { month: string; free_cents: number; repayment_cents: number; net_cents: number; cumulative_cents: number }[];
    daily?: { date: string; without_cents: number; with_cents: number }[];
    monthly_left_cents?: number;
    income_monthly_cents?: number;
  };
  lang: "en" | "el";
};

/** Personal only: Jinius checkout instalments, or a mortgage / car loan for a big goal. */
export type LoanKind = "general" | "checkout" | "mortgage" | "car";

export const loansApi = {
  quote: (body: { workspace: Workspace; purpose: string; amount_cents: number; merchant?: string | null; offer_id?: string | null; kind?: LoanKind; goal_id?: number }) =>
    api.post<Quote>("/loans/quote", body),
  apply: (body: { workspace: Workspace; quote_id: number; option_id: string; consent: boolean; lang: "en" | "el" }) =>
    api.post<Application>("/loans/applications", body),
  list: (workspace: Workspace) => api.get<{ applications: Application[] }>(`/loans/applications?workspace=${workspace}`),
  get: (id: number) => api.get<Application>(`/loans/applications/${id}`),
  accept: (id: number) => api.post<Application>(`/loans/applications/${id}/accept`),
};

export const packUrl = (a: Pick<Application, "pack_url">, lang: "en" | "el") => `${API_URL}${a.pack_url}?lang=${lang}`;

/** The customer's loans page for one side, optionally starting a quote. */
export function loansHref(workspace: Workspace, q?: { purpose: string; amount_cents: number; merchant?: string; offer_id?: string }) {
  const base = workspace === "personal" ? "/personal/loans" : "/loans";
  if (!q) return base;
  const p = new URLSearchParams({ purpose: q.purpose, amount: String(q.amount_cents) });
  if (q.merchant) p.set("merchant", q.merchant);
  if (q.offer_id) p.set("offer", q.offer_id);
  return `${base}?${p.toString()}`;
}

// ---- Partner API (the portal) ---------------------------------------------------------------
export const PARTNER_KEY_STORAGE = "pyxis.partner.boc.key";

async function partner<T>(key: string, method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${API_URL}/partner/v1/boc${path}`, {
    method,
    cache: "no-store",
    headers: { "X-Partner-Key": key, ...(body === undefined ? {} : { "Content-Type": "application/json" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = `${res.status}`;
    try {
      const d = await res.json();
      if (typeof d?.detail === "string") detail = d.detail;
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

export type DecisionIn = {
  decision: Decision["decision"];
  amount_cents: number;
  term_months: number;
  apr: number;
  conditions: string[];
  expires_at: string;
  reason: string;
};

export const partnerApi = {
  list: (key: string, status?: string) =>
    partner<{ applications: Application[] }>(key, "GET", `/applications${status ? `?status=${encodeURIComponent(status)}` : ""}`),
  get: (key: string, id: number) => partner<PartnerApplication>(key, "GET", `/applications/${id}`),
  decide: (key: string, id: number, body: DecisionIn) => partner<PartnerApplication>(key, "POST", `/applications/${id}/decision`, body),
  /** The pack needs the key header, so it is fetched and handed to the browser as a file. */
  pack: async (key: string, a: Pick<Application, "id" | "ref">) => {
    const res = await fetch(`${API_URL}/partner/v1/boc/applications/${a.id}/pack.pdf`, { headers: { "X-Partner-Key": key } });
    if (!res.ok) throw new ApiError(res.status, `${res.status}`);
    const url = URL.createObjectURL(await res.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = `${a.ref.toLowerCase()}.pdf`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
};
