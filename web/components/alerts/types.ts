/** GET /alerts (api/app/routers/alerts.py): what needs the owner's attention right now. */
export type AlertSeverity = "critical" | "warning" | "info";

export type Alert = {
  id: string;
  kind: "shortfall" | "buffer" | "overdue" | "vat" | "bill" | "proposals" | "consent" | string;
  severity: AlertSeverity;
  title: string;
  title_el: string;
  body: string;
  body_el: string;
  date: string;
  amount_cents: number | null;
  href: string;
  link_label: string;
  link_label_el: string;
};

export type AlertsResponse = { today: string; alerts: Alert[] };

/** Pages can dispatch this window event after changing data (e.g. approving a proposal). */
export const ALERTS_REFRESH_EVENT = "tameio:alerts-refresh";
