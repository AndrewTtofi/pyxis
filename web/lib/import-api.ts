// Statement import (/import): upload a Bank of Cyprus 1bank export. Mirrors
// api/app/routers/importer.py; contract in docs/own-data.md.
import { API_URL, ApiError, api } from "@/lib/api";

export type ImportWorkspace = "business" | "personal";
export type MappingField = "date" | "description" | "amount" | "debit" | "credit" | "balance";
export type Mapping = Partial<Record<MappingField | "counterparty" | "account" | "currency", string | null>>;
export type AccountKind = "current" | "savings" | "card";

export type ImportWarning = { code: string; en: string; el: string };

export type ImportPreview = {
  workspace: ImportWorkspace;
  file_name: string;
  format: "csv" | "ofx";
  preset: string;
  looks_like_boc: boolean;
  encoding: string;
  delimiter: string;
  headers: string[];
  mapping: Mapping;
  date_format: string;
  decimal: "comma" | "point";
  account: {
    id: string;
    name: string;
    name_el: string;
    kind: AccountKind;
    currency: string;
    balance_cents: number;
    balance_from: "file" | "sum" | "user";
  };
  row_count: number;
  skipped: number;
  date_from: string;
  date_to: string;
  rows: {
    date: string;
    description: string;
    counterparty: string;
    amount_cents: number;
    balance_cents: number | null;
    category: string;
  }[];
  warnings: ImportWarning[];
};

export type ImportCommitted = {
  workspace: ImportWorkspace;
  source: "import";
  rows: number;
  accounts: string[];
  date_from: string;
  date_to: string;
};

export type WorkspaceStatus = {
  source: "demo" | "boc" | "import";
  imported_at: string | null;
  rows: number;
  accounts: { id: string; name: string; name_el: string; kind: AccountKind; balance_cents: number; date_from: string; date_to: string }[];
  date_from: string | null;
  date_to: string | null;
};

export type ImportStatus = { business: WorkspaceStatus; personal: WorkspaceStatus; mock_mode: boolean };

/** The API answers upload errors with `detail: {en, el}`; keep both for the page to pick. */
export class ImportError extends ApiError {
  constructor(
    status: number,
    public en: string,
    public el: string,
  ) {
    super(status, en);
  }
}

export type CommitOptions = {
  mapping?: Mapping;
  accountName?: string;
  accountKind?: AccountKind;
  balanceCents?: number | null;
};

async function upload<T>(path: string, file: File, workspace: ImportWorkspace, opts: CommitOptions = {}): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  form.append("workspace", workspace);
  if (opts.mapping) form.append("mapping", JSON.stringify(opts.mapping));
  if (opts.accountName) form.append("account_name", opts.accountName);
  if (opts.accountKind) form.append("account_kind", opts.accountKind);
  if (opts.balanceCents !== undefined && opts.balanceCents !== null) form.append("balance_cents", String(opts.balanceCents));
  const res = await fetch(`${API_URL}${path}`, { method: "POST", body: form, cache: "no-store" });
  if (!res.ok) {
    let en = `Upload failed (${res.status})`;
    let el = `Η αποστολή απέτυχε (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") en = el = data.detail;
      else if (data?.detail?.en) ({ en, el } = data.detail);
    } catch {
      /* non-JSON error body */
    }
    throw new ImportError(res.status, en, el);
  }
  return (await res.json()) as T;
}

export const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;
export const ACCEPT = ".csv,.ofx,.qfx,.txt,text/csv,application/x-ofx";

export const importApi = {
  status: () => api.get<ImportStatus>("/import/status"),
  preview: (file: File, workspace: ImportWorkspace, mapping?: Mapping) =>
    upload<ImportPreview>("/import/preview", file, workspace, { mapping }),
  commit: (file: File, workspace: ImportWorkspace, opts: CommitOptions) =>
    upload<ImportCommitted>("/import/commit", file, workspace, opts),
  remove: (workspace: ImportWorkspace) => api.delete<ImportStatus>(`/import?workspace=${workspace}`),
};
