"use client";

import { AgentsView } from "@/components/agents/agents-view";
import { AppShell } from "@/components/app-shell";

export default function Page() {
  return (
    <AppShell>
      <AgentsView />
    </AppShell>
  );
}
