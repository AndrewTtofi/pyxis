"use client";

import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** "Jinius (mock until the API is shared)": on every Jinius surface. */
export function JiniusMockBadge({ className }: { className?: string }) {
  const { t } = useI18n();
  return (
    <span className={cn("inline-flex shrink-0 items-center rounded-full border border-border bg-limestone px-2 py-0.5 text-xs font-medium text-ink/80", className)}>
      {t("jinius.mock")}
    </span>
  );
}
