"use client";

import { useId, useState } from "react";

import { LoadError } from "@/components/load-error";
import { Section, Skeleton } from "@/components/section";
import { Panel, linkButton } from "@/components/settings/parts";
import { formatDateTime, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { saveProfile, ValidationFailed, type Profile, type ProfileInput } from "@/lib/settings-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const SECTORS = ["bakery", "cafe", "restaurant", "retail", "salon", "services", "other"] as const;
const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6] as const;
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const VAT = /^CY\d{8}[A-Z]$/;
const EUROS = /^(\d+|\d{1,3}([.,\s]\d{3})+)$/;
const MAX_BUFFER_EUROS = 1_000_000;

type Draft = Omit<ProfileInput, "cash_buffer_cents"> & { buffer: string };
type Field = keyof Draft;
type Errors = Partial<Record<Field, string>>;

function toDraft(p: Profile): Draft {
  const { cash_buffer_cents, ...rest } = p;
  return {
    name: rest.name,
    owner_name: rest.owner_name,
    sector: rest.sector,
    city: rest.city,
    vat_number: rest.vat_number,
    email: rest.email,
    language: rest.language,
    brief_enabled: rest.brief_enabled,
    brief_weekday: rest.brief_weekday,
    alert_shortfall: rest.alert_shortfall,
    alert_overdue: rest.alert_overdue,
    // PUT /profile replaces the whole profile: keep the account type chosen elsewhere.
    account_type: rest.account_type,
    buffer: String(Math.round(cash_buffer_cents / 100)),
  };
}

function parseEuros(text: string): number | null {
  const s = text.trim();
  if (s === "") return 0;
  if (!EUROS.test(s)) return null;
  const n = Number(s.replace(/[.,\s]/g, ""));
  return n <= MAX_BUFFER_EUROS ? n : null;
}

function toInput(d: Draft): ProfileInput {
  const { buffer, ...rest } = d;
  return {
    ...rest,
    name: rest.name.trim(),
    owner_name: rest.owner_name.trim(),
    city: rest.city.trim(),
    email: rest.email.trim().toLowerCase(),
    vat_number: rest.vat_number.replace(/\s/g, "").toUpperCase(),
    cash_buffer_cents: (parseEuros(buffer) ?? 0) * 100,
  };
}

function validate(d: Draft, t: (k: keyof Messages, v?: Record<string, string | number>) => string): Errors {
  const e: Errors = {};
  const need = (f: "name" | "city", max: number) => {
    const v = d[f].trim();
    if (!v) e[f] = t("prefs.error.required");
    else if (v.length > max) e[f] = t("prefs.error.tooLong", { max });
  };
  need("name", 200);
  need("city", 64);
  if (d.owner_name.trim().length > 120) e.owner_name = t("prefs.error.tooLong", { max: 120 });
  const email = d.email.trim();
  if (email && (!EMAIL.test(email) || email.length > 200)) e.email = t("prefs.error.email");
  const vat = d.vat_number.replace(/\s/g, "").toUpperCase();
  if (vat && !VAT.test(vat)) e.vat_number = t("prefs.error.vat");
  if (parseEuros(d.buffer) === null) e.buffer = t("prefs.error.buffer");
  return e;
}

const inputClass =
  "block h-11 w-full min-w-0 rounded-md border border-input bg-card px-3 text-base text-ink sm:text-sm " +
  "focus-visible:border-verdigris focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris " +
  "disabled:bg-muted disabled:text-muted-foreground aria-invalid:border-carob";

function FieldShell({
  id,
  label,
  hint,
  error,
  className,
  children,
}: {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={cn("min-w-0", className)}>
      <label htmlFor={id} className="block text-sm font-medium text-ink">
        {label}
      </label>
      <div className="mt-1.5">{children}</div>
      {hint && !error && (
        <p id={`${id}-hint`} className="mt-1.5 text-sm text-muted-foreground">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="mt-1.5 flex gap-1.5 text-sm font-medium text-carob-deep">
          <span aria-hidden className="mt-1.5 size-2 shrink-0 rounded-full bg-carob" />
          {error}
        </p>
      )}
    </div>
  );
}

function describedBy(id: string, hint: boolean, error?: string) {
  return error ? `${id}-error` : hint ? `${id}-hint` : undefined;
}

