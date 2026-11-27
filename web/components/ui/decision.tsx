"use client";

// The one decision pattern used everywhere a Pyxis suggestion needs the owner's yes (see docs/plain-words.md):
// a headline sentence, one line on why with the key number large, one primary button, "Not now", and the rest
// behind "More details". Anything that moves money or contacts someone asks "Do this now?" first.
import { AlertTriangle, Check, ChevronDown, X } from "lucide-react";
import Link from "next/link";
import { type ReactNode, useEffect, useId, useRef, useState } from "react";

import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** Big, plain buttons (≥ 48px tall, 17px text). */
export const decisionBtn = {
  primary:
    "inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-ink px-5 text-base font-semibold text-white transition-colors hover:bg-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50",
  secondary:
    "inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-border bg-card px-5 text-base font-semibold text-ink transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50",
};

export type StatusLevel = "ok" | "soon" | "now";

const STATUS: Record<StatusLevel, { icon: typeof Check; cls: string }> = {
  ok: { icon: Check, cls: "bg-verdigris/10 text-verdigris-deep" },
  soon: { icon: AlertTriangle, cls: "bg-carob-soft text-carob-deep" },
  now: { icon: X, cls: "bg-shortfall text-white" },
};

/** Status as icon + colour + word, never colour alone. `label` overrides the default word. */
export function StatusBadge({ level, label, className }: { level: StatusLevel; label?: string; className?: string }) {
  const { t } = useI18n();
  const { icon: Icon, cls } = STATUS[level];
  return (
    <span className={cn("inline-flex min-h-7 items-center gap-1.5 rounded-full px-2.5 text-sm font-semibold", cls, className)}>
      <Icon aria-hidden className="size-4 shrink-0" strokeWidth={2.4} />
      {label ?? t(`ui.status.${level}`)}
    </span>
  );
}

/** Secondary information behind a native disclosure ("More details" by default). */
export function MoreDetails({
  summary,
  children,
  className,
  testId,
}: {
  summary?: string;
  children: ReactNode;
  className?: string;
  testId?: string;
}) {
  const { t } = useI18n();
  return (
    <details className={cn("group min-w-0", className)} data-testid={testId}>
      <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-1.5 rounded-lg text-base font-semibold text-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris [&::-webkit-details-marker]:hidden">
        <ChevronDown aria-hidden className="size-5 shrink-0 transition-transform group-open:rotate-180" />
        {summary ?? t("ui.moreDetails")}
      </summary>
      <div className="mt-2 min-w-0">{children}</div>
    </details>
  );
}

/** "Do this now?" as a modal dialog. Focus starts on the confirm button; Escape goes back. */
export function ConfirmDialog({
  title,
  body,
  confirmLabel,
  cancelLabel,
  busy,
  onConfirm,
  onCancel,
  children,
}: {
  title?: string;
  body?: ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
  children?: ReactNode;
}) {
  const { t } = useI18n();
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
    return () => d?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby={`${id}-t`}
      aria-describedby={body ? `${id}-b` : undefined}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) onCancel();
      }}
      className="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-2xl bg-card p-0 text-ink shadow-xl backdrop:bg-ink/50"
    >
      <div className="p-6">
        <h2 id={`${id}-t`} className="text-2xl font-bold text-ink">
          {title ?? t("ui.confirmTitle")}
        </h2>
        {body && (
          <div id={`${id}-b`} className="mt-3 text-lg leading-relaxed text-ink">
            {body}
          </div>
        )}
        {children}
        <div className="mt-6 flex flex-wrap gap-3">
          <button type="button" className={decisionBtn.primary} onClick={onConfirm} disabled={busy} autoFocus>
            <Check aria-hidden className="size-5" />
            {busy ? t("ui.working") : (confirmLabel ?? t("ui.yes"))}
          </button>
          <button type="button" className={decisionBtn.secondary} onClick={onCancel} disabled={busy}>
            {cancelLabel ?? t("ui.goBack")}
          </button>
        </div>
      </div>
    </dialog>
  );
}

