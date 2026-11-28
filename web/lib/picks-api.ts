import { api } from "@/lib/api";
import type { Listing } from "@/lib/opportunities-api";
import { DATA_CHANGED_EVENT } from "@/lib/use-api";

// ---- Types mirrored from api/app/personal/interests.py and tips.py (docs/personal-api.md) --------
export type Interest = {
  key: string;
  label: string;
  label_el: string;
  source: "subscription" | "payments";
  merchant: string;
  monthly_cents: number;
  times: number | null;
  why: string;
  why_el: string;
  note: string | null;
  note_el: string | null;
  listing_ids: string[];
};

export type PickItem = Listing & {
  interest: string;
  interest_label: string;
  interest_label_el: string;
  why: string;
  why_el: string;
  reason: string;
  reason_el: string;
};

export type Picks = {
  interests: Interest[];
  items: PickItem[];
  balance_cents: number | null;
  source_note: string;
  source_note_el: string;
};

export type TipAction =
  | { type: "link"; href: string; label: string; label_el: string }
  | { type: "do"; label: string; label_el: string; confirm: string; confirm_el: string };

export type Tip = {
  id: string;
  category: string;
  partner: "jinius" | "boc" | "pyxis";
  title: string;
  title_el: string;
  why: string;
  why_el: string;
  figure_cents: number;
  figure: "year" | "now" | "price";
  hint: string;
  hint_el: string;
  action: TipAction;
  status: "proposed" | "approved" | "dismissed";
  done?: string;
  done_el?: string;
};

export const picksPaths = {
  picks: (limit = 24) => `/personal/picks?limit=${limit}`,
  tips: "/personal/tips",
};

export const tipsApi = {
  decide: async (id: string, decision: "approve" | "dismiss") => {
    const out = await api.post<Tip>(`/personal/tips/${encodeURIComponent(id)}/${decision}`);
    window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
    return out;
  },
};
