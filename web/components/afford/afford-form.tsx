"use client";

import { useId, useState } from "react";

import { Button } from "@/components/ui/button";
import { type AffordQuery, addDays, dayOfMonthAhead, parseEuros, parseQuestion } from "@/lib/afford-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export type Draft = {
  label: string;
  amount: string; // as typed, e.g. "6,500"
  mode: "once" | "monthly";
  count: number;
  date: string;
};

const field =
  "mt-1 block min-h-11 w-full min-w-0 rounded-lg border border-border bg-card px-3 text-base text-ink focus-visible:outline-2 focus-visible:outline-verdigris sm:text-sm";
const labelCls = "block text-sm font-medium text-ink";

export function draftFromQuery(q: AffordQuery, locale: string): Draft {
  return {
    label: q.label,
    amount: new Intl.NumberFormat(locale, { maximumFractionDigits: 2, useGrouping: false }).format(q.amount_cents / 100),
    mode: q.instalments > 1 ? "monthly" : "once",
    count: q.instalments > 1 ? q.instalments : 3,
    date: q.start_date,
  };
}

/** The three demo suggestions, dated relative to today. */
export function suggestions(today: string, t: ReturnType<typeof useI18n>["t"]): { text: (locale: string) => string; query: AffordQuery }[] {
  const oven = dayOfMonthAhead(today, 2, 15);
  const assistant = dayOfMonthAhead(today, 1, 1);
  const bonus = dayOfMonthAhead(today, 1, 20);
  return [
    {
      query: { label: t("afford.suggest.ovenLabel"), amount_cents: 650_000, start_date: oven, instalments: 1 },
      text: (l) => t("afford.suggest.oven", { amount: formatMoney(650_000, l), date: formatDate(oven, l) }),
    },
    {
      query: { label: t("afford.suggest.assistantLabel"), amount_cents: 360_000, start_date: assistant, instalments: 3 },
      text: (l) => t("afford.suggest.assistant", { amount: formatMoney(120_000, l) }),
    },
    {
      query: { label: t("afford.suggest.bonusLabel"), amount_cents: 200_000, start_date: bonus, instalments: 1 },
      text: (l) => t("afford.suggest.bonus", { amount: formatMoney(200_000, l), date: formatDate(bonus, l) }),
    },
  ];
}

