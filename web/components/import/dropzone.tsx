"use client";

import { FileUp } from "lucide-react";
import { useId, useRef, useState } from "react";

import { useI18n } from "@/lib/i18n";
import { ACCEPT } from "@/lib/import-api";
import { cn } from "@/lib/utils";

/** Drag a file in, or choose one. The native file input stays reachable by keyboard. */
export function Dropzone({ onFile, busyName }: { onFile: (file: File) => void; busyName: string | null }) {
  const { t } = useI18n();
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        const file = e.dataTransfer.files?.[0];
        if (file) onFile(file);
      }}
      className={cn(
        "flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors",
        over ? "border-verdigris bg-verdigris/5" : "border-border bg-card",
      )}
      aria-busy={!!busyName}
    >
      <FileUp aria-hidden className="size-8 text-verdigris-deep" strokeWidth={1.6} />
      <p className="mt-3 text-base font-semibold text-ink">{busyName ? t("import.drop.reading", { name: busyName }) : t("import.drop.title")}</p>
      {!busyName && (
        <>
          <p className="mt-1 text-sm text-muted-foreground">{t("import.drop.or")}</p>
          <label
            htmlFor={id}
            className="mt-2 inline-flex min-h-11 cursor-pointer items-center justify-center rounded-xl bg-ink px-4 text-sm font-semibold text-white transition-colors hover:bg-verdigris-deep has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-verdigris"
          >
            {t("import.drop.choose")}
            <input
              ref={input}
              id={id}
              type="file"
              accept={ACCEPT}
              className="sr-only"
              data-testid="import-file"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) onFile(file);
                e.target.value = "";
              }}
            />
          </label>
          <p className="mt-3 text-xs text-muted-foreground">{t("import.drop.hint")}</p>
        </>
      )}
    </div>
  );
}
