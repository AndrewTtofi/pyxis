"use client";

import { BadgeEuro, CircleCheck, CircleDashed, CircleDot, Gift, Sparkles, Zap } from "lucide-react";
import Link from "next/link";

import { btn } from "@/components/personal/ui";
import type { GuideStep, Package } from "@/lib/b2c-api";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { cn } from "@/lib/utils";

const EL_MONTHS_ACC = ["Ιανουάριο", "Φεβρουάριο", "Μάρτιο", "Απρίλιο", "Μάιο", "Ιούνιο", "Ιούλιο", "Αύγουστο", "Σεπτέμβριο", "Οκτώβριο", "Νοέμβριο", "Δεκέμβριο"];

/** "April 2029"; in Greek after "τον" the accusative ("Απρίλιο 2029") when `after` is set. */
export function monthYear(iso: string, locale: string, after = false) {
  const d = new Date(`${iso.slice(0, 10)}T12:00:00`);
  if (after && locale.startsWith("el")) return `${EL_MONTHS_ACC[d.getMonth()]} ${d.getFullYear()}`;
  return new Intl.DateTimeFormat(locale, { month: "long", year: "numeric" }).format(d);
}

/** "Pyxis suggests: …" in one line, with one link. Used where a feature fits without being asked. */
export function PyxisSuggests({ text, href, cta, className, testId }: { text: string; href?: string; cta?: string; className?: string; testId?: string }) {
  const { t } = useI18n();
  return (
    <p className={cn("flex flex-wrap items-center gap-x-2 gap-y-1 rounded-2xl border border-verdigris/40 bg-accent/50 px-4 py-3 text-base text-ink", className)} data-testid={testId}>
      <Sparkles aria-hidden className="size-5 shrink-0 text-verdigris-deep" />
      <span className="font-semibold">{t("suggests.label")}:</span>
      <span className="min-w-0">{text}</span>
      {href && cta && (
        <Link href={href} className={cn(btn.link, "ml-auto")}>
          {cta}
        </Link>
      )}
    </p>
  );
}

const PKG_ICON = { fee: BadgeEuro, fast: Zap, gift: Gift };

/** The Bank of Cyprus salary-account package: icon + words, the figures labelled. */
export function PackageList({ pkg, className }: { pkg: Package; className?: string }) {
  const { lang } = useI18n();
  const el = lang === "el";
  return (
    <div className={className}>
      <ul className="grid gap-2">
        {pkg.items.map((i) => {
          const Icon = PKG_ICON[i.icon] ?? Gift;
          return (
            <li key={i.icon} className="flex items-start gap-3 text-base text-ink">
              <span aria-hidden className="grid size-9 shrink-0 place-items-center rounded-xl bg-accent text-verdigris-deep">
                <Icon className="size-5" />
              </span>
              <span className="pt-1.5">{el ? i.el : i.en}</span>
            </li>
          );
        })}
      </ul>
      <p className="mt-2 text-sm text-muted-foreground">{el ? pkg.label_el : pkg.label_en}</p>
    </div>
  );
}

/** A guided plan's steps: who does what, done / next / later, with words and icons. */
export function GuideSteps({ steps, className, title }: { steps: GuideStep[]; className?: string; title?: string }) {
  const { t, lang } = useI18n();
  const el = lang === "el";
  return (
    <div className={className}>
      {title && <h3 className="mb-2 text-sm font-semibold text-ink">{title}</h3>}
      <ol className="grid gap-2">
        {steps.map((s, i) => {
          const Icon = s.status === "done" ? CircleCheck : s.status === "next" ? CircleDot : CircleDashed;
          return (
            <li key={s.key} className={cn("flex items-start gap-3 rounded-xl p-2", s.status === "next" && "bg-accent/60")} data-status={s.status}>
              <Icon aria-hidden className={cn("mt-0.5 size-5 shrink-0", s.status === "done" ? "text-verdigris-deep" : s.status === "next" ? "text-ink" : "text-muted-foreground")} />
              <div className="min-w-0">
                <p className={cn("text-sm font-medium", s.status === "todo" ? "text-muted-foreground" : "text-ink")}>
                  {i + 1}. {el ? s.title_el : s.title_en}
                  <span className="sr-only"> ({t(`goals.step.${s.status}` as keyof Messages)})</span>
                </p>
                <p className="text-sm text-muted-foreground">
                  {t(`goals.who.${s.who}` as keyof Messages)} · {el ? s.how_el : s.how_en}
                </p>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
