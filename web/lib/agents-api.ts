// Types and calls for the agents page (api/app/routers/inbox.py).
import { api, type Proposal } from "@/lib/api";

export type AgentName = Proposal["agent"];
export type ProposalStatus = Proposal["status"];

export const AGENT_NAMES: AgentName[] = ["collections", "payments", "compliance", "financing", "procurement", "funding"];

export type StatusCounts = Record<ProposalStatus, number>;

export type AgentSummary = {
  agent: AgentName;
  counts: StatusCounts;
  added_cents: number;
  waiting_cents: number;
  last_activity_at: string | null;
};

export type AgentsSummary = {
  agents: AgentSummary[];
  totals: StatusCounts;
  added_cents: number;
  waiting_cents: number;
  last_activity_at: string | null;
};

export type AgentMessage = {
  proposal_id: number;
  status: ProposalStatus;
  delivery: "draft" | "outbox" | "not_sent";
  customer: string;
  to: string | null;
  language: "en" | "el" | string;
  subject: string;
  body: string;
  pay_link: string;
  invoice_number: string;
  amount_cents: number;
  due_date: string;
  days_overdue: number;
  created_at: string;
  sent_at: string | null;
};

export const agentsApi = {
  summary: () => api.get<AgentsSummary>("/agents/summary"),
  history: () => api.get<Proposal[]>("/agents/history"),
  messages: () => api.get<AgentMessage[]>("/agents/messages"),
  run: () => api.post<Proposal[]>("/agents/run"),
  approve: (id: number) => api.post<Proposal>(`/proposals/${id}/approve`).finally(refreshAlerts),
  reject: (id: number) => api.post<Proposal>(`/proposals/${id}/reject`).finally(refreshAlerts),
};

function refreshAlerts() {
  window.dispatchEvent(new Event("pyxis:alerts-refresh"));
}
