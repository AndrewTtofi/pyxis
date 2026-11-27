"use client";

import Link from "next/link";

import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n";

export function AppHeader({
  businessName,
  mockMode,
  alerts,
  menu,
}: {
  businessName?: string;
  mockMode?: boolean;
  /** The alerts bell (only passed once a bank is connected). */
  alerts?: React.ReactNode;
  menu?: React.ReactNode;
}) {
  const { t, lang, setLang } = useI18n();
  return (
    <header className="border-b border-border bg-card">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex min-w-0 items-baseline gap-3">
          <Link href="/" className="text-xl font-bold tracking-tight text-ink">
            Tameio<span className="text-verdigris">.</span>
          </Link>
          {businessName && <span className="truncate text-sm text-muted-foreground">{businessName}</span>}
        </div>
        <div className="flex items-center gap-2">
          {mockMode !== undefined && (
            <span
              title={mockMode ? t("mode.sandboxHint") : undefined}
              className={
                "rounded-full px-2.5 py-1 text-xs font-medium " +
                (mockMode ? "bg-carob-soft text-carob-deep" : "bg-accent text-verdigris-deep")
              }
            >
              {mockMode ? t("mode.sandbox") : t("mode.live")}
            </span>
          )}
          {alerts}
          <Button
            variant="ghost"
            size="sm"
            lang={lang === "en" ? "el" : "en"}
            title={t("lang.switchLabel")}
            onClick={() => setLang(lang === "en" ? "el" : "en")}
          >
            {t("lang.switch")}
          </Button>
          {menu}
        </div>
      </div>
    </header>
  );
}
