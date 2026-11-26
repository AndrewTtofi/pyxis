"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";

type State<T> = { data: T | undefined; error: Error | undefined; loading: boolean };

/** Minimal GET hook with manual refresh. Pass `null` to skip fetching. */
export function useApi<T>(path: string | null) {
  const [state, setState] = useState<State<T>>({ data: undefined, error: undefined, loading: !!path });
  const seq = useRef(0);

  const load = useCallback(async () => {
    if (!path) return;
    const id = ++seq.current;
    setState((s) => ({ ...s, loading: true }));
    try {
      const data = await api.get<T>(path);
      if (id === seq.current) setState({ data, error: undefined, loading: false });
    } catch (error) {
      if (id === seq.current) setState((s) => ({ ...s, error: error as Error, loading: false }));
    }
  }, [path]);

  useEffect(() => {
    void load();
  }, [load]);

  return { ...state, refresh: load };
}
