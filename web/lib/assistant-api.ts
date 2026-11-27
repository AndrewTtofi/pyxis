// Types for the assistant API (see docs/assistant-api.md).
export type Workspace = "business" | "personal";

export type ChatMessage = { role: "user" | "assistant"; content: string };

export type Tone = "bad" | "good" | "warn" | null;

export type AssistantCard =
  | { type: "metric"; label: string; value_cents: number; date?: string | null; tone?: Tone }
  | { type: "forecast"; points: { date: string; balance_cents: number; with_change_cents?: number | null }[]; labels?: [string, string] }
  | { type: "list"; title: string; items: { label: string; detail?: string | null; amount_cents?: number | null }[] }
  | {
      type: "afford";
      verdict: "yes" | "tight" | "no";
      label: string;
      amount_cents: number;
      lowest_cents: number;
      alternatives: { kind: string; label: string; verdict: "yes" | "tight" | "no" }[];
    };

export type AssistantAction = {
  id: string;
  label: string;
  href?: string;
  method?: string;
  path?: string;
  body?: unknown;
  done_label?: string;
  confirm?: boolean;
};

export type AssistantReply = {
  reply: string;
  engine: "rules" | "claude";
  cards: AssistantCard[];
  actions: AssistantAction[];
  suggestions: string[];
};
