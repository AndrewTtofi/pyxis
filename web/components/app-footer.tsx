"use client";

import Link from "next/link";

import { useI18n } from "@/lib/i18n";

export function AppFooter({ mockMode, onReset }: { mockMode?: boolean; onReset: () => void }) {
  const { t } = useI18n();
  const link = "inline-flex min-h-8 items-center underline-offset-2 hover:text-ink hover:underline";
  return (
    <footer className="border-t border-border">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 py-4 text-sm text-muted-foreground sm:px-6">
        <span>{t("footer.licence")}</span>
        <div className="flex flex-wrap items-center gap-x-5">
          <Link href="/pitch" className={link}>
            {t("footer.pitch")}
          </Link>
          {mockMode && (
            <button type="button" className={link} onClick={() => window.confirm(t("footer.resetConfirm")) && onReset()}>
              {t("footer.reset")}
            </button>
          )}
        </div>
      </div>
    </footer>
  );
}