function Switch({
  id,
  label,
  hint,
  checked,
  onChange,
}: {
  id: string;
  label: string;
  hint?: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <div className="flex items-start justify-between gap-4 py-3">
      <div className="min-w-0">
        <label htmlFor={id} className="block cursor-pointer text-sm font-medium text-ink">
          {label}
        </label>
        {hint && (
          <p id={`${id}-hint`} className="mt-0.5 text-sm text-muted-foreground">
            {hint}
          </p>
        )}
      </div>
      <input
        id={id}
        type="checkbox"
        role="switch"
        checked={checked}
        aria-checked={checked}
        aria-describedby={hint ? `${id}-hint` : undefined}
        onChange={(e) => onChange(e.target.checked)}
        className={cn(
          "relative h-8 w-12 shrink-0 cursor-pointer appearance-none rounded-full",
          "before:absolute before:inset-x-0 before:top-1 before:h-6 before:rounded-full before:bg-[#7b8a99] before:transition-colors",
          "checked:before:bg-verdigris-deep",
          "after:absolute after:top-2 after:left-1 after:size-4 after:rounded-full after:bg-white after:shadow-sm after:transition-transform",
          "checked:after:translate-x-6",
          "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris",
        )}
      />
    </div>
  );
}

function Group({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <fieldset className="min-w-0 border-t border-border pt-5 first:border-t-0 first:pt-0">
      <legend className="float-left mb-4 w-full text-base font-semibold text-ink">{title}</legend>
      <div className="clear-left">{children}</div>
    </fieldset>
  );
}

export type ProfilePart = "business" | "prefs";

/** The profile, split in two short forms: the business details, and the safety cushion, language and alerts. */
export function ProfileForm({ part }: { part: ProfilePart }) {
  const { t } = useI18n();
  const { data, error, refresh } = useApi<Profile>("/profile");
  return (
    <Section
      title={t(part === "business" ? "prefs.profile.title" : "prefs.profile.prefsTitle")}
      subtitle={t(part === "business" ? "prefs.profile.subtitle" : "prefs.profile.prefsSubtitle")}
    >
      {error && !data && <LoadError error={error} onRetry={refresh} />}
      {!data && !error && <Skeleton className="h-[28rem]" />}
      {data && <ProfileFormInner key={data.updated_at ?? "default"} profile={data} part={part} />}
    </Section>
  );
}

