"use client";

import { Pencil, Plus, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";

import { input, useMoney } from "@/components/personal/ui";
import { ShowMore } from "@/components/ui/show-more";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { type Asset, type AssetInput, type Condition, type InventoryResponse, type Level, type NeedsResponse, inventoryApi, tr } from "@/lib/inventory-api";

import { Details, Fact, StatusBadge, bigBtn } from "./parts";

type Changed = () => Promise<void> | void;
const CONDITIONS: Condition[] = ["new", "good", "fair", "worn", "poor"];
const RANK: Record<Level, number> = { ok: 0, soon: 1, now: 2 };

/** The worst open need for this item decides its word; no need means OK. */
function levelFor(asset: Asset, needs?: NeedsResponse): Level {
  const mine = (needs?.needs ?? []).filter((n) => n.item_id === asset.id);
  return mine.reduce<Level>((acc, n) => (RANK[n.level] > RANK[acc] ? n.level : acc), "ok");
}

export function EquipmentPanel({ data, needs, onChanged }: { data: InventoryResponse; needs?: NeedsResponse; onChanged: Changed }) {
  const { t } = useI18n();
  const money = useMoney();
  const [adding, setAdding] = useState(false);
  const order = [...data.assets].sort((a, b) => RANK[levelFor(b, needs)] - RANK[levelFor(a, needs)]);
  return (
    <section aria-labelledby="inv-eq-title" className="min-w-0">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="min-w-0">
          <h2 id="inv-eq-title" className="text-lg font-semibold text-ink">
            {t("inv.eq.title")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t("inv.eq.subtitle", { count: data.totals.assets, value: money(data.totals.book_value_cents) })}
          </p>
        </div>
        {!adding && (
          <button type="button" className={bigBtn.secondary} onClick={() => setAdding(true)}>
            <Plus aria-hidden className="size-4" />
            {t("inv.eq.add")}
          </button>
        )}
      </div>
      {adding && (
        <AssetForm
          onCancel={() => setAdding(false)}
          onSave={async (body) => {
            await inventoryApi.addAsset(body);
            setAdding(false);
            await onChanged();
          }}
        />
      )}
      <ShowMore
        items={order}
        pageSize={4}
        getKey={(a) => a.id}
        className="mt-4 flex flex-col gap-3"
        label={t("inv.eq.title")}
        render={(a) => <AssetRow asset={a} level={levelFor(a, needs)} onChanged={onChanged} />}
      />
    </section>
  );
}

function AssetRow({ asset, level, onChanged }: { asset: Asset; level: Level; onChanged: Changed }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const [editing, setEditing] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const age = Math.floor(asset.age_years).toLocaleString(locale);
  const line = asset.next_service
    ? t("inv.eq.line", { age, service: t("inv.eq.nextService", { date: formatDate(asset.next_service, locale) }) })
    : t("inv.eq.lineNoService", { age });
  const name = tr(asset.name, asset.name_el, lang);

  return (
    <li className="min-w-0 rounded-2xl border border-border bg-card p-4 sm:p-5">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <StatusBadge level={level} />
        <h3 className="min-w-0 flex-1 text-base font-semibold break-words text-ink sm:text-lg">{name}</h3>
      </div>
      <p className="mt-2 text-base text-ink">{line}</p>
      {asset.issue && <p className="mt-1 text-sm text-muted-foreground">{tr(asset.issue, asset.issue_el, lang)}</p>}

      <Details summary={t("inv.details")} className="mt-2">
        <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Fact label={t("inv.form.purchaseDate")}>
            {t("inv.eq.bought", { date: formatDate(asset.purchase_date, locale, "long"), price: money(asset.purchase_price_cents) })}
          </Fact>
          <Fact label={t("inv.eq.life")}>
            {asset.years_left > 0
              ? t("inv.eq.lifeLeft", { years: asset.years_left.toLocaleString(locale) })
              : t("inv.eq.lifeOver")}{" "}
            ({asset.life_used_pct}%)
          </Fact>
          <Fact label={t("inv.eq.condition")}>{t(`inv.eq.cond.${asset.condition}`)}</Fact>
          <Fact label={t("inv.form.nextService")}>
            {asset.next_service
              ? `${t("inv.eq.service", { date: formatDate(asset.next_service, locale), amount: money(asset.service_cost_cents) })}${
                  asset.service_provider ? `, ${t("inv.eq.serviceBy", { provider: asset.service_provider })}` : ""
                }`
              : t("inv.eq.noService")}
          </Fact>
          {asset.service_trend_pct ? (
            <Fact label={t("inv.form.serviceCost")}>{t("inv.eq.trend", { pct: asset.service_trend_pct.toLocaleString(locale) })}</Fact>
          ) : null}
          <Fact label={t("inv.form.warranty")}>
            {asset.warranty_until && asset.warranty_active ? t("inv.eq.warranty", { date: formatDate(asset.warranty_until, locale, "long") }) : t("inv.eq.noWarranty")}
          </Fact>
          {asset.energy_kwh_year ? (
            <Fact label={t("inv.form.energy")}>{t("inv.eq.energy", { kwh: asset.energy_kwh_year.toLocaleString(locale) })}</Fact>
          ) : null}
        </dl>
        <div className="mt-4 flex flex-wrap gap-2">
          <button type="button" className={bigBtn.secondary} onClick={() => setEditing((v) => !v)} aria-expanded={editing}>
            <Pencil aria-hidden className="size-4" />
            {t("inv.eq.edit")}
          </button>
          {confirm ? (
            <>
              <span className="self-center text-sm text-ink">{t("inv.eq.removeConfirm", { name })}</span>
              <button
                type="button"
                className={bigBtn.secondary}
                onClick={async () => {
                  await inventoryApi.removeAsset(asset.id);
                  await onChanged();
                }}
              >
                {t("inv.opt.confirm")}
              </button>
              <button type="button" className={bigBtn.secondary} onClick={() => setConfirm(false)}>
                {t("inv.opt.cancel")}
              </button>
            </>
          ) : (
            <button type="button" className={bigBtn.secondary} onClick={() => setConfirm(true)}>
              <Trash2 aria-hidden className="size-4" />
              {t("inv.eq.remove")}
            </button>
          )}
        </div>
        {editing && (
          <AssetForm
            asset={asset}
            onCancel={() => setEditing(false)}
            onSave={async (body) => {
              await inventoryApi.editAsset(asset.id, body);
              setEditing(false);
              await onChanged();
            }}
          />
        )}
      </Details>
    </li>
  );
}

const euros = (cents: number | null | undefined) => (cents ? String(cents / 100) : "");
const cents = (v: string) => Math.round(Number(v.replace(",", ".")) * 100);

function AssetForm({ asset, onSave, onCancel }: { asset?: Asset; onSave: (b: AssetInput) => Promise<void>; onCancel: () => void }) {
  const { t } = useI18n();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const s = (k: string) => String(f.get(k) ?? "").trim();
    const body: AssetInput = {
      name: s("name"),
      purchase_date: s("purchase_date"),
      purchase_price_cents: cents(s("price") || "0"),
      expected_life_years: Number(s("life") || "10"),
      condition: s("condition") as Condition,
      next_service: s("next_service") || null,
      service_cost_cents: cents(s("service_cost") || "0"),
      service_provider: s("provider") || null,
      warranty_until: s("warranty") || null,
    };
    if (!asset) body.kind = "other";
    setBusy(true);
    setError("");
    try {
      await onSave(body);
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
      {field(t("inv.form.name"), <input name="name" required defaultValue={asset?.name} className={input} />)}
      {field(t("inv.form.purchaseDate"), <input name="purchase_date" type="date" required defaultValue={asset?.purchase_date} className={input} />)}
      {field(t("inv.form.price"), <input name="price" inputMode="decimal" required defaultValue={euros(asset?.purchase_price_cents)} className={input} />)}
      {field(t("inv.form.life"), <input name="life" type="number" min={1} max={50} required defaultValue={asset?.expected_life_years ?? 10} className={input} />)}
      {field(
        t("inv.form.condition"),
        <select name="condition" defaultValue={asset?.condition ?? "good"} className={input}>
          {CONDITIONS.map((c) => (
            <option key={c} value={c}>
              {t(`inv.eq.cond.${c}`)}
            </option>
          ))}
        </select>,
      )}
      {field(t("inv.form.nextService"), <input name="next_service" type="date" defaultValue={asset?.next_service ?? ""} className={input} />)}
      {field(t("inv.form.serviceCost"), <input name="service_cost" inputMode="decimal" defaultValue={euros(asset?.service_cost_cents)} className={input} />)}
      {field(t("inv.form.provider"), <input name="provider" defaultValue={asset?.service_provider ?? ""} className={input} />)}
      {field(t("inv.form.warranty"), <input name="warranty" type="date" defaultValue={asset?.warranty_until ?? ""} className={input} />)}
      {error && (
        <p role="alert" className="text-sm text-shortfall sm:col-span-2">
          {t("inv.form.error", { reason: error })}
        </p>
      )}
      <div className="flex flex-wrap gap-2 sm:col-span-2">
        <button type="submit" className={bigBtn.primary} disabled={busy}>
          {asset ? t("inv.form.save") : t("inv.form.add")}
        </button>
        <button type="button" className={bigBtn.secondary} onClick={onCancel}>
          {t("inv.form.cancel")}
        </button>
      </div>
    </form>
  );
}
