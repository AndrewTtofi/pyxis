import type { CashEvent, PlanRow } from "@/lib/cashflow-api";
import { formatDate, formatMoney } from "@/lib/format";
import type { Lang } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";

type T = (key: keyof Messages, vars?: Record<string, string | number>) => string;

const GENERIC = new Set(["card_sales", "cash_deposit", "payroll", "payroll_13th", "rent", "social_insurance", "drawings"]);

/** The engine writes labels in English; generic ones are re-worded, names stay as they are. */
export function eventLabel(e: CashEvent, t: T, lang: Lang): string {
  if (GENERIC.has(e.category)) return t(`cashflow.label.${e.category}` as keyof Messages);
  if (e.category === "vat") {
    const period = e.label.match(/\d{4}-Q\d/)?.[0] ?? "";
    return t("cashflow.label.vat", { period });
  }
  if (e.category === "financing" && e.origin === "plan") return t("cashflow.label.financing");
  if (lang === "el") {
    if (e.label === "JCC terminal fees") return t("cashflow.label.fees");
    return localiseRef(e.label, t).replace(" (chased)", "");
  }
  return e.label;
}

/** "Plátanos Café, invoice 0024" in the owner's language. */
export function localiseRef(label: string, t: T): string {
  return label.replace(", invoice ", `, ${t("cashflow.label.invoice")} `);
}

export function categoryLabel(cat: string, t: T): string {
  const key = `cashflow.cat.${cat}` as keyof Messages;
  const text = t(key);
  return text === key ? t("cashflow.cat.other") : text;
}

/** One sentence describing a plan row, from the owner's side. */
export function planRowText(row: PlanRow, t: T, locale: string): string {
  const date = row.on_date ? formatDate(row.on_date, locale) : "";
  const label = localiseRef(row.label, t);
  const amount = formatMoney(Math.abs(row.amount_cents), locale);
  if (row.source === "user") {
    if (row.kind === "one_off") {
      return t(row.amount_cents > 0 ? "cashflow.whatif.desc.in" : "cashflow.whatif.desc.out", { label, amount, date });
    }
    if (row.kind === "bill_date") return t("cashflow.whatif.desc.bill_date", { label, date });
    return t("cashflow.whatif.desc.collection", { label, date });
  }
  switch (row.kind) {
    case "collection":
    case "bill_date":
    case "bill_paid":
    case "vat_reserve":
    case "financing":
      return t(`cashflow.plan.desc.${row.kind}`, { label, amount, date });
    default:
      return label;
  }
}
