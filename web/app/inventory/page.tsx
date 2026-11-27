"use client";

import { AppShell } from "@/components/app-shell";
import { InventoryView } from "@/components/inventory/inventory-view";

export default function Page() {
  return (
    <AppShell>
      <InventoryView />
    </AppShell>
  );
}
