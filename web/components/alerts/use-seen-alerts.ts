"use client";

import { useCallback, useEffect, useState } from "react";

const STORAGE_KEY = "tameio.alerts.seen";

function load(): string[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((x): x is string => typeof x === "string") : [];
  } catch {
    return [];
  }
}

function save(ids: string[]) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(ids));
  } catch {
    // Private mode or blocked storage: read state simply won't survive a reload.
  }
}

/**
 * Which alerts the owner has already seen, kept in this browser only (alerts have stable ids
 * that change when the underlying fact changes, so a new problem shows up as new again).
 */
export function useSeenAlerts(currentIds: string[] | undefined) {
  const [seen, setSeen] = useState<Set<string>>(() => new Set());

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- restore from storage once
    setSeen(new Set(load()));
  }, []);

  const update = useCallback(
    (add: string[]) => {
      setSeen((prev) => {
        // Keep only ids that still exist, so the stored list never grows without bound.
        const keep = new Set(currentIds ?? []);
        const next = new Set([...prev].filter((id) => keep.has(id)));
        for (const id of add) next.add(id);
        save([...next]);
        return next;
      });
    },
    [currentIds],
  );

  const markRead = useCallback((id: string) => update([id]), [update]);
  const markAllRead = useCallback(() => update(currentIds ?? []), [update, currentIds]);

  return { seen, markRead, markAllRead };
}
