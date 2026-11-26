"use client";

import { useI18n } from "@/lib/i18n";

export function LoadError({ error, onRetry }: { error: Error; onRetry: () => void }) {
  const { t } = useI18n();
  return (
    <div role="alert" className="rounded-md border border-shortfall/30 bg-shortfall-soft p-3 text-sm text-ink">
      {t("error.load", { reason: error.message })}{" "}
      <button type="button" onClick={onRetry} className="font-medium text-verdigris-deep underline underline-offset-2">
        {t("error.retry")}
      </button>
    </div>
  );
}
