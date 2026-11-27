"use client";

import { Copy, Mail, MessageCircle, Phone, Share2 } from "lucide-react";
import { useEffect, useState } from "react";

import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/**
 * Send a text through the apps people in Cyprus already use: WhatsApp, Viber, email, or the phone's own
 * share sheet. Deep links only: no account, no API key, and nothing leaves the device until the user sends it.
 */
export function ShareBar({ text, subject, className }: { text: string; subject?: string; className?: string }) {
  const { t } = useI18n();
  const [canShare, setCanShare] = useState(false);
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- feature detection after mount
    setCanShare(typeof navigator !== "undefined" && typeof navigator.share === "function");
  }, []);

  const full = subject ? `${subject}\n\n${text}` : text;
  const enc = encodeURIComponent(full);
  const item =
    "inline-flex min-h-11 items-center gap-1.5 rounded-xl border border-border bg-card px-3 text-sm font-medium text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris";

  return (
    <div role="group" aria-label={t("share.label")} className={cn("flex flex-wrap items-center gap-2", className)}>
      <span className="text-sm text-muted-foreground">{t("share.label")}</span>
      <a className={item} href={`https://wa.me/?text=${enc}`} target="_blank" rel="noopener noreferrer">
        <MessageCircle aria-hidden className="size-4 text-[#1f8f4e]" />
        WhatsApp
      </a>
      <a className={item} href={`viber://forward?text=${enc}`}>
        <Phone aria-hidden className="size-4 text-[#6f4bb5]" />
        Viber
      </a>
      <a className={item} href={`mailto:?subject=${encodeURIComponent(subject ?? "")}&body=${encodeURIComponent(text)}`}>
        <Mail aria-hidden className="size-4" />
        {t("share.email")}
      </a>
      {canShare ? (
        <button type="button" className={item} onClick={() => void navigator.share({ title: subject, text: full }).catch(() => {})}>
          <Share2 aria-hidden className="size-4" />
          {t("share.more")}
        </button>
      ) : (
        <button
          type="button"
          className={item}
          onClick={async () => {
            await navigator.clipboard?.writeText(full);
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
          }}
        >
          <Copy aria-hidden className="size-4" />
          <span aria-live="polite">{copied ? t("share.copied") : t("share.copy")}</span>
        </button>
      )}
    </div>
  );
}
