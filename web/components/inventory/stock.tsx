"use client";

import { Plus } from "lucide-react";
import { type FormEvent, useState } from "react";

import { input, useMoney } from "@/components/personal/ui";
import { ShowMore } from "@/components/ui/show-more";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { type InventoryResponse, type Level, type StockItem, inventoryApi, tr } from "@/lib/inventory-api";

import { Details, Fact, StatusBadge, bigBtn } from "./parts";

type Changed = () => Promise<void> | void;
const LEVEL: Record<StockItem["status"], Level> = { reorder: "now", low: "soon", ok: "ok" };
const RANK: Record<Level, number> = { ok: 0, soon: 1, now: 2 };

export function StockPanel({ data, onChanged }: { data: InventoryResponse; onChanged: Changed }) {
  const { t } = useI18n();
  const money = useMoney();
  const [adding, setAdding] = useState(false);
  const items = [...data.stock].sort((a, b) => RANK[LEVEL[b.status]] - RANK[LEVEL[a.status]] || (a.days_cover ?? 0) - (b.days_cover ?? 0));
  return (
    <section aria-labelledby="inv-st-title" className="min-w-0">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="min-w-0">
          <h2 id="inv-st-title" className="text-lg font-semibold text-ink">
            {t("inv.st.title")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t("inv.st.subtitle", { count: data.totals.stock_items, value: money(data.totals.stock_value_cents) })}
          </p>
        </div>
        {!adding && (
          <button type="button" className={bigBtn.secondary} onClick={() => setAdding(true)}>
            <Plus aria-hidden className="size-4" />
            {t("inv.st.add")}
          </button>
        )}
      </div>
      {adding && (
        <StockForm
          onCancel={() => setAdding(false)}
          onSaved={async () => {
            setAdding(false);
            await onChanged();
          }}
        />
      )}
      <ShowMore
        items={items}
        pageSize={4}
        getKey={(s) => s.id}
        className="mt-4 flex flex-col gap-3"
        label={t("inv.st.title")}
        render={(s) => <StockRow item={s} onChanged={onChanged} />}
      />
    </section>
  );
}

function StockRow({ item, onChanged }: { item: StockItem; onChanged: Changed }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const [level, setLevel] = useState(String(item.level));
  const [busy, setBusy] = useState(false);
  const unit = lang === "el" ? item.unit_el : item.unit;
  const next = item.next_delivery ? t("inv.st.lineNext", { date: formatDate(item.next_delivery, locale) }) : t("inv.st.lineNoNext");
  const days = item.days_cover == null ? "?" : Math.floor(item.days_cover).toLocaleString(locale);
  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await inventoryApi.editStock(item.id, { level: Number(level.replace(",", ".")) });
      await onChanged();
    } finally {
      setBusy(false);
    }
  };
  return (
    <li className="min-w-0 rounded-2xl border border-border bg-card p-4 sm:p-5">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <StatusBadge level={LEVEL[item.status]} />
        <h3 className="min-w-0 flex-1 text-base font-semibold break-words text-ink sm:text-lg">{tr(item.name, item.name_el, lang)}</h3>
        <span className="text-sm font-semibold text-ink tabular-nums">
          {t("inv.st.level", { level: item.level.toLocaleString(locale), unit })}
        </span>
      </div>
      <p className="mt-2 text-base text-ink">{t("inv.st.line", { days, next })}</p>
      <Details summary={t("inv.details")} className="mt-2">
        <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Fact label={t("inv.form.usage")}>
            {t("inv.st.usage", { perDay: item.usage_per_day.toLocaleString(locale) })}. {tr(item.usage_basis, item.usage_basis_el, lang)}
          </Fact>
          <Fact label={t("inv.st.reorderPoint", { qty: "" }).trim()}>{item.reorder_point.toLocaleString(locale)}</Fact>
          {item.supplier && <Fact label={t("inv.form.supplier")}>{item.supplier}</Fact>}
          <Fact label={t("inv.form.unitPrice")}>{money(item.unit_price_cents, { precise: true })}</Fact>
        </dl>
        <form onSubmit={save} className="mt-4 flex flex-wrap items-end gap-2">
          <label className="flex flex-col gap-1 text-sm font-medium text-ink">
            {t("inv.form.level")}
            <input value={level} onChange={(e) => setLevel(e.target.value)} inputMode="decimal" className={`${input} w-32`} />
          </label>
          <button type="submit" className={bigBtn.secondary} disabled={busy}>
            {t("inv.st.save")}
          </button>
        </form>
      </Details>
    </li>
  );
}

function StockForm({ onSaved, onCancel }: { onSaved: () => Promise<void>; onCancel: () => void }) {
  const { t } = useI18n();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const s = (k: string) => String(f.get(k) ?? "").trim().replace(",", ".");
    setBusy(true);
    setError("");
    try {
      await inventoryApi.addStock({
        name: s("name"),
        unit: s("unit") || "unit",
        level: Number(s("level") || "0"),
        unit_price_cents: Math.round(Number(s("price") || "0") * 100),
        usage_per_day: s("usage") ? Number(s("usage")) : null,
        supplier: s("supplier") || null,
        lead_days: Number(s("lead") || "2"),
      });
      await onSaved();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const field = (label: string, el: React.ReactNode) => (
    <label className="flex min-w-0 flex-col gap-1 text-sm font-medium text-ink">
      {label}
      {el}
    </label>
  );
  return (
    <form onSubmit={submit} className="mt-4 grid grid-cols-1 gap-3 rounded-xl bg-limestone p-4 sm:grid-cols-2">
      {field(t("inv.form.name"), <input name="name" required className={input} />)}
      {field(t("inv.form.unit"), <input name="unit" placeholder="kg" className={input} />)}
      {field(t("inv.form.level"), <input name="level" inputMode="decimal" required className={input} />)}
      {field(t("inv.form.unitPrice"), <input name="price" inputMode="decimal" required className={input} />)}
      {field(t("inv.form.usage"), <input name="usage" inputMode="decimal" className={input} />)}
      {field(t("inv.form.supplier"), <input name="supplier" className={input} />)}
      {field(t("inv.form.lead"), <input name="lead" type="number" min={0} max={90} defaultValue={2} className={input} />)}
      {error && (
        <p role="alert" className="text-sm text-shortfall sm:col-span-2">
          {t("inv.form.error", { reason: error })}
        </p>
      )}
      <div className="flex flex-wrap gap-2 sm:col-span-2">
        <button type="submit" className={bigBtn.primary} disabled={busy}>
          {t("inv.form.add")}
        </button>
        <button type="button" className={bigBtn.secondary} onClick={onCancel}>
          {t("inv.form.cancel")}
        </button>
      </div>
    </form>
  );
}
