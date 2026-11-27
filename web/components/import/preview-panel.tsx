"use client";

import { AlertTriangle } from "lucide-react";
import { useId, useState } from "react";

import { btn, Panel } from "@/components/personal/ui";
import { parseEuros } from "@/lib/afford-api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { AccountKind, CommitOptions, ImportPreview, Mapping, MappingField } from "@/lib/import-api";
import type { Messages } from "@/lib/messages/en";
import { cn } from "@/lib/utils";

const FIELDS: MappingField[] = ["date", "description", "amount", "debit", "credit", "balance"];
const KINDS: AccountKind[] = ["current", "savings", "card"];
const field = "mt-1 block min-h-11 w-full min-w-0 rounded-lg border border-border bg-background px-3 text-sm text-ink focus-visible:outline-2 focus-visible:outline-verdigris";

/** Parses "2.450,00", "-120" or "1,234.56" into cents (null when empty, NaN when invalid). */
function parseBalance(text: string): number | null {
  const s = text.trim();
  if (!s) return null;
  const negative = s.startsWith("-");
  const cents = parseEuros(negative ? s.slice(1) : s);
  return negative ? -cents : cents;
}

export function PreviewPanel({
  preview,
  busy,
  onRemap,
  onCommit,
  onCancel,
}: {
  preview: ImportPreview;
  busy: boolean;
  onRemap: (mapping: Mapping) => void;
  onCommit: (opts: CommitOptions) => void;
  onCancel: () => void;
}) {
  const { t, lang, locale } = useI18n();
  const id = useId();
  const [mapping, setMapping] = useState<Mapping>(preview.mapping);
  const [name, setName] = useState("");
  const [kind, setKind] = useState<AccountKind>(preview.account.kind);
  const [balance, setBalance] = useState("");
  const [balanceError, setBalanceError] = useState(false);
  const needsBalance = preview.account.balance_from === "sum";
  const hasBalanceColumn = preview.rows.some((r) => r.balance_cents !== null);
  const changed = FIELDS.some((f) => (mapping[f] ?? null) !== (preview.mapping[f] ?? null));
  const catLabel = (key: string) => {
    const k = `import.cat.${key}` as keyof Messages;
    const label = t(k);
    return label === k ? key : label;
  };

  const submit = () => {
    const cents = needsBalance ? parseBalance(balance) : null;
    if (cents !== null && Number.isNaN(cents)) {
      setBalanceError(true);
      return;
    }
    setBalanceError(false);
    onCommit({ mapping: preview.format === "csv" ? mapping : undefined, accountName: name.trim() || undefined, accountKind: kind, balanceCents: cents });
  };

  return (
    <Panel
      title={t("import.preview.title")}
      subtitle={`${preview.file_name} · ${t("import.preview.summary", {
        rows: preview.row_count.toLocaleString(locale),
        from: formatDate(preview.date_from, locale, "long"),
        to: formatDate(preview.date_to, locale, "long"),
      })}${preview.skipped ? ` · ${t("import.preview.skipped", { n: preview.skipped })}` : ""}`}
    >
      {preview.warnings.length > 0 && (
        <div role="status" className="mb-5 rounded-xl border border-copper/50 bg-copper-soft p-4 text-sm text-ink">
          <p className="flex items-center gap-2 font-semibold">
            <AlertTriangle aria-hidden className="size-4 shrink-0" />
            {t("import.warn.title")}
          </p>
          <ul className="mt-1.5 list-disc space-y-1 pl-5">
            {preview.warnings.map((w) => (
              <li key={w.code}>{lang === "el" ? w.el : w.en}</li>
            ))}
          </ul>
        </div>
      )}

      <dl className="mb-5 flex flex-wrap gap-x-6 gap-y-1 text-sm">
        <div className="flex gap-1.5">
          <dt className="text-muted-foreground">{t("import.preview.format")}</dt>
          <dd className="font-medium text-ink uppercase">{preview.format}</dd>
        </div>
        <div className="flex gap-1.5">
          <dt className="text-muted-foreground">{t("import.preview.dateFormat")}</dt>
          <dd className="font-medium text-ink">{preview.date_format}</dd>
        </div>
        <div className="flex gap-1.5">
          <dt className="text-muted-foreground">{t("import.preview.decimal")}</dt>
          <dd className="font-medium text-ink">{t(`import.preview.decimal.${preview.decimal}`)}</dd>
        </div>
      </dl>

      {preview.format === "csv" && (
        <fieldset className="mb-6">
          <legend className="text-sm font-semibold text-ink">{t("import.map.title")}</legend>
          <p className="mt-0.5 text-sm text-muted-foreground">{t("import.map.hint")}</p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {FIELDS.map((f) => (
              <label key={f} className="min-w-0 text-sm font-medium text-ink">
                {t(`import.map.${f}`)}
                <select
                  className={field}
                  value={mapping[f] ?? ""}
                  onChange={(e) => setMapping((m) => ({ ...m, [f]: e.target.value || null }))}
                >
                  <option value="">{t("import.map.none")}</option>
                  {preview.headers.filter(Boolean).map((h) => (
                    <option key={h} value={h}>
                      {h}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          {changed && (
            <button type="button" className={cn(btn.secondary, "mt-3")} disabled={busy} onClick={() => onRemap(mapping)}>
              {t("import.map.apply")}
            </button>
          )}
        </fieldset>
      )}

      <h3 className="text-sm font-semibold text-ink">{t("import.preview.first", { n: preview.rows.length })}</h3>
      <div className="mt-2 max-h-96 overflow-auto rounded-xl border border-border" tabIndex={0} role="region" aria-labelledby={`${id}-cap`}>
        <table className="w-full text-sm sm:min-w-[36rem]">
          <caption id={`${id}-cap`} className="sr-only">
            {t("import.preview.first", { n: preview.rows.length })}
          </caption>
          <thead className="sticky top-0 bg-muted text-left text-xs text-muted-foreground">
            <tr>
              <th scope="col" className="px-3 py-2 font-medium">{t("import.preview.date")}</th>
              <th scope="col" className="px-3 py-2 font-medium">{t("import.preview.description")}</th>
              <th scope="col" className="hidden px-3 py-2 font-medium sm:table-cell">{t("import.preview.category")}</th>
              <th scope="col" className="px-3 py-2 text-right font-medium">{t("import.preview.amount")}</th>
              {hasBalanceColumn && <th scope="col" className="hidden px-3 py-2 text-right font-medium sm:table-cell">{t("import.preview.balance")}</th>}
            </tr>
          </thead>
          <tbody>
            {preview.rows.map((r, i) => (
              <tr key={i} className="border-t border-border">
                <td className="px-3 py-2 whitespace-nowrap text-muted-foreground">{formatDate(r.date, locale)}</td>
                <td className="max-w-[10rem] px-3 py-2 sm:max-w-[16rem]">
                  <span className="block truncate font-medium text-ink">{r.counterparty}</span>
                  {r.description !== r.counterparty && <span className="block truncate text-xs text-muted-foreground">{r.description}</span>}
                </td>
                <td className="hidden px-3 py-2 whitespace-nowrap text-muted-foreground sm:table-cell">{catLabel(r.category)}</td>
                <td className={cn("px-3 py-2 text-right whitespace-nowrap tabular-nums", r.amount_cents > 0 ? "text-verdigris-deep" : "text-ink")}>
                  {formatMoney(r.amount_cents, locale, { sign: true, precise: true })}
                </td>
                {hasBalanceColumn && (
                  <td className="hidden px-3 py-2 text-right whitespace-nowrap text-muted-foreground tabular-nums sm:table-cell">
                    {r.balance_cents === null ? "" : formatMoney(r.balance_cents, locale, { precise: true })}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <fieldset className="mt-6">
        <legend className="text-sm font-semibold text-ink">{t("import.account.title")}</legend>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <label className="min-w-0 text-sm font-medium text-ink">
            {t("import.account.name")}
            <input
              className={field}
              value={name}
              maxLength={60}
              placeholder={lang === "el" ? preview.account.name_el : preview.account.name}
              onChange={(e) => setName(e.target.value)}
            />
          </label>
          <label className="min-w-0 text-sm font-medium text-ink">
            {t("import.account.kind")}
            <select className={field} value={kind} onChange={(e) => setKind(e.target.value as AccountKind)}>
              {KINDS.map((k) => (
                <option key={k} value={k}>
                  {t(`import.account.kind.${k}`)}
                </option>
              ))}
            </select>
          </label>
        </div>
        {needsBalance ? (
          <label className="mt-3 block max-w-xs text-sm font-medium text-ink">
            {t("import.account.balance")}
            <input
              className={field}
              inputMode="decimal"
              value={balance}
              aria-invalid={balanceError}
              aria-describedby={`${id}-bal`}
              onChange={(e) => setBalance(e.target.value)}
            />
            <span id={`${id}-bal`} className={cn("mt-1 block text-xs font-normal", balanceError ? "text-shortfall" : "text-muted-foreground")}>
              {balanceError ? t("import.account.badBalance") : t("import.account.balanceHint")}
            </span>
          </label>
        ) : (
          <p className="mt-3 text-sm text-muted-foreground">
            {t("import.account.balanceFromFile", { amount: formatMoney(preview.account.balance_cents, locale, { precise: true }) })}
          </p>
        )}
      </fieldset>

      <div className="mt-6 flex flex-wrap gap-2">
        <button type="button" className={btn.primary} disabled={busy || changed} onClick={submit}>
          {busy ? t("import.confirming") : t("import.confirm", { rows: preview.row_count.toLocaleString(locale) })}
        </button>
        <button type="button" className={btn.ghost} disabled={busy} onClick={onCancel}>
          {t("import.cancel")}
        </button>
      </div>
    </Panel>
  );
}
