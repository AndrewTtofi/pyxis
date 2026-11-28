"use client";

import { MessageCircleQuestion } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { ASK_EVENT } from "@/components/app-shell";
import { btn } from "@/components/personal/ui";
import { MoreDetails } from "@/components/ui/decision";
import { MobileDisclosure } from "@/components/ui/mobile-disclosure";
import { useI18n } from "@/lib/i18n";
import { en, type Messages } from "@/lib/messages/en";
import { cn } from "@/lib/utils";

/*
 * Building blocks of the two Home pages, laid out like a written briefing rather than an account summary:
 * a dated heading, one status sentence, a short decision queue, the numbers as a ruled list, and the team's
 * one-line reports. Shared by the business (CFO) and personal (money coach) Home.
 */

/** "Good evening, Maria." by the hour; no name (an imported statement) gives "Good evening." */
export function useGreeting(name: string | null | undefined): string {
  const { t } = useI18n();
  const h = new Date().getHours();
  const part = h < 12 ? "morning" : h < 18 ? "afternoon" : "evening";
  if (!name) return t(`home.greeting.${part}Anon` as keyof Messages);
  return t(`home.greeting.${part}` as keyof Messages, { name });
}

/** The demo owner writes her name in Greek letters in Greek ("Maria" → "Μαρία"); other names stay as typed. */
export function useLocalName(name: string | null | undefined): string {
  const { t } = useI18n();
  const first = (name ?? "").trim().split(/\s+/)[0] ?? "";
  if (first && first === en["shell.personName"].split(" ")[0]) return t("shell.personName").split(" ")[0];
  return first;
}

/** "Friday, 27 November" for the forecast's today (the demo pins it), in the reader's language. */
export function useLongDay(iso: string | undefined): string {
  const { locale } = useI18n();
  const d = iso ? new Date(`${iso}T12:00:00`) : new Date();
  const text = new Intl.DateTimeFormat(locale, { weekday: "long", day: "numeric", month: "long" }).format(d);
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function BriefingHeader({
  day,
  greeting,
  role,
  status,
  primary,
}: {
  day: string;
  greeting: string;
  /** "Here's your CFO briefing." */
  role: string;
  status: ReactNode;
  primary: { href: string; label: string };
}) {
  const { t } = useI18n();
  return (
    <header className="pt-7 sm:pt-9">
      <p className="text-sm font-medium text-muted-foreground">{day}</p>
      <h1 className="mt-2 max-w-4xl text-[1.75rem] leading-tight font-semibold tracking-tight text-balance text-ink sm:text-4xl">
        {greeting} <span className="text-ink/55">{role}</span>
      </h1>
      <p data-testid="home-status" className="mt-3 max-w-3xl text-lg leading-relaxed text-pretty text-ink/85 sm:text-xl">
        {status}
      </p>
      <div className="mt-5 flex flex-wrap gap-2">
        <Link href={primary.href} className={btn.primary}>
          {primary.label}
        </Link>
        <button type="button" onClick={() => window.dispatchEvent(new Event(ASK_EVENT))} className={btn.secondary}>
          <MessageCircleQuestion aria-hidden className="size-4" />
          {t("home.cta.ask")}
        </button>
      </div>
    </header>
  );
}

/** A section of the briefing: a plain heading, no card unless the content is something to act on. */
export function BriefingSection({
  title,
  id,
  count,
  action,
  children,
  className,
}: {
  title: string;
  id: string;
  count?: number;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section aria-labelledby={id} className={cn("min-w-0", className)}>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 id={id} className="flex items-baseline gap-2 text-lg font-semibold text-ink">
          {title}
          {count !== undefined && count > 0 && (
            <span className="rounded-full bg-carob-soft px-2 py-0.5 text-sm font-semibold text-carob-deep tabular-nums">
              {count}
            </span>
          )}
        </h2>
        {action}
      </div>
      {children}
    </section>
  );
}

export type Metric = {
  label: string;
  value: string;
  href: string;
  tone?: "bad" | "good" | "quiet";
  via?: string;
  testId?: string;
};

/** The numbers as a ruled list: a plain label on the left, the value on the right. Each row links on. */
export function MetricList({ metrics, phoneRows }: { metrics: Metric[]; phoneRows?: number }) {
  return (
    <ul className="grid grid-cols-1 gap-x-8 sm:grid-cols-2 lg:grid-cols-1">
      {metrics.map((m, i) => (
        <li key={m.label} className={cn("border-t border-border", phoneRows != null && i >= phoneRows && "max-sm:hidden")}>
          <Link
            href={m.href}
            data-testid={m.testId}
            className="group grid min-h-11 grid-cols-[minmax(7rem,1fr)_minmax(0,auto)] items-baseline gap-x-3 py-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
          >
            <span className="min-w-0 text-sm [overflow-wrap:anywhere] text-muted-foreground group-hover:text-ink">
              {m.label}
              {m.via && <span className="block text-sm text-muted-foreground max-sm:hidden">{m.via}</span>}
            </span>
            <span
              className={cn(
                "min-w-0 text-right text-sm font-semibold [overflow-wrap:anywhere] tabular-nums group-hover:underline sm:text-base",
                m.tone === "bad" ? "text-shortfall" : m.tone === "good" ? "text-verdigris-deep" : m.tone === "quiet" ? "text-ink/70" : "text-ink",
              )}
            >
              {m.value}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export type TeamReport = {
  key: string;
  name: string;
  report: string;
  href: string;
  via?: string;
  /** Waiting on the owner, done something, or just watching. */
  state: "waiting" | "done" | "watching";
};

const DOT: Record<TeamReport["state"], string> = {
  waiting: "bg-carob",
  done: "bg-verdigris",
  watching: "bg-ink/25",
};

/** One line per team member: who they are, what they did or watch, and which partner they work through. */
export function TeamList({
  title,
  id,
  members,
  collapsed = false,
}: {
  title: string;
  id: string;
  members: TeamReport[];
  /** Closed behind its title on every screen size (business Home keeps the decisions first). */
  collapsed?: boolean;
}) {
  const list = (
    <ul className="grid gap-x-8 sm:grid-cols-2 xl:grid-cols-3">
      {members.map((m) => (
        <li key={m.key} className="border-t border-border">
          <Link
            href={m.href}
            data-testid={`team-${m.key}`}
            className="group flex min-h-11 gap-3 py-2.5 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
          >
            <span aria-hidden className={cn("mt-2 size-2 shrink-0 rounded-full", DOT[m.state])} />
            <span className="min-w-0">
              <span className="flex flex-wrap items-baseline gap-x-2">
                <span className="text-sm font-semibold text-ink group-hover:underline">{m.name}</span>
                {m.via && <span className="text-sm text-muted-foreground">{m.via}</span>}
              </span>
              <span className="mt-0.5 block text-sm leading-snug text-ink/80">{m.report}</span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
  if (collapsed) {
    return (
      <section aria-label={title} className="min-w-0">
        <MoreDetails summary={title}>{list}</MoreDetails>
      </section>
    );
  }
  return (
    <section aria-labelledby={id} className="min-w-0">
      <MobileDisclosure
        summary={title}
        desktopTitle={
          <h2 id={id} className="mb-1 text-lg font-semibold text-ink">
            {title}
          </h2>
        }
      >
        {list}
      </MobileDisclosure>
    </section>
  );
}
