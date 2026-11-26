"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { API_URL, apiGet, type Health } from "@/lib/api";

type State = { kind: "loading" } | { kind: "ok"; health: Health } | { kind: "error"; message: string };

export function HealthStatus() {
  const [state, setState] = useState<State>({ kind: "loading" });

  const check = useCallback(async () => {
    setState({ kind: "loading" });
    try {
      setState({ kind: "ok", health: await apiGet<Health>("/health") });
    } catch (e) {
      setState({ kind: "error", message: e instanceof Error ? e.message : String(e) });
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- one-off fetch on mount
    void check();
  }, [check]);

  return (
    <div className="space-y-3 text-sm">
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        <dt className="text-muted-foreground">API</dt>
        <dd className="font-mono">{API_URL}</dd>
        <dt className="text-muted-foreground">Status</dt>
        <dd>
          {state.kind === "loading" && "checking…"}
          {state.kind === "ok" && <span className="text-green-600">{state.health.status}</span>}
          {state.kind === "error" && <span className="text-red-600">down ({state.message})</span>}
        </dd>
        {state.kind === "ok" && (
          <>
            <dt className="text-muted-foreground">Database</dt>
            <dd className={state.health.database === "up" ? "text-green-600" : "text-red-600"}>
              {state.health.database}
            </dd>
            <dt className="text-muted-foreground">Mock mode</dt>
            <dd>{state.health.mock_mode ? "on" : "off"}</dd>
          </>
        )}
      </dl>
      <Button variant="outline" size="sm" onClick={() => void check()}>
        Re-check
      </Button>
    </div>
  );
}
