"use client";

import { AppShell, useShell } from "@/components/app-shell";
import { ConnectPanel } from "@/components/connect-panel";
import { BusinessHome } from "@/components/home/business-home";

// Home: the connect screen until a bank is linked, then the CFO's briefing (the forecast lives on /cashflow).
export default function Page() {
  return (
    <AppShell requireConnection={false}>
      <Home />
    </AppShell>
  );
}

function Home() {
  const { connection } = useShell();
  if (!connection) return null;
  return connection.connected ? <BusinessHome /> : <ConnectPanel />;
}