function ProfileFormInner({ profile: initial, part }: { profile: Profile; part: ProfilePart }) {
  const { t, locale, lang, setLang } = useI18n();
  const uid = useId();
  const id = (f: string) => `${uid}-${f}`;
  const [saved, setSaved] = useState<Profile>(initial);
  const [draft, setDraft] = useState<Draft>(() => toDraft(initial));
  const [submitted, setSubmitted] = useState(false);
  const [serverErrors, setServerErrors] = useState<Errors>({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: "saved" | "error"; key: keyof Messages; vars?: Record<string, string> }>();

  const errors: Errors = { ...(submitted ? validate(draft, t) : {}), ...serverErrors };
  const dirty = JSON.stringify(toInput(draft)) !== JSON.stringify(toInput(toDraft(saved)));
  const bufferEuros = parseEuros(draft.buffer);

  function set<K extends Field>(field: K, value: Draft[K]) {
    setDraft((d) => ({ ...d, [field]: value }));
    setServerErrors(({ [field]: _drop, ...rest }) => rest); // eslint-disable-line @typescript-eslint/no-unused-vars
    setMessage(undefined);
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitted(true);
    const found = validate(draft, t);
    if (Object.keys(found).length) {
      setMessage({ kind: "error", key: "prefs.error.form" });
      const first = Object.keys(found)[0];
      document.getElementById(id(first))?.focus();
      return;
    }
    setBusy(true);
    setMessage(undefined);
    try {
      const next = await saveProfile(toInput(draft));
      setSaved(next);
      setDraft(toDraft(next));
      setSubmitted(false);
      setServerErrors({});
      setMessage({ kind: "saved", key: "prefs.saved" });
      if (next.language !== lang) setLang(next.language);
    } catch (err) {
      if (err instanceof ValidationFailed) {
        const mapped: Errors = {};
        for (const [f, msg] of Object.entries(err.fields)) {
          mapped[(f === "cash_buffer_cents" ? "buffer" : f) as Field] = msg;
        }
        setServerErrors(mapped);
        setMessage({ kind: "error", key: "prefs.error.form" });
      } else {
        setMessage({ kind: "error", key: "prefs.error.save", vars: { reason: (err as Error).message } });
      }
    } finally {
      setBusy(false);
    }
  }

  function discard() {
    setDraft(toDraft(saved));
    setSubmitted(false);
    setServerErrors({});
    setMessage(undefined);
  }

  const sectorOptions: string[] = SECTORS.includes(draft.sector as (typeof SECTORS)[number])
    ? [...SECTORS]
    : [draft.sector, ...SECTORS];

  const text = (
    field: "name" | "owner_name" | "city" | "vat_number" | "email",
    label: keyof Messages,
    opts: { hint?: keyof Messages; type?: string; autoComplete?: string; maxLength: number; className?: string },
  ) => (
    <FieldShell
      id={id(field)}
      label={t(label)}
      hint={opts.hint ? t(opts.hint) : undefined}
      error={errors[field]}
      className={opts.className}
    >
      <input
        id={id(field)}
        name={field}
        type={opts.type ?? "text"}
        autoComplete={opts.autoComplete}
        value={draft[field]}
        maxLength={opts.maxLength + 20}
        aria-invalid={errors[field] ? true : undefined}
        aria-describedby={describedBy(id(field), !!opts.hint, errors[field])}
        onChange={(e) => set(field, e.target.value)}
        className={inputClass}
      />
    </FieldShell>
  );

  return (
    <Panel className="p-0 sm:p-0">
      <form noValidate onSubmit={onSubmit}>
        <div className="space-y-6 p-4 sm:p-6">
          {!saved.saved && (
            <p className="rounded-md bg-accent px-3 py-2 text-sm text-ink">{t("prefs.notSavedYet")}</p>
          )}

          {part === "business" && (
          <Group title={t("prefs.profile.business")}>
            <div className="grid gap-4 sm:grid-cols-2">
              {text("name", "prefs.field.name", { autoComplete: "organization", maxLength: 200, className: "sm:col-span-2" })}
              {text("owner_name", "prefs.field.owner", { autoComplete: "name", maxLength: 120 })}
              <FieldShell id={id("sector")} label={t("prefs.field.sector")}>
                <select
                  id={id("sector")}
                  name="sector"
                  value={draft.sector}
                  onChange={(e) => set("sector", e.target.value)}
                  className={inputClass}
                >
                  {sectorOptions.map((s) => (
                    <option key={s} value={s}>
                      {SECTORS.includes(s as (typeof SECTORS)[number]) ? t(`prefs.sector.${s}` as keyof Messages) : s}
                    </option>
                  ))}
                </select>
              </FieldShell>
              {text("city", "prefs.field.city", { autoComplete: "address-level2", maxLength: 64 })}
              {text("vat_number", "prefs.field.vat", { hint: "prefs.field.vatHint", maxLength: 32 })}
              {text("email", "prefs.field.email", {
                type: "email",
                autoComplete: "email",
                maxLength: 200,
                className: "sm:col-span-2",
              })}
            </div>
          </Group>
          )}

          {part === "prefs" && (
          <>
          <Group title={t("prefs.profile.preferences")}>
            <div className="grid gap-5 sm:grid-cols-2">
              <fieldset className="min-w-0" aria-describedby={`${id("language")}-hint`}>
                <legend className="text-sm font-medium text-ink">{t("prefs.field.language")}</legend>
                <div className="mt-1.5 grid grid-cols-2 rounded-md border border-input bg-muted p-1">
                  {(["en", "el"] as const).map((l) => (
                    <label
                      key={l}
                      className={cn(
                        "flex min-h-11 cursor-pointer items-center justify-center rounded px-2 text-sm font-medium",
                        "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-1 has-[:focus-visible]:outline-verdigris",
                        draft.language === l ? "bg-card text-ink shadow-sm" : "text-muted-foreground hover:text-ink",
                      )}
                    >
                      <input
                        type="radio"
                        name="language"
                        value={l}
                        checked={draft.language === l}
                        onChange={() => set("language", l)}
                        className="sr-only"
                      />
                      <span lang={l}>{t(`prefs.lang.${l}`)}</span>
                    </label>
                  ))}
                </div>
                <p id={`${id("language")}-hint`} className="mt-1.5 text-sm text-muted-foreground">
                  {t("prefs.field.languageHint")}
                </p>
              </fieldset>

              <FieldShell
                id={id("buffer")}
                label={t("prefs.field.buffer")}
                hint={t("prefs.field.bufferHint")}
                error={errors.buffer}
              >
                <div className="relative">
                  <span aria-hidden className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-muted-foreground">
                    €
                  </span>
                  <input
                    id={id("buffer")}
                    name="buffer"
                    type="text"
                    inputMode="numeric"
                    autoComplete="off"
                    value={draft.buffer}
                    aria-invalid={errors.buffer ? true : undefined}
                    aria-describedby={describedBy(id("buffer"), true, errors.buffer)}
                    onChange={(e) => set("buffer", e.target.value)}
                    className={cn(inputClass, "pl-7 tabular-nums")}
                  />
                </div>
              </FieldShell>
              {bufferEuros !== null && bufferEuros > 0 && (
                <p className="text-sm text-verdigris-deep sm:col-start-2 sm:-mt-3">
                  {t("prefs.field.bufferPreview", { amount: formatMoney(bufferEuros * 100, locale) })}
                </p>
              )}
            </div>
          </Group>

          <Group title={t("prefs.profile.notifications")}>
            <div className="divide-y divide-border">
              <Switch
                id={id("brief")}
                label={t("prefs.field.brief")}
                hint={t("prefs.field.briefHint")}
                checked={draft.brief_enabled}
                onChange={(v) => set("brief_enabled", v)}
              />
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3">
                <label htmlFor={id("weekday")} className={cn("text-sm font-medium", draft.brief_enabled ? "text-ink" : "text-muted-foreground")}>
                  {t("prefs.field.weekday")}
                </label>
                <select
                  id={id("weekday")}
                  name="brief_weekday"
                  value={draft.brief_weekday}
                  disabled={!draft.brief_enabled}
                  onChange={(e) => set("brief_weekday", Number(e.target.value))}
                  className={cn(inputClass, "w-full sm:w-48")}
                >
                  {WEEKDAYS.map((d) => (
                    <option key={d} value={d}>
                      {t(`prefs.weekday.${d}` as keyof Messages)}
                    </option>
                  ))}
                </select>
              </div>
              <Switch
                id={id("alert-shortfall")}
                label={t("prefs.field.alertShortfall")}
                hint={t("prefs.field.alertShortfallHint")}
                checked={draft.alert_shortfall}
                onChange={(v) => set("alert_shortfall", v)}
              />
              <Switch
                id={id("alert-overdue")}
                label={t("prefs.field.alertOverdue")}
                hint={t("prefs.field.alertOverdueHint")}
                checked={draft.alert_overdue}
                onChange={(v) => set("alert_overdue", v)}
              />
            </div>
          </Group>
          </>
          )}
        </div>

        <div
          className={cn(
            "flex flex-wrap items-center justify-between gap-3 rounded-b-xl border-t border-border bg-card px-4 py-3 sm:px-6",
            dirty && "sticky bottom-0 z-10 shadow-[0_-4px_12px_-6px_rgba(15,42,68,0.15)]",
          )}
        >
          <p
            aria-live="polite"
            role="status"
            className={cn(
              "min-w-0 flex-1 basis-56 text-sm",
              message?.kind === "saved" && "font-medium text-verdigris-deep",
              message?.kind === "error" && "font-medium text-carob-deep",
              !message && "text-muted-foreground",
            )}
          >
            {(message && t(message.key, message.vars)) ??
              (dirty
                ? t("prefs.unsaved")
                : saved.saved && saved.updated_at
                  ? t("prefs.lastSaved", { when: formatDateTime(saved.updated_at, locale) })
                  : "")}
          </p>
          <div className="flex flex-wrap gap-2">
            {dirty && (
              <button
                type="button"
                onClick={discard}
                disabled={busy}
                className={cn(linkButton, "border border-border bg-card text-ink hover:bg-muted")}
              >
                {t("prefs.discard")}
              </button>
            )}
            <button
              type="submit"
              disabled={busy || (!dirty && saved.saved)}
              className={cn(linkButton, "bg-verdigris-deep text-white hover:bg-verdigris")}
            >
              {busy ? t("prefs.saving") : t("prefs.save")}
            </button>
          </div>
        </div>
      </form>
    </Panel>
  );
}