export function AffordForm({
  today,
  draft,
  onDraft,
  onCheck,
  busy,
}: {
  today: string;
  draft: Draft;
  onDraft: (d: Draft) => void;
  onCheck: (q: AffordQuery) => void;
  busy: boolean;
}) {
  const { t, locale } = useI18n();
  const id = useId();
  const [question, setQuestion] = useState("");
  const [askNote, setAskNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [errors, setErrors] = useState<Partial<Record<"label" | "amount" | "date", string>>>({});
  const last = addDays(today, 89);

  function validate(d: Draft): AffordQuery | null {
    const cents = parseEuros(d.amount);
    const next: typeof errors = {};
    if (!d.label.trim()) next.label = t("afford.form.badLabel");
    if (!Number.isFinite(cents) || cents <= 0) next.amount = t("afford.form.badAmount");
    if (!d.date || d.date < today || d.date > last) {
      next.date = t("afford.form.badDate", { from: formatDate(today, locale), to: formatDate(last, locale) });
    }
    setErrors(next);
    if (Object.keys(next).length) return null;
    return {
      label: d.label.trim(),
      amount_cents: cents,
      start_date: d.date,
      instalments: d.mode === "monthly" ? d.count : 1,
    };
  }

  function ask(e: React.FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    const { query, found } = parseQuestion(question, today);
    const next: Draft = {
      label: query.label ?? draft.label,
      amount:
        query.amount_cents !== undefined
          ? new Intl.NumberFormat(locale, { maximumFractionDigits: 2, useGrouping: false }).format(query.amount_cents / 100)
          : draft.amount,
      mode: query.instalments && query.instalments > 1 ? "monthly" : query.instalments === 1 || found.includes("amount") ? "once" : draft.mode,
      count: query.instalments && query.instalments > 1 ? query.instalments : draft.count,
      date: query.start_date ?? draft.date,
    };
    if (!found.includes("label") && found.includes("amount")) next.label = draft.label || t("afford.form.whatPlaceholder");
    onDraft(next);
    if (!found.includes("amount")) {
      setAskNote({ ok: false, text: t("afford.ask.noAmount") });
      return;
    }
    setAskNote({ ok: true, text: t("afford.ask.filled") });
    const q = validate(next);
    if (q) onCheck(q);
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const q = validate(draft);
    if (q) onCheck(q);
  }

  const cents = parseEuros(draft.amount);
  const each = draft.mode === "monthly" && Number.isFinite(cents) && cents > 0 ? Math.floor(cents / draft.count) : null;

  return (
    <div className="min-w-0 space-y-6">
      <form onSubmit={ask} className="rounded-lg border border-border bg-card p-4 sm:p-5">
        <label htmlFor={`${id}-q`} className="text-base font-semibold text-ink">
          {t("afford.ask.label")}
        </label>
        <div className="mt-2 flex flex-wrap gap-2">
          <input
            id={`${id}-q`}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={t("afford.ask.placeholder")}
            className={cn(field, "mt-0 flex-1 basis-48")}
            autoComplete="off"
            aria-describedby={askNote ? `${id}-qnote` : undefined}
          />
          <Button type="submit" size="lg" className="min-h-11 bg-verdigris-deep px-4 text-white hover:bg-ink" disabled={busy}>
            {t("afford.ask.submit")}
          </Button>
        </div>
        {askNote && (
          <p
            id={`${id}-qnote`}
            role={askNote.ok ? "status" : "alert"}
            className={cn("mt-2 text-sm", askNote.ok ? "text-muted-foreground" : "text-carob-deep")}
          >
            {askNote.text}
          </p>
        )}
      </form>

      <form onSubmit={submit} noValidate className="rounded-lg border border-border bg-card p-4 sm:p-5" aria-labelledby={`${id}-ft`}>
        <h2 id={`${id}-ft`} className="text-base font-semibold text-ink">
          {t("afford.form.title")}
        </h2>
        <div className="mt-3 space-y-4">
          <div>
            <label htmlFor={`${id}-label`} className={labelCls}>
              {t("afford.form.what")}
            </label>
            <input
              id={`${id}-label`}
              value={draft.label}
              maxLength={120}
              onChange={(e) => onDraft({ ...draft, label: e.target.value })}
              placeholder={t("afford.form.whatPlaceholder")}
              className={field}
              aria-invalid={!!errors.label}
              aria-describedby={errors.label ? `${id}-label-err` : undefined}
            />
            <FieldError id={`${id}-label-err`} text={errors.label} />
          </div>
          <div>
            <label htmlFor={`${id}-amount`} className={labelCls}>
              {t("afford.form.amount")}
            </label>
            <input
              id={`${id}-amount`}
              value={draft.amount}
              inputMode="decimal"
              onChange={(e) => onDraft({ ...draft, amount: e.target.value })}
              placeholder="6500"
              className={field}
              aria-invalid={!!errors.amount}
              aria-describedby={errors.amount ? `${id}-amount-err` : undefined}
            />
            <FieldError id={`${id}-amount-err`} text={errors.amount} />
          </div>
          <fieldset>
            <legend className={labelCls}>{t("afford.form.how")}</legend>
            <div className="mt-1 grid grid-cols-2 gap-1 rounded-lg bg-muted p-1">
              {(["once", "monthly"] as const).map((m) => (
                <label
                  key={m}
                  className={cn(
                    "flex min-h-11 cursor-pointer items-center justify-center rounded-md px-2 text-center text-sm font-medium has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-verdigris",
                    draft.mode === m ? "bg-card text-ink shadow-sm" : "text-muted-foreground hover:text-ink",
                  )}
                >
                  <input
                    type="radio"
                    name={`${id}-mode`}
                    value={m}
                    checked={draft.mode === m}
                    onChange={() => onDraft({ ...draft, mode: m })}
                    className="sr-only"
                  />
                  {t(m === "once" ? "afford.form.once" : "afford.form.monthly")}
                </label>
              ))}
            </div>
          </fieldset>
          <div className="flex flex-wrap gap-3">
            {draft.mode === "monthly" && (
              <div className="w-28 shrink-0">
                <label htmlFor={`${id}-count`} className={labelCls}>
                  {t("afford.form.count")}
                </label>
                <select
                  id={`${id}-count`}
                  value={draft.count}
                  onChange={(e) => onDraft({ ...draft, count: Number(e.target.value) })}
                  className={field}
                >
                  {Array.from({ length: 11 }, (_, i) => i + 2).map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </select>
              </div>
            )}
            <div className="min-w-40 flex-1">
              <label htmlFor={`${id}-date`} className={labelCls}>
                {t(draft.mode === "monthly" ? "afford.form.firstDate" : "afford.form.date")}
              </label>
              <input
                id={`${id}-date`}
                type="date"
                value={draft.date}
                min={today}
                max={last}
                onChange={(e) => onDraft({ ...draft, date: e.target.value })}
                className={field}
                aria-invalid={!!errors.date}
                aria-describedby={errors.date ? `${id}-date-err` : undefined}
              />
            </div>
          </div>
          <FieldError id={`${id}-date-err`} text={errors.date} />
          {each !== null && (
            <p className="text-sm text-muted-foreground">
              {t("afford.form.each", { n: draft.count, amount: formatMoney(each, locale, { precise: each % 100 !== 0 }) })}
            </p>
          )}
          <Button
            type="submit"
            size="lg"
            disabled={busy}
            className="min-h-11 w-full bg-verdigris-deep text-base text-white hover:bg-ink"
          >
            {busy ? t("afford.form.checking") : t("afford.form.submit")}
          </Button>
        </div>
      </form>
    </div>
  );
}

function FieldError({ id, text }: { id: string; text?: string }) {
  if (!text) return null;
  return (
    <p id={id} className="mt-1 text-sm text-carob-deep">
      {text}
    </p>
  );
}

export function Suggestions({ today, onPick, busy }: { today: string; onPick: (q: AffordQuery) => void; busy: boolean }) {
  const { t, locale } = useI18n();
  const id = useId();
  return (
    <section aria-labelledby={id}>
      <h2 id={id} className="text-sm font-medium text-muted-foreground">
        {t("afford.suggest.title")}
      </h2>
      <ul className="mt-2 flex flex-col gap-2">
        {suggestions(today, t).map((s) => (
          <li key={s.query.label}>
            <button
              type="button"
              disabled={busy}
              onClick={() => onPick(s.query)}
              className="w-full rounded-lg border border-border bg-card px-3 py-2.5 text-left text-sm font-medium text-ink transition-colors hover:border-verdigris hover:bg-verdigris/5 focus-visible:outline-2 focus-visible:outline-verdigris disabled:opacity-60"
            >
              {s.text(locale)}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
