"use client";

import { AlertTriangle, Bell, CalendarClock, Info } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";

import { ALERTS_REFRESH_EVENT, type Alert, type AlertSeverity, type AlertsResponse } from "@/components/alerts/types";
import { useSeenAlerts } from "@/components/alerts/use-seen-alerts";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const REFRESH_MS = 60_000;
const PANEL_MAX_PX = 384;
const GUTTER_PX = 16;

/** The header bell: an unread count and a panel listing everything that needs attention. */
export function AlertsBell() {
  const { t } = useI18n();
  const pathname = usePathname();
  const { data, error, loading, refresh } = useApi<AlertsResponse>("/alerts");
  const alerts = useMemo(() => data?.alerts ?? [], [data]);
  const ids = useMemo(() => alerts.map((a) => a.id), [alerts]);
  const { seen, markRead, markAllRead } = useSeenAlerts(data ? ids : undefined);
  const unread = alerts.filter((a) => !seen.has(a.id)).length;

  const [open, setOpen] = useState(false);
  const [place, setPlace] = useState<{ right: number; width: number }>({ right: 0, width: PANEL_MAX_PX });
  const wrapRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const panelId = useId();
  const headingId = `${panelId}-title`;

  // Keep the list fresh: on navigation, demo reset, explicit refresh events, focus and a slow timer.
  const firstPath = useRef(true);
  useEffect(() => {
    if (firstPath.current) {
      firstPath.current = false;
      return;
    }
    void refresh();
  }, [pathname, refresh]);
  useEffect(() => {
    const again = () => void refresh();
    window.addEventListener("pyxis:reset", again);
    window.addEventListener(ALERTS_REFRESH_EVENT, again);
    window.addEventListener("focus", again);
    const timer = window.setInterval(again, REFRESH_MS);
    return () => {
      window.removeEventListener("pyxis:reset", again);
      window.removeEventListener(ALERTS_REFRESH_EVENT, again);
      window.removeEventListener("focus", again);
      window.clearInterval(timer);
    };
  }, [refresh]);

  // Place the panel under the bell without spilling out of the viewport on small screens.
  const measure = useCallback(() => {
    const rect = buttonRef.current?.getBoundingClientRect();
    if (!rect) return;
    const vw = document.documentElement.clientWidth;
    const width = Math.min(PANEL_MAX_PX, vw - 2 * GUTTER_PX);
    const edge = Math.min(Math.max(rect.right, GUTTER_PX + width), vw - GUTTER_PX);
    setPlace({ right: rect.right - edge, width });
  }, []);

  const close = useCallback((returnFocus: boolean) => {
    setOpen(false);
    if (returnFocus) buttonRef.current?.focus();
  }, []);

  const toggle = () => {
    if (open) return close(false);
    measure();
    setOpen(true);
    void refresh();
  };

  useEffect(() => {
    if (!open) return;
    panelRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        close(true);
      }
    };
    const onPointer = (e: PointerEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) close(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onPointer);
    window.addEventListener("resize", measure);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onPointer);
      window.removeEventListener("resize", measure);
    };
  }, [open, close, measure]);

  // Tabbing out of the panel closes it (it is a non-modal popover).
  const onBlur = (e: React.FocusEvent) => {
    if (open && e.relatedTarget && !wrapRef.current?.contains(e.relatedTarget as Node)) close(false);
  };

  return (
    <div ref={wrapRef} className="relative" onBlur={onBlur}>
      <button
        ref={buttonRef}
        type="button"
        onClick={toggle}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        aria-label={unread > 0 ? t("alerts.buttonUnread", { count: unread }) : t("alerts.button")}
        className={cn(
          "relative inline-flex size-11 items-center justify-center rounded-md text-ink transition-colors hover:bg-muted",
          "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris",
          open && "bg-muted",
        )}
      >
        <Bell aria-hidden className="size-5" strokeWidth={1.75} />
        {unread > 0 && (
          <span
            aria-hidden
            data-testid="alerts-count"
            className="absolute top-0 right-0 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-ink px-1 text-[10px] leading-4 font-semibold text-white ring-2 ring-card"
          >
            {unread > 9 ? "9+" : unread}
          </span>
        )}
      </button>

      {open && (
        <div
          ref={panelRef}
          id={panelId}
          role="dialog"
          aria-labelledby={headingId}
          tabIndex={-1}
          style={{ right: place.right, width: place.width }}
          className="absolute top-full z-50 mt-2 rounded-lg border border-border bg-card text-left shadow-lg outline-none"
        >
          <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b border-border px-4 py-2">
            <h2 id={headingId} className="text-base font-semibold text-ink">
              {t("alerts.title")}
            </h2>
            {alerts.length > 0 &&
              (unread > 0 ? (
                <button
                  type="button"
                  onClick={markAllRead}
                  className="inline-flex min-h-11 items-center rounded-md px-1 text-sm font-medium text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-verdigris"
                >
                  {t("alerts.markAllRead")}
                </button>
              ) : (
                <span className="inline-flex min-h-11 items-center text-sm text-muted-foreground">{t("alerts.allRead")}</span>
              ))}
          </div>
          <PanelBody
            alerts={alerts}
            seen={seen}
            loading={loading && !data}
            error={error && !data ? error : undefined}
            onRetry={() => void refresh()}
            onPick={(a) => {
              markRead(a.id);
              close(false);
            }}
          />
        </div>
      )}
    </div>
  );
}

