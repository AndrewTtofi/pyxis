"use client";

import { useState } from "react";

import { useShell } from "@/components/app-shell";
import { API_URL } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

/** "Download PDF": fetches the server-rendered report in the current language and saves it. */
export function PdfButton() {
  const { t, lang } = useI18n();
  const { connection } = useShell();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  if (!connection?.connected) return null;

  async function download() {
    setBusy(true);
    setFailed(false);
    try {
      const res = await fetch(`${API_URL}/reports/pdf?lang=${lang}`, { cache: "no-store" });
      if (!res.ok) throw new Error(String(res.status));
      const blob = await res.blob();
      const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1];
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = name ?? `pyxis-report-${new Date().toISOString().slice(0, 10)}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col items-end gap-1.5">
      <button
        type="button"
        onClick={() => void download()}
        disabled={busy}
        aria-busy={busy}
        className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-verdigris-deep px-4 text-sm font-medium text-white hover:bg-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:cursor-wait disabled:opacity-70"
      >
        <svg aria-hidden="true" viewBox="0 0 20 20" className="size-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M10 3v10m0 0-4-4m4 4 4-4M4 16h12" />
        </svg>
        {busy ? t("reports.pdf.busy") : t("reports.pdf.download")}
      </button>
      {failed && (
        <p role="alert" className="text-sm text-shortfall">
          {t("reports.pdf.error")}
        </p>
      )}
    </div>
  );
}
