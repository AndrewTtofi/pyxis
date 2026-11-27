// Next best actions (GET /actions/next, api/app/actions/engine.py): ranked Bank of Cyprus, Jinius
// and JCC steps that help this customer now. Taking one calls the existing endpoint in `path`
// (the API runs the funds check and writes the audit log) or opens `href`.

export type Workspace = "business" | "personal";

export type NextAction = {
  id: string;
  partner: "boc" | "jinius" | "jcc" | "city";
  kind: string;
  title: string;
  why: string;
  cta: string;
  done: string;
  benefit_cents: number;
  benefit_kind: "gap" | "year" | "sooner" | "monthly" | "none";
  benefit_label: string;
  due_date: string | null;
  score: number;
  score_parts: { benefit: number; urgency: number; fit: number };
  method: "POST" | "PUT" | "DELETE" | null;
  path: string | null;
  body: Record<string, unknown> | null;
  href: string | null;
  amount_cents: number | null;
};

export type NextActions = {
  workspace: Workspace;
  lang: "en" | "el";
  today: string;
  actions: NextAction[];
  total: number;
};

export const nextActionsPath = (workspace: Workspace, lang: string, limit = 20) =>
  `/actions/next?workspace=${workspace}&lang=${lang === "el" ? "el" : "en"}&limit=${limit}`;

/** Actions already shown elsewhere on Home (the decision queue): the agents' proposals. */
export const isPlanAction = (a: NextAction) => a.id.startsWith("proposal:") || a.id.startsWith("plan:");
