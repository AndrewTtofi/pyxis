"use client";

import { Check, ChevronDown, CircleCheck, Landmark, Loader2, Mail, Send, UserPlus, Users } from "lucide-react";
import { useState } from "react";

import { GuideSteps, PackageList } from "@/components/b2c/ui";
import { CityPrepTips } from "@/components/city/city-prep";
import { LoadError } from "@/components/load-error";
import { btn, input, Panel } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { ShareBar } from "@/components/share/share-bar";
import { b2cApi, STAFF_PATH, type StaffOverview, type StaffPerson } from "@/lib/b2c-api";
import { MoreDetails } from "@/components/ui/decision";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

/** Staff get Pyxis free: the offer (one main button), the consent step (names + a phone or email
 * the owner types, nothing else), then each person's invitation and status. */
export function StaffView() {
  const { t, lang } = useI18n();
  const el = lang === "el";
  const { data, error, refresh } = useApi<StaffOverview>(STAFF_PATH);
  const [step, setStep] = useState<"idle" | "consent">("idle");
  const [busy, setBusy] = useState(false);

  if (error) return <LoadError error={error} onRetry={refresh} />;
  if (!data) return <Skeleton className="h-96" />;
  const c = data.counts;
  const left = data.people.filter((p) => p.status === "not_invited");

  const demo = async () => {
    setBusy(true);
    try {
      await b2cApi.demoJoins();
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
      <div className="min-w-0 space-y-6">
        {step === "consent" ? (
          <Consent
            data={data}
            people={left}
            onCancel={() => setStep("idle")}
            onDone={async () => {
              setStep("idle");
              await refresh();
            }}
          />
        ) : (
          left.length > 0 && (
            <section aria-labelledby="staff-offer" className="rounded-2xl border border-verdigris/40 bg-accent/40 p-5 sm:p-6" data-testid="staff-offer">
              <h2 id="staff-offer" className="flex items-center gap-2 text-xl font-semibold text-ink">
                <UserPlus aria-hidden className="size-6 text-verdigris-deep" />
                {c.invited === 0 ? (el ? data.offer_el : data.offer_en) : t("staff.invite.more")}
              </h2>
              <p className="mt-1 text-base text-ink/80">{data.payroll_paid ? t("staff.offer.paid") : t("staff.offer.unpaid")}</p>
              <h3 className="mt-4 text-base font-semibold text-ink">{t("staff.package.title")}</h3>
              <PackageList pkg={data.package} className="mt-2" />
              <div className="mt-5 flex flex-wrap gap-2">
                <button type="button" className={cn(btn.primary, "min-h-12 px-5 text-base")} onClick={() => setStep("consent")}>
                  <Check aria-hidden className="size-5" />
                  {t("staff.offer.yes")}
                </button>
              </div>
            </section>
          )
        )}

        {c.invited > 0 && (
          <Panel title={t("staff.list.title")} subtitle={t("staff.count", { atBoc: c.at_boc, total: c.total })}>
            <ul className="divide-y divide-border" data-testid="staff-list">
              {data.people.map((p) => (
                <PersonRow key={p.id} p={p} business={el ? data.business_el : data.business} />
              ))}
            </ul>
            {data.demo && c.joined < c.invited && (
              <button type="button" className={cn(btn.secondary, "mt-4")} disabled={busy} onClick={() => void demo()}>
                {busy ? <Loader2 aria-hidden className="size-4 animate-spin" /> : <Users aria-hidden className="size-4" />}
                {t("staff.demoJoins")}
              </button>
            )}
          </Panel>
        )}
      </div>

      <aside className="min-w-0 space-y-6">
        {/* Smart Nicosia: busy city days that need one more pair of hands. */}
        <CityPrepTips kinds={["staff"]} title={t("cityLife.prep.staffTitle")} testId="staff-city-tips" />
        {/* What the owner gets and the steps sit behind one disclosure, so the offer stays the one main thing. */}
        <MoreDetails summary={t("staff.owner.title")}>
          <div className="space-y-6">
            <Panel>
              <ul className="grid gap-2" data-testid="staff-owner-benefit">
                {(el ? data.owner_benefit.lines_el : data.owner_benefit.lines_en).map((line, i) => (
                  <li key={i} className="flex items-start gap-2 text-sm text-ink">
                    <CircleCheck aria-hidden className={cn("mt-0.5 size-4 shrink-0", i === 2 && !data.owner_benefit.fees_waived ? "text-muted-foreground" : "text-verdigris-deep")} />
                    {line}
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-sm text-muted-foreground">{el ? data.owner_benefit.label_el : data.owner_benefit.label_en}</p>
            </Panel>
            <Panel title={t("staff.steps")}>
              <GuideSteps steps={data.steps} />
            </Panel>
          </div>
        </MoreDetails>
      </aside>
    </div>
  );
}

function Consent({ data, people, onCancel, onDone }: { data: StaffOverview; people: StaffPerson[]; onCancel: () => void; onDone: () => Promise<void> }) {
  const { t, lang } = useI18n();
  const el = lang === "el";
  const [contacts, setContacts] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const send = async () => {
    const chosen = people.filter((p) => (contacts[p.id] ?? "").trim()).map((p) => ({ id: p.id, contact: contacts[p.id].trim() }));
    if (!chosen.length) return setError(t("staff.consent.none"));
    setBusy(true);
    setError("");
    try {
      await b2cApi.invite(chosen, lang);
      await onDone();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-labelledby="staff-consent" className="rounded-2xl border border-border bg-card p-5 sm:p-6" data-testid="staff-consent">
      <h2 id="staff-consent" className="text-xl font-semibold text-ink">
        {t("staff.consent.title")}
      </h2>
      <p className="mt-1 text-base text-ink/80">{t("staff.consent.help")}</p>
      <div className="mt-4 grid gap-3">
        {people.map((p) => (
          <label key={p.id} className="grid gap-1">
            <span className="text-sm font-medium text-ink">{t("staff.consent.contact", { name: p.name })}</span>
            <input
              className={cn(input, "min-h-12 text-base")}
              inputMode="email"
              autoComplete="off"
              value={contacts[p.id] ?? ""}
              onChange={(e) => setContacts({ ...contacts, [p.id]: e.target.value })}
              placeholder="+357 99 123456"
            />
          </label>
        ))}
      </div>
      <div className="mt-4 rounded-xl bg-limestone p-3 text-sm text-ink">
        <p className="font-semibold">{t("staff.consent.shared")}</p>
        <ul className="mt-1 list-disc pl-5">
          {(el ? data.shared_el : data.shared_en).map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ul>
        <p className="mt-1 text-muted-foreground">{el ? data.not_shared_el : data.not_shared_en}</p>
      </div>
      <div className="mt-5 flex flex-wrap gap-2">
        <button type="button" className={cn(btn.primary, "min-h-12 px-5 text-base")} disabled={busy} onClick={() => void send()}>
          {busy ? <Loader2 aria-hidden className="size-5 animate-spin" /> : <Send aria-hidden className="size-5" />}
          {t("staff.consent.send")}
        </button>
        <button type="button" className={cn(btn.ghost, "min-h-12")} onClick={onCancel}>
          {t("staff.offer.notNow")}
        </button>
      </div>
      {error && (
        <p role="alert" className="mt-3 text-sm text-shortfall">
          {error}
        </p>
      )}
    </section>
  );
}

const STATUS_TONE: Record<StaffPerson["status"], string> = {
  not_invited: "bg-muted text-muted-foreground",
  invited: "bg-limestone-deep text-ink",
  joined: "bg-accent text-verdigris-deep",
  account_opened: "bg-verdigris text-white",
};

function PersonRow({ p, business }: { p: StaffPerson; business: string }) {
  const { t, lang } = useI18n();
  const [open, setOpen] = useState(false);
  const text = lang === "el" ? p.text_el : p.text_en;
  return (
    <li className="py-3" data-testid={`staff-${p.id}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="text-base font-medium text-ink">{p.name}</p>
          {p.bank === "boc" && (
            <p className="flex items-center gap-1 text-xs text-muted-foreground">
              <Landmark aria-hidden className="size-3.5" />
              {p.payroll_switched ? t("staff.bank.switched") : t("staff.bank.boc")}
            </p>
          )}
        </div>
        <span className={cn("rounded-full px-2.5 py-1 text-xs font-semibold", STATUS_TONE[p.status])}>{t(`staff.status.${p.status}` as keyof Messages)}</span>
      </div>
      {text && p.status === "invited" && (
        <div className="mt-2">
          <button type="button" className={btn.link} aria-expanded={open} onClick={() => setOpen(!open)}>
            <Mail aria-hidden className="size-4" />
            {t("staff.send")}
            <ChevronDown aria-hidden className={cn("size-4 transition-transform", open && "rotate-180")} />
          </button>
          {open && (
            <div className="mt-2 rounded-xl bg-limestone p-3">
              <p className="text-sm break-words text-ink" data-testid={`staff-text-${p.id}`}>
                {text}
              </p>
              <ShareBar className="mt-2" text={text} subject={t("staff.subject", { business })} />
              <p className="mt-1 text-xs text-muted-foreground">{t("staff.sendHint")}</p>
            </div>
          )}
        </div>
      )}
    </li>
  );
}
