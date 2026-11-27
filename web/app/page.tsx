"use client";

import { useEffect } from "react";

import { AppShell, useShell } from "@/components/app-shell";
import { BusinessHome } from "@/components/home/business-home";
import { Landing } from "@/components/landing/landing";
import type { Connection } from "@/lib/api";
import { useApi } from "@/lib/use-api";

// "/": the public landing until a bank is linked, then the CFO's briefing (the forecast lives on /cashflow).
export default function Page() {
  const status = useApi<Connection>("/bank/status");
  const refresh = status.refresh;

  // "Reset demo" in the app disconnects: come back to the landing.
  useEffect(() => {
    const onReset = () => void refresh();
    window.addEventListener("pyxis:reset", onReset);
    return () => window.removeEventListener("pyxis:reset", onReset);
  }, [refresh]);

  if (status.data?.connected) {
    return (
      <AppShell requireConnection={false}>
        <Home onDisconnected={refresh} />
      </AppShell>
    );
  }
  // The landing is static, so it also shows when the API can't be reached (connecting then explains why).
  if (status.data || status.error) return <Landing />;
  return <div aria-busy className="min-h-dvh bg-ink" />;
}

function Home({ onDisconnected }: { onDisconnected: () => void }) {
  const { connection } = useShell();
  const disconnected = !!connection && !connection.connected;
  useEffect(() => {
    if (disconnected) onDisconnected();
  }, [disconnected, onDisconnected]);
  return connection?.connected ? <BusinessHome /> : null;
}
