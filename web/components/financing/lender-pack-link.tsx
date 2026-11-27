"use client";

import { FileDown } from "lucide-react";
import { useState } from "react";

import { API_URL } from "@/lib/api";
import { LENDER_PACK_PATH } from "@/lib/banking-api";
import { useI18n } from "@/lib/i18n";

/** B9: "Download lender pack": the reports PDF plus the lender pages, in the current language. */
export function LenderPackLink({ withNote = false }: { withNote?: boolean }) {
  const { t, lang } = useI18n();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  async function download() {
    setBusy(true);
    setFailed(false);
    try {
      const res = await fetch(`${API_URL}${LENDER_PACK_PATH}&lang=${lang}`, { cache: "no-store" });
      if (!res.ok) throw new Error(String(res.status));
      const blob = await res.blob();
      const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1];
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = name ?? "pyxis-lender-pack.pdf";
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
    <div className="flex flex-col items-start gap-1">
      <button
        type="button"
        onClick={() => void download()}
        disabled={busy}
        aria-busy={busy}
        className="inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-verdigris-deep underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:cursor-wait disabled:opacity-70"
      >
        <FileDown aria-hidden className="size-4" />
        {t("banking.lenderPack")}
      </button>
      {withNote && <p className="text-xs text-muted-foreground">{t("banking.lenderPackNote")}</p>}
      {failed && (
        <p role="alert" className="text-sm text-shortfall">
          {t("reports.pdf.error")}
        </p>
      )}
    </div>
  );
}