type Action = {
  label?: string;
  /** Accessible name when several cards share the same button word. */
  ariaLabel?: string;
  href?: string;
  onClick?: () => void | Promise<void>;
  disabled?: boolean;
};

/**
 * One suggestion, one decision. `primary.confirm` (a sentence) asks "Do this now?" before acting;
 * leave it out for actions that only open a page.
 */
export function DecisionCard({
  as: Tag = "li",
  source,
  status,
  title,
  why,
  figure,
  primary,
  secondary,
  details,
  done,
  className,
  testId,
}: {
  as?: "li" | "div" | "article";
  /** Who suggests it or where it runs, e.g. "Bank of Cyprus". */
  source?: string;
  status?: { level: StatusLevel; label?: string };
  title: string;
  why?: ReactNode;
  /** The key number, shown large, e.g. "+€1,240". */
  figure?: string;
  primary?: Action & { confirm?: ReactNode; busy?: boolean };
  secondary?: Action;
  details?: ReactNode;
  /** When set, the card shows this as a status line instead of its buttons. */
  done?: string;
  className?: string;
  testId?: string;
}) {
  const { t } = useI18n();
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const run = async () => {
    if (!primary?.onClick) return;
    setBusy(true);
    try {
      await primary.onClick();
    } finally {
      setBusy(false);
      setAsking(false);
    }
  };
  const isBusy = busy || !!primary?.busy;
  return (
    <Tag className={cn("min-w-0 rounded-2xl border border-border bg-card p-5", className)} data-testid={testId}>
      {(source || status) && (
        <div className="mb-2 flex flex-wrap items-center gap-x-3 gap-y-1">
          {status && <StatusBadge level={status.level} label={status.label} />}
          {source && <span className="text-sm font-medium text-muted-foreground">{source}</span>}
        </div>
      )}
      <h3 className="text-lg leading-snug font-semibold text-balance text-ink">{title}</h3>
      {figure && <p className="mt-1 text-2xl font-bold text-verdigris-deep tabular-nums">{figure}</p>}
      {why && <div className="mt-1 text-base leading-relaxed text-ink/85">{why}</div>}
      {done ? (
        <p role="status" className="mt-3 inline-flex items-center gap-2 text-base font-semibold text-verdigris-deep">
          <Check aria-hidden className="size-5" />
          {done}
        </p>
      ) : (
        (primary || secondary) && (
          <div className="mt-4 flex flex-wrap gap-3">
            {primary &&
              (primary.href ? (
                <Link href={primary.href} aria-label={primary.ariaLabel} className={decisionBtn.primary}>
                  {primary.label ?? t("ui.yes")}
                </Link>
              ) : (
                <button
                  type="button"
                  aria-label={primary.ariaLabel}
                  disabled={primary.disabled || isBusy}
                  onClick={() => (primary.confirm ? setAsking(true) : void run())}
                  className={decisionBtn.primary}
                >
                  {isBusy ? t("ui.working") : (primary.label ?? t("ui.yes"))}
                </button>
              ))}
            {secondary &&
              (secondary.href ? (
                <Link href={secondary.href} aria-label={secondary.ariaLabel} className={decisionBtn.secondary}>
                  {secondary.label ?? t("ui.notNow")}
                </Link>
              ) : (
                <button
                  type="button"
                  aria-label={secondary.ariaLabel}
                  disabled={secondary.disabled || isBusy}
                  onClick={() => void secondary.onClick?.()}
                  className={decisionBtn.secondary}
                >
                  {secondary.label ?? t("ui.notNow")}
                </button>
              ))}
          </div>
        )
      )}
      {details && <MoreDetails className="mt-3">{details}</MoreDetails>}
      {asking && primary?.confirm && (
        <ConfirmDialog body={primary.confirm} busy={isBusy} onConfirm={() => void run()} onCancel={() => setAsking(false)} />
      )}
    </Tag>
  );
}
