import { api } from "@/lib/api";
import type { Profile, ProfileInput } from "@/lib/settings-api";
import { DATA_CHANGED_EVENT } from "@/lib/use-api";

/** What the user manages in Pyxis (docs/offers-api.md, section 2). The demo default is "both". */
export type AccountType = "business" | "personal" | "both";
export type Side = "business" | "personal";

export const ACCOUNT_TYPES: AccountType[] = ["business", "personal", "both"];

export function isAccountType(v: unknown): v is AccountType {
  return v === "business" || v === "personal" || v === "both";
}

export function allows(type: AccountType, side: Side): boolean {
  return type === "both" || type === side;
}

/** The profile fields PUT /profile expects, taken from what GET /profile returned. */
export function profileInput(p: Profile): ProfileInput {
  return {
    name: p.name,
    owner_name: p.owner_name,
    sector: p.sector,
    city: p.city,
    vat_number: p.vat_number,
    email: p.email,
    language: p.language,
    cash_buffer_cents: p.cash_buffer_cents,
    brief_enabled: p.brief_enabled,
    brief_weekday: p.brief_weekday,
    alert_shortfall: p.alert_shortfall,
    alert_overdue: p.alert_overdue,
    account_type: isAccountType(p.account_type) ? p.account_type : "both",
  };
}

/** Change only the account type: PUT /profile replaces the whole profile, so send the rest unchanged. */
export async function saveAccountType(type: AccountType): Promise<Profile> {
  const current = await api.get<Profile>("/profile");
  const saved = await api.put<Profile>("/profile", { ...profileInput(current), account_type: type });
  window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
  return saved;
}
