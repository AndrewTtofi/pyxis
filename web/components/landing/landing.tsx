"use client";

import {
  Briefcase,
  KeyRound,
  Layers,
  ScrollText,
  ShieldCheck,
  Upload,
  Wallet,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";

import { IngotMark, Logo } from "@/components/brand/logo";
import type { AccountType } from "@/lib/account-type";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { cn } from "@/lib/utils";

import { ConstellationNarrow, ConstellationWide, NeedleMark } from "./constellation";
import { HeroChat } from "./hero-chat";
import "./landing.css";
import { type Connect, useConnect } from "./use-connect";

type Key = keyof Messages;

const FOCUS_DARK = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sea";
const WRAP = "mx-auto w-full max-w-[88rem] px-4 sm:px-8 lg:px-12";
const PRIMARY_DARK = cn(
  "inline-flex items-center justify-center rounded-full bg-sea font-bold text-ink transition-colors hover:bg-white disabled:opacity-60",
  FOCUS_DARK,
);
const GHOST_DARK = cn(
  "inline-flex items-center justify-center rounded-full border border-white/35 font-semibold text-white transition-colors hover:bg-white/10 disabled:opacity-60",
  FOCUS_DARK,
);
const MUTED_ON_INK = "text-[#9fb2b5]";

function LangSwitch() {
  const { t, lang, setLang } = useI18n();
  return (
    <button
      type="button"
      lang={lang === "en" ? "el" : "en"}
      title={t("lang.switchLabel")}
      onClick={() => setLang(lang === "en" ? "el" : "en")}
      className={cn("inline-flex h-10 items-center rounded-full px-3 text-sm font-medium text-white hover:bg-white/10", FOCUS_DARK)}
    >
      {t("lang.switch")}
    </button>
  );
}

function TopBar({ c }: { c: Connect }) {
  const { t } = useI18n();
  return (
    <header className="sticky top-0 z-30 border-b border-white/10 bg-ink/95 text-white backdrop-blur">
      <div className={cn(WRAP, "flex h-16 items-center justify-between gap-2")}>
        <Link href="/" aria-label={t("landing.nav.label")} className={cn("rounded-lg py-1", FOCUS_DARK)}>
          <Logo tone="dark" />
        </Link>
        <div className="flex items-center gap-1 sm:gap-2">
          <LangSwitch />
          <Link
            href={c.importHref}
            className={cn("hidden h-10 items-center rounded-full px-3 text-sm font-medium text-white hover:bg-white/10 md:inline-flex", FOCUS_DARK)}
          >
            {t("landing.cta.upload")}
          </Link>
          <button type="button" onClick={c.connect} disabled={c.busy} className={cn(PRIMARY_DARK, "h-10 px-4 text-sm")}>
            {t("landing.cta.demo")}
          </button>
        </div>
      </div>
    </header>
  );
}

function Hero({ c }: { c: Connect }) {
  const { t, lang } = useI18n();
  return (
    <section aria-labelledby="landing-title" className="relative overflow-hidden bg-ink text-white">
      <ConstellationWide />
      <ConstellationNarrow />
      {/* Phones: headline, the conversation, then the partners. Desktop: text on the left, conversation on the right. */}
      <div className={cn(WRAP, "relative grid gap-12 pt-44 pb-16 sm:pt-48 lg:grid-cols-12 lg:grid-rows-[auto_1fr] lg:gap-x-10 lg:gap-y-0 lg:pt-20 lg:pb-24")}>
        <div className="min-w-0 lg:col-span-7 lg:row-start-1 lg:pt-6">
          <h1
            id="landing-title"
            className={cn(
              "landing-display",
              "text-white",
              lang === "el"
                ? "max-w-[18ch] text-[clamp(2.1rem,1rem+3.6vw,4.4rem)]"
                : "max-w-[15ch] text-[clamp(2.75rem,1.1rem+4.7vw,5.6rem)]",
            )}
          >
            {t("landing.hero.title")}
          </h1>
          <p className={cn("mt-7 max-w-[34rem] text-lg leading-relaxed sm:text-xl", MUTED_ON_INK)}>
            {t("landing.hero.body")}
          </p>
          <div className="mt-9 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
            <button type="button" onClick={c.connect} disabled={c.busy} className={cn(PRIMARY_DARK, "h-14 px-8 text-lg")}>
              {c.busy ? t("connect.connecting") : t("landing.cta.connect")}
            </button>
            <button type="button" onClick={c.connect} disabled={c.busy} className={cn(GHOST_DARK, "h-14 px-7 text-lg")}>
              {t("landing.cta.demo")}
            </button>
          </div>
          {c.failed && (
            <p role="alert" className="mt-3 text-sm font-medium text-[#ff8f86]">
              {t("connect.failed")}
            </p>
          )}
        </div>

        <div className="min-w-0 lg:col-span-5 lg:col-start-8 lg:row-span-2 lg:row-start-1 lg:pt-2">
          <HeroChat />
        </div>
        <div className="min-w-0 lg:col-span-7 lg:row-start-2 lg:mt-12">
          <div>
            <p className={cn("text-sm font-medium", MUTED_ON_INK)}>{t("landing.hero.runsOn")}</p>
            <ul className="mt-3 grid gap-3 sm:grid-cols-2 sm:max-w-[36rem]">
              {[
                [t("landing.boc.name"), t("landing.hero.bocNote")],
                ["Jinius", t("landing.hero.jiniusNote")],
              ].map(([name, note]) => (
                <li key={name} className="rounded-2xl border border-white/15 bg-ink/70 px-5 py-4 backdrop-blur-sm">
                  <span className="block text-2xl font-[760] tracking-tight text-white">{name}</span>
                  <span className={cn("block text-sm", MUTED_ON_INK)}>{note}</span>
                </li>
              ))}
            </ul>
            <p className={cn("relative mt-4 w-fit rounded-md bg-ink/85 py-0.5 pr-2 text-sm", MUTED_ON_INK)}>{t("landing.disclaimer")}</p>
          </div>
        </div>
      </div>
    </section>
  );
}

function SectionHead({ title, body, id, className }: { title: string; body?: string; id: string; className?: string }) {
  return (
    <div className={cn("max-w-2xl", className)}>
      <h2 id={id} className={cn("landing-display-soft", "text-[clamp(2.1rem,1.2rem+2.6vw,3.6rem)]")}>
        {title}
      </h2>
      {body && <p className="mt-5 text-lg leading-relaxed opacity-90">{body}</p>}
    </div>
  );
}

function HowItWorks() {
  const { t } = useI18n();
  const steps = [1, 2, 3, 4] as const;
  return (
    <section aria-labelledby="landing-how" className="bg-background py-20 text-ink sm:py-28">
      <div className={WRAP}>
        <SectionHead id="landing-how" title={t("landing.how.title")} body={t("landing.how.body")} />
        <ol className="relative mt-14 grid gap-10 md:grid-cols-2 lg:grid-cols-4 lg:gap-8">
          <span aria-hidden className="absolute top-6 right-0 left-6 hidden h-px bg-input/50 lg:block" />
          {steps.map((n) => (
            <li key={n} className="relative min-w-0">
              <span
                aria-hidden
                className={cn(
                  "relative grid size-12 place-items-center rounded-full text-lg font-bold",
                  n === 4 ? "bg-verdigris-deep text-white" : "border border-input bg-background text-ink",
                )}
              >
                {n}
              </span>
              <h3 className="mt-6 text-xl font-bold tracking-tight">{t(`landing.how.${n}.title` as Key)}</h3>
              <p className="mt-2 leading-relaxed text-muted-foreground">{t(`landing.how.${n}.body` as Key)}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

function BuiltOnBoc() {
  const { t } = useI18n();
  const rows: [Key, Key, string][] = [
    ["landing.boc.ob.title", "landing.boc.ob.body", "PSD2 Accounts API"],
    ["landing.boc.pay.title", "landing.boc.pay.body", "B2B Payments API"],
    ["landing.boc.loan.title", "landing.boc.loan.body", "Business lending"],
  ];
  return (
    <section aria-labelledby="landing-boc" className="bg-card py-20 text-ink sm:py-28">
      <div className={cn(WRAP, "grid gap-12 lg:grid-cols-12")}>
        <div className="lg:col-span-5">
          <SectionHead id="landing-boc" title={t("landing.boc.title")} body={t("landing.boc.body")} />
        </div>
        <dl className="divide-y divide-border border-y border-border lg:col-span-7">
          {rows.map(([title, body, api]) => (
            <div key={title} className="grid gap-2 py-7 sm:grid-cols-[1fr_auto] sm:gap-x-8">
              <dt className="text-2xl font-bold tracking-tight">{t(title)}</dt>
              <dd className="text-sm font-medium text-muted-foreground sm:row-span-2 sm:pt-2 sm:text-right">{api}</dd>
              <dd className="max-w-xl text-lg leading-relaxed text-muted-foreground">{t(body)}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}

function RunsOnJinius() {
  const { t } = useI18n();
  const items: [Key, Key][] = [
    ["landing.jinius.invoice.title", "landing.jinius.invoice.body"],
    ["landing.jinius.public.title", "landing.jinius.public.body"],
    ["landing.jinius.tender.title", "landing.jinius.tender.body"],
    ["landing.jinius.market.title", "landing.jinius.market.body"],
  ];
  return (
    <section aria-labelledby="landing-jinius" className="bg-sea py-20 text-ink sm:py-28">
      <div className={cn(WRAP, "grid gap-12 lg:grid-cols-12")}>
        <div className="lg:col-span-5">
          <SectionHead id="landing-jinius" title={t("landing.jinius.title")} body={t("landing.jinius.body")} />
        </div>
        <ul className="grid gap-x-10 gap-y-2 sm:grid-cols-2 lg:col-span-7">
          {items.map(([title, body]) => (
            <li key={title} className="border-t-2 border-ink py-6">
              <h3 className="text-2xl font-bold tracking-tight">{t(title)}</h3>
              <p className="mt-2 text-lg leading-relaxed">{t(body)}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

function FinanceTeam() {
  const { t } = useI18n();
  const team = ["collections", "payments", "compliance", "financing", "procurement"] as const;
  return (
    <section aria-labelledby="landing-team" className="bg-background py-20 text-ink sm:py-28">
      <div className={WRAP}>
        <SectionHead id="landing-team" title={t("landing.team.title")} body={t("landing.team.body")} />
        <ul className="mt-12 max-w-4xl space-y-4">
          {team.map((a) => (
            <li key={a} className="grid items-start gap-2 sm:grid-cols-[11rem_1fr] sm:gap-6">
              <h3 className="pt-3 text-base font-bold">{t(`landing.team.${a}` as Key)}</h3>
              <p className="rounded-3xl rounded-tl-md bg-card px-5 py-4 text-lg leading-snug shadow-[0_1px_0_rgba(11,42,48,0.06)] ring-1 ring-border">
                {t(`landing.team.${a}Says` as Key)}
              </p>
            </li>
          ))}
        </ul>

        <div className="mt-20 border-t border-border pt-10">
          <h2 className="text-xl font-bold tracking-tight">{t("landing.partners.title")}</h2>
          <dl className="mt-6 grid max-w-4xl gap-8 sm:grid-cols-2">
            {(
              [
                ["landing.partners.nicosia", "landing.partners.nicosiaBody"],
                ["landing.partners.jcc", "landing.partners.jccBody"],
              ] as [Key, Key][]
            ).map(([name, body]) => (
              <div key={name}>
                <dt className="text-2xl font-[760] tracking-tight">{t(name)}</dt>
                <dd className="mt-1.5 leading-relaxed text-muted-foreground">{t(body)}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </section>
  );
}

function Trust() {
  const { t } = useI18n();
  const points: [LucideIcon, Key, Key][] = [
    [ShieldCheck, "landing.trust.approve.title", "landing.trust.approve.body"],
    [ScrollText, "landing.trust.audit.title", "landing.trust.audit.body"],
    [KeyRound, "landing.trust.consent.title", "landing.trust.consent.body"],
  ];
  return (
    <section aria-labelledby="landing-trust" className="bg-ink py-20 text-white sm:py-28">
      <div className={cn(WRAP, "grid gap-12 lg:grid-cols-12")}>
        <div className="lg:col-span-6">
          <NeedleMark className="h-10 w-16 text-sea" />
          <h2 id="landing-trust" className={cn("landing-display", "mt-6 max-w-[14ch] text-[clamp(2.4rem,1.2rem+3.4vw,4.4rem)]")}>
            {t("landing.trust.title")}
          </h2>
          <p className={cn("mt-6 max-w-lg text-lg leading-relaxed", MUTED_ON_INK)}>{t("landing.trust.body")}</p>
        </div>
        <ul className="space-y-8 lg:col-span-6 lg:pt-16">
          {points.map(([Icon, title, body]) => (
            <li key={title} className="flex gap-4">
              <Icon aria-hidden className="mt-1 size-6 shrink-0 text-sea" strokeWidth={1.8} />
              <div className="min-w-0">
                <h3 className="text-xl font-bold tracking-tight">{t(title)}</h3>
                <p className={cn("mt-1.5 leading-relaxed", MUTED_ON_INK)}>{t(body)}</p>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

function Household() {
  const { t } = useI18n();
  const finds: Key[] = ["landing.home.gym", "landing.home.twice", "landing.home.roundups", "landing.home.idle"];
  return (
    <section aria-labelledby="landing-home" className="bg-copper-soft py-20 text-ink sm:py-28">
      <div className={cn(WRAP, "grid gap-12 lg:grid-cols-12")}>
        <SectionHead id="landing-home" title={t("landing.home.title")} body={t("landing.home.body")} className="lg:col-span-5" />
        <ul className="space-y-3 lg:col-span-7 lg:pt-3">
          {finds.map((k) => (
            <li key={k} className="flex gap-3">
              <IngotMark className="mt-2 size-7" />
              <p className="min-w-0 flex-1 rounded-3xl rounded-tl-md bg-card px-5 py-4 text-lg leading-snug ring-1 ring-copper-deep/15">{t(k)}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

const CHOICES: { value: AccountType; label: Key; note: Key; icon: LucideIcon }[] = [
  { value: "business", label: "connect.manage.business", note: "connect.manage.businessNote", icon: Briefcase },
  { value: "personal", label: "connect.manage.personal", note: "connect.manage.personalNote", icon: Wallet },
  { value: "both", label: "connect.manage.both", note: "connect.manage.bothNote", icon: Layers },
];

function Start({ c }: { c: Connect }) {
  const { t } = useI18n();
  return (
    <section aria-labelledby="landing-start" className="relative overflow-hidden bg-ink py-20 text-white sm:py-28">
      <div className={WRAP}>
        <NeedleMark className="h-10 w-16 text-sea" />
        <h2 id="landing-start" className={cn("landing-display", "mt-6 text-[clamp(2.4rem,1.2rem+3.4vw,4.4rem)]")}>
          {t("landing.start.title")}
        </h2>
        <p className={cn("mt-5 max-w-xl text-lg leading-relaxed", MUTED_ON_INK)}>{t("landing.start.body")}</p>

        <fieldset className="mt-10 min-w-0 max-w-4xl" disabled={c.busy}>
          <legend className="text-sm font-semibold">{t("connect.manage.title")}</legend>
          <div className="mt-3 grid gap-2 sm:grid-cols-3">
            {CHOICES.map(({ value, label, note, icon: Icon }) => {
              const on = value === c.choice;
              return (
                <label
                  key={value}
                  className={cn(
                    "flex min-w-0 cursor-pointer items-start gap-3 rounded-2xl border p-4 transition-colors",
                    "has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-sea",
                    on ? "border-sea bg-white/8" : "border-white/20 hover:bg-white/5",
                  )}
                >
                  <input
                    type="radio"
                    name="landing-account-type"
                    value={value}
                    checked={on}
                    onChange={() => c.setChoice(value)}
                    className="sr-only"
                  />
                  <Icon aria-hidden className={cn("mt-0.5 size-5 shrink-0", on ? "text-sea" : MUTED_ON_INK)} strokeWidth={1.8} />
                  <span className="min-w-0">
                    <span className="block font-semibold break-words">{t(label)}</span>
                    <span className={cn("block text-sm break-words", MUTED_ON_INK)}>{t(note)}</span>
                  </span>
                </label>
              );
            })}
          </div>
        </fieldset>

        <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
          <button type="button" onClick={c.connect} disabled={c.busy} className={cn(PRIMARY_DARK, "min-h-14 px-8 py-3 text-lg")}>
            {c.busy ? t("connect.connecting") : t("landing.start.connect")}
          </button>
          <button type="button" onClick={c.connect} disabled={c.busy} className={cn(GHOST_DARK, "h-14 px-7 text-lg")}>
            {t("landing.cta.demo")}
          </button>
          <Link
            href={c.importHref}
            className={cn("inline-flex h-14 items-center justify-center gap-2 rounded-full px-5 text-lg font-semibold text-white hover:bg-white/10", FOCUS_DARK)}
          >
            <Upload aria-hidden className="size-5" />
            {t("landing.cta.upload")}
          </Link>
        </div>
        {c.failed && (
          <p role="alert" className="mt-3 text-sm font-medium text-[#ff8f86]">
            {t("connect.failed")}
          </p>
        )}
        <p className={cn("mt-5 max-w-2xl text-sm leading-relaxed", MUTED_ON_INK)}>{t("connect.consentNote")}</p>
      </div>
    </section>
  );
}

function Footer() {
  const { t } = useI18n();
  return (
    <footer className="border-t border-white/10 bg-ink py-10 text-white">
      <div className={cn(WRAP, "flex flex-col gap-6 sm:flex-row sm:items-start sm:justify-between")}>
        <Logo tone="dark" />
        <div className={cn("max-w-xl space-y-1.5 text-sm leading-relaxed sm:text-right", MUTED_ON_INK)}>
          <p>{t("landing.disclaimer")}</p>
          <p>{t("landing.footer.notOfficial")}</p>
          <p>{t("landing.footer.licence")}</p>
        </div>
      </div>
    </footer>
  );
}

/** The public front page, before a bank is connected. Once connected, "/" shows the CFO briefing. */
export function Landing() {
  const c = useConnect();
  return (
    <div className="flex min-h-dvh flex-col bg-ink">
      <TopBar c={c} />
      <main className="flex-1">
        <Hero c={c} />
        <HowItWorks />
        <BuiltOnBoc />
        <RunsOnJinius />
        <FinanceTeam />
        <Trust />
        <Household />
        <Start c={c} />
      </main>
      <Footer />
    </div>
  );
}
