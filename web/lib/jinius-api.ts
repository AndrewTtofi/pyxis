import { api } from "@/lib/api";
import { DATA_CHANGED_EVENT } from "@/lib/use-api";

// ---- Types mirrored from api/app/routers/jinius.py (Jinius is a mock until its API is shared) ----
export type SupplierStatus = "on_jinius" | "proposed" | "invited" | "dismissed";

export type JiniusSupplier = {
  supplier_id: string;
  name: string;
  email: string;
  status: SupplierStatus;
  bills: number;
  open_cents: number;
  invited_at: string | null;
  title?: string;
  title_el?: string;
  rationale?: string;
  rationale_el?: string;
  subject?: string;
  subject_el?: string;
  message?: string;
  message_el?: string;
  result?: string;
  result_el?: string;
};

export type SuppliersResponse = {
  items: JiniusSupplier[];
  to_invite: number;
  invited: number;
  on_jinius: number;
  source_note: string;
  source_note_el: string;
};

export type TenderReply = {
  reply_id: string;
  supplier: string;
  unit_price_cents: number;
  delivery_days: number;
  rating: number;
  same_quality: boolean;
  reasons: string[];
  reasons_el: string[];
  saving_year_cents: number;
};

export type TenderStep = { key: "sent" | "replies" | "compared" | "awarded"; done: boolean; at: string | null; label: string; label_el: string };

export type JiniusTender = {
  tender_id: string;
  saving_id: string;
  label: string;
  label_el: string;
  unit: string;
  unit_el: string;
  status: "open" | "replies_in" | "awarded";
  seconds_to_replies: number;
  invitees: string[];
  awarded_reply_id: string | null;
  comparison: {
    current_supplier?: string;
    current_unit_price_cents?: number;
    replies: TenderReply[];
    winner_reply_id: string | null;
    cheapest_reply_id?: string | null;
    saving_year_cents: number;
    recommendation?: string | null;
    recommendation_el?: string | null;
  };
  timeline: TenderStep[];
  message?: string;
  message_el?: string;
};

export type TendersResponse = {
  items: JiniusTender[];
  open: number;
  replies_in: number;
  awarded: number;
  awarded_year_cents: number;
};

export type ShopProduct = { product_id: string; name: string; name_el: string; unit: string; unit_el: string; price_cents: number };
export type ShopDraft = { name: string; name_el: string; city: string; products: ShopProduct[] };
export type Shop = ShopDraft & { shop_id: string; status: "draft" | "in_review" | "live"; created_at: string; preview_path: string; public_url: string | null };
export type ShopResponse = { shop: Shop | null; draft: ShopDraft; message?: string; message_el?: string };

export type PublicInvoice = {
  invoice_id: string;
  number: string;
  customer_name: string;
  amount_cents: number;
  issue_date: string;
  due_date: string;
  promise_date: string;
  status: "open" | "overdue" | "paid" | "cancelled";
  paid_date: string | null;
  days_to_pay: number | null;
  within_promise: boolean | null;
};

export type JiniusActivity = {
  as_of: string;
  network_available: boolean;
  invoices: { sent: number; sent_cents: number; paid: number; paid_cents: number; open: number; open_cents: number; overdue: number; overdue_cents: number };
  public_sector: {
    pay_days: number;
    invoices: PublicInvoice[];
    count: number;
    unpaid_cents: number;
    nudges: { id: number; status: string; title: string; title_el: string; impact_cents: number }[];
  };
  tenders: { requested: number; waiting: number; replies_in: number; awarded: number; awarded_year_cents: number };
  suppliers: { on_jinius: number; invited: number; to_invite: number };
  marketplace: { orders: number; orders_cents: number; days: number; shop_status: string | null; shop_products: number };
};

export const JINIUS = {
  suppliers: "/jinius/suppliers",
  tenders: "/jinius/tenders",
  shop: "/jinius/shop",
  activity: "/jinius/activity",
};

async function changed<T>(p: Promise<T>): Promise<T> {
  const res = await p;
  window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
  return res;
}

export const jiniusApi = {
  invite: (id: string) => changed(api.post<JiniusSupplier>(`/jinius/suppliers/${encodeURIComponent(id)}/invite`)),
  dismiss: (id: string) => changed(api.post<JiniusSupplier>(`/jinius/suppliers/${encodeURIComponent(id)}/dismiss`)),
  simulate: (id: string) => changed(api.post<JiniusTender>(`/jinius/tenders/${encodeURIComponent(id)}/simulate-replies`)),
  award: (id: string, replyId?: string) =>
    changed(api.post<JiniusTender>(`/jinius/tenders/${encodeURIComponent(id)}/award`, replyId ? { reply_id: replyId } : {})),
  createShop: () => changed(api.post<ShopResponse>("/jinius/shop")),
};
