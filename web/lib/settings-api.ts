import { API_URL, ApiError } from "@/lib/api";

// ---- Types mirrored from api/app/routers/profile.py --------------------------------
export type ProfileInput = {
  name: string;
  owner_name: string;
  sector: string;
  city: string;
  vat_number: string;
  email: string;
  language: "en" | "el";
  cash_buffer_cents: number;
  brief_enabled: boolean;
  brief_weekday: number;
  alert_shortfall: boolean;
  alert_overdue: boolean;
  /** "business" | "personal" | "both" (docs/offers-api.md, section 2). Optional until every API has it. */
  account_type?: "business" | "personal" | "both";
};

export type Profile = ProfileInput & { name_el: string; saved: boolean; updated_at: string | null };

export type ConsentDetails = {
  connected: boolean;
  provider: string | null;
  status: string | null;
  subscription_id_masked: string | null;
  account_ids: string[];
  granted_at: string | null;
  expires_at: string | null;
  days_left: number | null;
  valid_days: number;
  max_payments: number;
  max_amount_cents: number;
  mock_mode: boolean;
};

/** A 422 from FastAPI, reduced to "field -> message". */
export class ValidationFailed extends ApiError {
  constructor(public fields: Partial<Record<keyof ProfileInput, string>>) {
    super(422, "Validation failed");
  }
}

async function putProfile(body: ProfileInput): Promise<Profile> {
  const res = await fetch(`${API_URL}/profile`, {
    method: "PUT",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (res.ok) return (await res.json()) as Profile;
  let data: { detail?: unknown } | undefined;
  try {
    data = await res.json();
  } catch {
    /* non-JSON error body */
  }
  if (res.status === 422 && Array.isArray(data?.detail)) {
    const fields: Partial<Record<keyof ProfileInput, string>> = {};
    for (const err of data.detail as { loc?: unknown[]; msg?: string }[]) {
      const field = err.loc?.[err.loc.length - 1];
      if (typeof field === "string") fields[field as keyof ProfileInput] = err.msg ?? "Invalid";
    }
    throw new ValidationFailed(fields);
  }
  throw new ApiError(res.status, typeof data?.detail === "string" ? data.detail : `Save failed (${res.status})`);
}

export async function saveProfile(body: ProfileInput): Promise<Profile> {
  const saved = await putProfile(body);
  window.dispatchEvent(new Event("pyxis:alerts-refresh"));
  return saved;
}

/** Fetch the export and hand it to the browser as a file download. */
export async function downloadMyData(): Promise<void> {
  const res = await fetch(`${API_URL}/profile/export`, { method: "POST", cache: "no-store" });
  if (!res.ok) throw new ApiError(res.status, `Export failed (${res.status})`);
  const name = /filename="([^"]+)"/.exec(res.headers.get("content-disposition") ?? "")?.[1] ?? "pyxis-data.json";
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
