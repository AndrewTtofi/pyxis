// Types and calls for JCC card payments (api/app/routers/jcc.py). Money is integer cents EUR.
import { api } from "@/lib/api";

export type PayStatus = "registered" | "paid" | "declined" | "refunded" | "reversed";
export type PayMethod = "card" | "apple_pay" | "google_pay";

export type PayPage = {
  order_id: string;
  kind: "invoice" | "counter";
  merchant: string;
  invoice_number: string | null;
  customer: string | null;
  description: string;
  /** null = the payer types the amount (the counter QR) */
  amount_cents: number | null;
  max_amount_cents: number | null;
  currency: string;
  status: PayStatus;
  method: PayMethod | null;
  paid_on: string | null;
  language: string;
  gateway: "mock" | "test";
  /** Test gateway: JCC's own checkout page */
  form_url: string | null;
};

export type JccOrder = {
  order_id: string;
  order_number: string;
  kind: "invoice" | "counter";
  invoice_id: string | null;
  invoice_number: string | null;
  customer: string;
  amount_cents: number;
  refunded_cents: number;
  status: PayStatus;
  method: PayMethod | null;
  paid_on: string | null;
  form_url: string;
  created_at: string;
};

export type JccOrders = { gateway: "mock" | "test"; received_cents: number; orders: JccOrder[] };
export type CounterQr = { link_id: string; url: string; svg: string; gateway: "mock" | "test" };

export const ORDERS_PATH = "/jcc/orders";
export const COUNTER_PATH = "/jcc/counter";

export const payPagePath = (id: string) => `/jcc/pay/${encodeURIComponent(id)}`;

export function payTest(id: string, body: { method: PayMethod; amount_cents?: number; language: string }) {
  return api.post<PayPage>(`/jcc/mock/pay/${encodeURIComponent(id)}`, body);
}

export function declineTest(id: string, body: { amount_cents?: number; language: string }) {
  return api.post<PayPage>(`/jcc/mock/decline/${encodeURIComponent(id)}`, body);
}
