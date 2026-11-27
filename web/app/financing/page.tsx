"use client";

import { AppShell } from "@/components/app-shell";
import { FinancingView } from "@/components/financing/financing-view";

export default function Page() {
  return (
    <AppShell>
      <FinancingView />
    </AppShell>
  );
}
