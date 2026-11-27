"use client";

import { ArrowRight, ListChecks } from "lucide-react";
import Link from "next/link";

import type { NextStep } from "@/lib/funding-api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

/** Home's top item while a guided plan runs: "Next step: accept your Bank of Cyprus offer". */
export function GuidedNextStep({ workspace = "business" }: { workspace?: "business" | "personal" }) {
  const { t, lang } = useI18n();
  const { data } = useApi<{ next: NextStep | null }>(`/plans/next?workspace=${workspace}`);
  const n = data?.next;
  if (!n) return null;
  const L = (en: string, el: string) => (lang === "el" ? el : en);
  return (
    <Link
      href="/plans"
      data-testid="guided-next-step"
      className="mt-6 flex min-h-14 items-center gap-3 rounded-xl border-2 border-verdigris bg-card px-4 py-3 hover:bg-accent/40"
    >
      <ListChecks aria-hidden className="size-6 shrink-0 text-verdigris-deep" />
      <span className="min-w-0 flex-1">
        <span className="block text-sm text-muted-foreground">
          {L(n.title, n.title_el)} · {t("guided.progress", { done: n.done, total: n.total })}
        </span>
        <span className="block text-lg font-semibold text-ink">{t("guided.home.next", { title: L(n.step.title, n.step.title_el) })}</span>
      </span>
      <ArrowRight aria-hidden className="size-5 shrink-0 text-ink" />
    </Link>
  );
}