function PanelBody({
  alerts,
  seen,
  loading,
  error,
  onRetry,
  onPick,
}: {
  alerts: Alert[];
  seen: Set<string>;
  loading: boolean;
  error: Error | undefined;
  onRetry: () => void;
  onPick: (a: Alert) => void;
}) {
  const { t } = useI18n();
  if (error) {
    return (
      <div className="px-4 py-5 text-sm" role="alert">
        <p className="text-ink">{t("alerts.error")}</p>
        <button
          type="button"
          onClick={onRetry}
          className="mt-2 inline-flex min-h-11 items-center font-medium text-verdigris-deep underline-offset-2 hover:underline"
        >
          {t("alerts.retry")}
        </button>
      </div>
    );
  }
  if (loading) {
    return (
      <p className="px-4 py-5 text-sm text-muted-foreground" role="status">
        {t("alerts.loading")}
      </p>
    );
  }
  if (alerts.length === 0) {
    return (
      <div className="px-4 py-6 text-sm">
        <p className="font-medium text-ink">{t("alerts.empty")}</p>
        <p className="mt-1 text-muted-foreground">{t("alerts.emptyHint")}</p>
      </div>
    );
  }
  return (
    <ul
      tabIndex={0}
      aria-label={t("alerts.listLabel")}
      className="max-h-[min(70vh,32rem)] overflow-y-auto overscroll-contain p-1.5 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-verdigris"
    >
      {alerts.map((a) => (
        <AlertRow key={a.id} alert={a} unread={!seen.has(a.id)} onPick={() => onPick(a)} />
      ))}
    </ul>
  );
}

const KINDS = new Set(["shortfall", "buffer", "overdue", "bill", "vat", "proposals", "consent"]);

const ICONS: Record<AlertSeverity, typeof Info> = {
  critical: AlertTriangle,
  warning: CalendarClock,
  info: Info,
};

const TONE: Record<AlertSeverity, { icon: string; label: string }> = {
  critical: { icon: "bg-shortfall-soft text-shortfall", label: "text-shortfall" },
  warning: { icon: "bg-carob-soft text-carob-deep", label: "text-carob-deep" },
  info: { icon: "bg-accent text-verdigris-deep", label: "text-verdigris-deep" },
};

function AlertRow({ alert, unread, onPick }: { alert: Alert; unread: boolean; onPick: () => void }) {
  const { t, lang, locale } = useI18n();
  const Icon = ICONS[alert.severity] ?? Info;
  const tone = TONE[alert.severity] ?? TONE.info;
  const el = lang === "el";
  const kindKey = `alerts.kind.${alert.kind}` as keyof Messages;
  const kindLabel = KINDS.has(alert.kind) ? t(kindKey) : t(`alerts.severity.${alert.severity}` as keyof Messages);
  return (
    <li>
      <Link
        href={alert.href}
        onClick={onPick}
        data-testid="alert-item"
        className={cn(
          "flex gap-3 rounded-md px-2.5 py-3 transition-colors hover:bg-muted",
          "focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-verdigris",
        )}
      >
        <span aria-hidden className={cn("mt-0.5 inline-flex size-8 shrink-0 items-center justify-center rounded-full", tone.icon)}>
          <Icon className="size-4" strokeWidth={2} />
        </span>
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs">
            <span className={cn("font-semibold", tone.label)}>{kindLabel}</span>
            <span className="text-muted-foreground">{formatDate(alert.date, locale)}</span>
            {unread && (
              <span className="inline-flex items-center gap-1 font-medium text-ink">
                <span aria-hidden className="size-1.5 rounded-full bg-ink" />
                {t("alerts.new")}
              </span>
            )}
          </span>
          <span className={cn("mt-0.5 block text-sm break-words text-ink", unread ? "font-semibold" : "font-medium")}>
            {el ? alert.title_el || alert.title : alert.title}
          </span>
          <span className="mt-0.5 block text-sm break-words text-muted-foreground">
            {el ? alert.body_el || alert.body : alert.body}
          </span>
          <span className="mt-1 block text-sm font-medium text-verdigris-deep">
            {el ? alert.link_label_el || alert.link_label : alert.link_label}
          </span>
        </span>
      </Link>
    </li>
  );
}
