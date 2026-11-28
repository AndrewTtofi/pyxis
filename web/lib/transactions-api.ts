import { api } from "@/lib/api";

/** GET /transactions (docs/transactions-api.md). Money is integer cents; dates are ISO yyyy-mm-dd. */
export type TxWorkspace = "business" | "personal";
export type TxSort = "date" | "amount" | "category" | "counterparty";
export type TxOrder = "asc" | "desc";
export type TxChanged = "transaction" | "counterparty" | null;

export type TxItem = {
  id: string;
  date: string;
  description: string;
  counterparty: string;
  amount_cents: number;
  currency: string;
  account_id: string | null;
  account_name: string | null;
  auto_category: string;
  category: string;
  category_label: string;
  category_label_el: string;
  type: string;
  changed: TxChanged;
};

export type TxKind = { key: string; label: string; label_el: string };
export type TxCategory = TxKind & { type: string };
export type TxTotal = TxKind & { count: number; total_cents: number };

export type TxSummary = {
  count: number;
  in_cents: number;
  out_cents: number;
  net_cents: number;
  expenses_cents: number;
  changed_count: number;
  by_type: TxTotal[];
  by_category: (TxTotal & { type: string })[];
};

export type TxPage = {
  items: TxItem[];
  page: number;
  page_size: number;
  total: number;
  page_count: number;
  summary: TxSummary;
  types: TxKind[];
  categories: TxCategory[];
  accounts: { id: string; name: string }[];
  date_from: string;
  date_to: string;
};

export type TxChange = { item: TxItem; previous: { category: string; changed: TxChanged } };

export type TxFilters = {
  type?: string;
  category?: string;
  account?: string;
  from?: string;
  to?: string;
  q?: string;
  direction?: "in" | "out";
  changed?: boolean;
  sort: TxSort;
  order: TxOrder;
};

export function txQuery(workspace: TxWorkspace, f: TxFilters, extra: Record<string, string | number> = {}) {
  const p = new URLSearchParams({ workspace });
  for (const [k, v] of Object.entries({ ...f, ...extra })) {
    if (v === undefined || v === "" || v === false) continue;
    p.set(k, String(v));
  }
  return p.toString();
}

export const txApi = {
  list: (workspace: TxWorkspace, f: TxFilters, page: number, pageSize: number) =>
    `/transactions?${txQuery(workspace, f, { page, page_size: pageSize })}`,
  csv: (workspace: TxWorkspace, f: TxFilters) => `/transactions/export.csv?${txQuery(workspace, f)}`,
  change: (workspace: TxWorkspace, id: string, category: string, always: boolean) =>
    api.put<TxChange>(`/transactions/${encodeURIComponent(id)}/category`, { workspace, category, always }),
  reset: (workspace: TxWorkspace, id: string, rule = true) =>
    api.delete<TxChange>(`/transactions/${encodeURIComponent(id)}/category?workspace=${workspace}&rule=${rule}`),
};
