import { api } from "@/lib/api";

// Types mirrored from api/app/personal/goal_path.py (GET /personal/goals/{id}/path).
export type PathAction =
  | { kind: "post"; path: string; body: Record<string, unknown>; label: string; label_el: string; confirm: string; confirm_el: string }
  | { kind: "link"; href: string; label: string; label_el: string }
  | { kind: "jinius"; listing_id: string; query: string; label: string; label_el: string };

export type PathCut = {
  id: string;
  source: "pyxis" | "jinius";
  title: string;
  title_el: string;
  monthly_cents: number;
  status: "open" | "taken";
};

export type PathStep = {
  id: "save" | "free_up" | "jinius" | "boc";
  n: number;
  who: "you" | "pyxis" | "boc" | "jinius";
  who_label: string;
  who_label_el: string;
  partner: "boc" | "jinius";
  status: "done" | "next" | "todo";
  optional: boolean;
  title: string;
  title_el: string;
  how: string;
  how_el: string;
  brings: string;
  brings_el: string;
  action: PathAction | null;
  amount_cents: number;
  cuts?: PathCut[];
};

export type GoalPath = {
  goal_id: number;
  kind: "simple" | "mortgage" | "car";
  name: string;
  name_el: string;
  target_cents: number;
  saved_cents: number;
  left_cents: number;
  target_date: string;
  price_cents: number;
  progress_pct: number;
  monthly_needed_cents: number;
  planned_cents: number;
  capacity_cents: number;
  affordable: boolean;
  affordable_with_path: boolean;
  affordable_en: string;
  affordable_el: string;
  freed_cents: number;
  to_free_cents: number;
  reach: {
    without: string | null;
    with: string | null;
    months_without: number | null;
    months_with: number | null;
    months_sooner: number;
    on_time_without: boolean | null;
    on_time_with: boolean | null;
  };
  headline_en: string;
  headline_el: string;
  done: number;
  total: number;
  steps: PathStep[];
  indicative_en: string;
  indicative_el: string;
};

export const goalPathUrl = (goalId: number) => `/personal/goals/path?goal=${goalId}`;
export const goalPathApi = {
  path: (goalId: number) => `/personal/goals/${goalId}/path`,
  run: (a: Extract<PathAction, { kind: "post" }>) => api.post<unknown>(a.path, a.body),
};
