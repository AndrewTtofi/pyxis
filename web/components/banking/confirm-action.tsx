"use client";

import { Check } from "lucide-react";
import { useState } from "react";

import { api } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { DATA_CHANGED_EVENT } from "@/lib/use-api";

const PRIMARY =
  "inline-flex min-h-11 items-center rounded-xl bg-ink px-3 text-sm font-semibold text-white hover:bg-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50";
const GHOST =
  "inline-flex min-h-11 items-center rounded-xl px-3 text-sm font-medium text-muted-foreground hover:bg-muted focus-visible:outline-2 focus-visible:outline-verdigris";

/**
 * A proposal's button: the first tap shows what will happen and the amount, the second runs it
 * (the API checks the account covers it, calls the bank and writes the audit log).
 */
export function ConfirmAction<T>({
  label,
  confirmLabel,
  path,
  body,
  amountCents,
  onDone,
}: {
  label: string;
  confirmLabel?: string;
  path: string;
  body?: unknown;
  amountCents?: number;
  onDone?: (result: T) => void;
}) {
  const { t, locale } = useI18n();
  const [state, setState] = useState<"idle" | "confirm" | "busy" | "done" | "error">("idle");
  const [error, setError] = useState("");

  const run = async () => {
    setState("busy");
    try {
      const result = await api.post<T>(path, body);
      setState("done");
      onDone?.(result);
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
    } catch (e) {
      setError((e as Error).message);
      setState("error");
    }
  };

  if (state === "done") {
    return (
      <span role="status" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-verdigris-deep">
        <Check aria-hidden className="size-4" />
        {t("banking.done")}
      </span>
    );
  }
  if (state === "confirm" || state === "busy") {
    return (
      <div className="w-full rounded-xl border border-border bg-limestone p-3">
        <p className="text-sm font-semibold text-ink">{confirmLabel ?? label}</p>
        {amountCents !== undefined && (
          <p className="mt-0.5 text-sm text-ink tabular-nums">{t("banking.amount", { amount: formatMoney(amountCents, locale) })}</p>
        )}
        <div className="mt-2 flex flex-wrap gap-2">
          <button type="button" disabled={state === "busy"} onClick={() => void run()} className={PRIMARY}>
            {state === "busy" ? t("banking.working") : t("banking.confirm")}
          </button>
          <button type="button" disabled={state === "busy"} onClick={() => setState("idle")} className={GHOST}>
            {t("banking.cancel")}
          </button>
        </div>
      </div>
    );
  }
  return (
    <div className="flex flex-col items-start gap-1">
      <button type="button" onClick={() => setState("confirm")} className={PRIMARY}>
        {label}
      </button>
      {state === "error" && (
        <p role="alert" className="text-sm text-shortfall">
          {t("banking.error", { reason: error })}
        </p>
      )}
    </div>
  );
}
