"use client";

import Link from "next/link";

import type { Brief, BriefItem, BriefSection, BriefTone } from "@/lib/brief-api";
import { ShareBar } from "@/components/share/share-bar";
import { MoreDetails } from "@/components/ui/decision";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export function longDate(iso: string, locale: string) {
  const d = new Date(`${iso.slice(0, 10)}T12:00:00`);
  return new Intl.DateTimeFormat(locale, { weekday: "long", day: "numeric", month: "long" }).format(d);
}

const AMOUNT_TONE: Record<BriefTone, string> = {
  in: "text-verdigris-deep",
  positive: "text-verdigris-deep",
  out: "text-ink",
  neutral: "text-ink",
  deadline: "text-ink",
  shortfall: "text-shortfall",
};

const MARKER_TONE: Record<BriefTone, string> = {
  in: "bg-verdigris",
  positive: "bg-verdigris",
  out: "bg-ink/25",
  neutral: "bg-ink/25",
  deadline: "bg-carob",
  shortfall: "bg-shortfall",
};

/** The brief rendered as the email the owner receives. */
export function BriefEmail({ brief }: { brief: Brief }) {
  const { t, locale } = useI18n();
  const first = brief.sections[0];
  const recipient = brief.delivery.email
    ? `${brief.owner_name} <${brief.delivery.email}>`
    : `${brief.owner_name}, ${brief.business_name}`;

  return (
    <article
      aria-labelledby="brief-subject"
      className="min-w-0 overflow-hidden rounded-xl bg-card shadow-sm ring-1 ring-foreground/10"
    >
      <header className="border-b border-border bg-muted/40 px-4 py-4 sm:px-8 sm:py-5">
        <dl className="hidden grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1 text-sm sm:grid">
          <dt className="text-muted-foreground">{t("brief.from")}</dt>
          <dd className="min-w-0 break-words text-ink">{t("brief.fromName")}</dd>
          <dt className="text-muted-foreground">{t("brief.to")}</dt>
          <dd className="min-w-0 break-words text-ink">{recipient}</dd>
          <dt className="text-muted-foreground">{t("brief.date")}</dt>
          <dd className="min-w-0 text-ink">
            {longDate(brief.week.send_date, locale)}, {brief.delivery.time}
          </dd>
        </dl>
        <h2 id="brief-subject" className="text-xl sm:mt-4 font-semibold leading-snug text-ink sm:text-2xl">
          <span className="sr-only">{t("brief.subject")}: </span>
          {brief.subject}
        </h2>
      </header>

      <div className="px-4 py-6 sm:px-8 sm:py-8">
        <p className="text-base font-medium text-ink">{brief.greeting}</p>
        <div className="mt-3 max-w-prose space-y-3 text-base leading-relaxed text-ink">
          {brief.intro.map((para, i) => (
            <p key={i} className={cn(i === 0 && "text-lg leading-relaxed")}>
              {para}
            </p>
          ))}
        </div>

        {brief.sections.length === 0 ? (
          <>
            <p className="mt-8 text-sm text-muted-foreground">{t("brief.empty")}</p>
            <Signoff lines={brief.signoff} />
            <p className="mt-6 text-sm leading-relaxed text-muted-foreground">{brief.footer}</p>
          </>
        ) : (
          <div className="mt-8">
            {/* The first few lines of the first section; the rest of the email sits behind "Read the rest". */}
            <EmailSection section={{ ...first, items: first.items.slice(0, SHOWN), note: null, link: null }} compact />
          </div>
        )}

        {brief.sections.length > 0 && (
          <MoreDetails className="mt-4" summary={t("brief.readAll")}>
            <div className="space-y-8 pt-2">
              {(first.items.length > SHOWN || first.note || first.link) && (
                <EmailSection section={{ ...first, items: first.items.slice(SHOWN) }} continued />
              )}
              {brief.sections.slice(1).map((s) => (
                <EmailSection key={s.id} section={s} />
              ))}
              <Signoff lines={brief.signoff} />
              <p className="text-sm leading-relaxed text-muted-foreground">{brief.footer}</p>
            </div>
          </MoreDetails>
        )}
      </div>

      <ShareBar
        className="border-t border-border px-4 py-3 sm:px-8"
        subject={brief.subject}
        text={[
          brief.greeting,
          ...brief.sections.map((sec) =>
            [sec.title, ...sec.items.map((it) => `- ${it.text}${it.amount ? ` (${it.amount})` : ""}`)].join("\n"),
          ),
          brief.signoff.join("\n"),
        ].join("\n\n")}
      />
    </article>
  );
}

/** Lines shown before "Read the rest" (keeps the page to about two phone screens). */
const SHOWN = 3;

function Signoff({ lines }: { lines: string[] }) {
  return (
    <div className="mt-10 text-base text-ink">
      {lines.map((line, i) => (
        <p key={i} className={cn(i > 0 && "font-medium")}>
          {line}
        </p>
      ))}
    </div>
  );
}

function EmailSection({ section, continued, compact }: { section: BriefSection; continued?: boolean; compact?: boolean }) {
  const id = `brief-${section.id}${continued ? "-more" : ""}`;
  return (
    <section aria-labelledby={id} className="min-w-0">
      <h3 id={id} className={cn("text-base font-semibold text-ink", continued && "sr-only")}>
        {section.title}
      </h3>
      {section.items.length > 0 && <ul className="mt-2 divide-y divide-border border-y border-border">
        {section.items.map((item, i) => (
          <EmailItem key={i} item={item} compact={compact} />
        ))}
      </ul>}
      {(section.note || section.link) && (
        <div className="mt-2 flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
          {section.note && <p className="min-w-0 text-sm text-muted-foreground">{section.note}</p>}
          {section.link && (
            <Link
              href={section.link.href}
              className="inline-flex min-h-11 items-center rounded-sm text-sm font-medium text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
            >
              {section.link.label}
            </Link>
          )}
        </div>
      )}
    </section>
  );
}

function EmailItem({ item, compact }: { item: BriefItem; compact?: boolean }) {
  return (
    <li className="flex gap-3 py-3">
      <span aria-hidden className={cn("mt-2 size-2 shrink-0 rounded-full", MARKER_TONE[item.tone])} />
      <div className="min-w-0 flex-1">
        <div className="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-3">
          <p className="min-w-0 break-words text-base font-medium text-ink">{item.text}</p>
          {item.amount && (
            <p className={cn("shrink-0 text-base font-semibold tabular-nums", AMOUNT_TONE[item.tone])}>{item.amount}</p>
          )}
        </div>
        {item.when && (
          <p className={cn("mt-0.5 text-sm", item.tone === "deadline" ? "text-carob-deep" : "text-muted-foreground")}>
            {item.when}
          </p>
        )}
        {item.detail && !compact && <p className="mt-1 text-sm leading-relaxed text-muted-foreground">{item.detail}</p>}
      </div>
    </li>
  );
}
