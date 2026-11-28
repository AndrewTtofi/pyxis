"use client";

import { ArrowLeft, ChevronDown, Download, Pencil, Search, UserCheck } from "lucide-react";
import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { LoadError } from "@/components/load-error";
import { Skeleton } from "@/components/section";
import { Pagination } from "@/components/ui/paginated";
import { API_URL } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import {
  type TxCategory,
  type TxFilters,
  type TxItem,
  type TxKind,
  type TxPage,
  type TxSort,
  type TxOrder,
  type TxWorkspace,
  txApi,
} from "@/lib/transactions-api";
import { SM_UP, useMediaQuery } from "@/lib/use-media-query";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

// Fewer rows on phones keeps the page within about two and a half screens.
const PAGE_SIZE = { phone: 8, wide: 10 };
const SORTS = ["date-desc", "date-asc", "amount-desc", "amount-asc", "counterparty-asc", "category-asc"] as const;
type SortChoice = (typeof SORTS)[number];

const field =
  "min-h-11 w-full rounded-xl border border-input bg-card px-3 text-base text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris";
const btnPrimary =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-ink px-4 text-base font-semibold text-white hover:bg-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50";
const btnSecondary =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-border bg-card px-4 text-base font-semibold text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50";
const btnLink =
  "inline-flex min-h-11 items-center gap-1.5 rounded text-base font-semibold text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-verdigris";

/** Filters from the address bar, so links like /transactions?type=payroll open on that view. */
function fromUrl(): TxFilters {
  const p = new URLSearchParams(typeof window === "undefined" ? "" : window.location.search);
  const sort = p.get("sort") as TxSort | null;
  const order = p.get("order") as TxOrder | null;
  const direction = p.get("direction");
  return {
    type: p.get("type") ?? undefined,
    category: p.get("category") ?? undefined,
    account: p.get("account") ?? undefined,
    from: p.get("from") ?? undefined,
    to: p.get("to") ?? undefined,
    q: p.get("q") ?? undefined,
    direction: direction === "in" || direction === "out" ? direction : undefined,
    changed: p.get("changed") === "true" || undefined,
    sort: sort && ["date", "amount", "category", "counterparty"].includes(sort) ? sort : "date",
    order: order === "asc" ? "asc" : "desc",
  };
}

function toUrl(f: TxFilters) {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(f)) {
    if (v === undefined || v === "" || v === false) continue;
    if ((k === "sort" && v === "date") || (k === "order" && v === "desc")) continue;
    p.set(k, String(v));
  }
  const qs = p.toString();
  window.history.replaceState(window.history.state, "", `${window.location.pathname}${qs ? `?${qs}` : ""}`);
}

function label(k: TxKind, lang: string) {
  return lang === "el" && k.label_el ? k.label_el : k.label;
}

type Notice = { text: string; undo?: () => Promise<void> } | null;

export function AllTransactions({ workspace }: { workspace: TxWorkspace }) {
  const { t, lang, locale } = useI18n();
  const [filters, setFilters] = useState<TxFilters>(fromUrl);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState(filters.q ?? "");
  const [editing, setEditing] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const ids = useId();

  const pageSize = useMediaQuery(SM_UP) ? PAGE_SIZE.wide : PAGE_SIZE.phone;
  const { data, error, refresh } = useApi<TxPage>(txApi.list(workspace, filters, page, pageSize));

  // The search box waits for a short pause in typing.
  useEffect(() => {
    const id = window.setTimeout(() => {
      const q = search.trim() || undefined;
      if (q !== filters.q) update({ q });
    }, 300);
    return () => window.clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search]);

  function update(patch: Partial<TxFilters>) {
    const next = { ...filters, ...patch };
    setFilters(next);
    setPage(1);
    setEditing(null);
    toUrl(next);
  }

  const go = (p: number) => {
    setPage(p);
    setEditing(null);
    requestAnimationFrame(() => {
      const el = listRef.current;
      if (!el) return;
      el.focus({ preventScroll: true });
      if (el.getBoundingClientRect().top < 0) el.scrollIntoView({ block: "start" });
    });
  };

  const sortChoice = `${filters.sort}-${filters.order}` as SortChoice;
  const moreCount = [filters.category, filters.account, filters.from, filters.to, filters.direction, filters.changed].filter(Boolean).length;
  const personal = workspace === "personal";
  const money = (c: number, opts?: { sign?: boolean; precise?: boolean }) => formatMoney(c, locale, opts);
  const catLabel = (key: string) => {
    const c = data?.categories.find((x) => x.key === key);
    return c ? label(c, lang) : key;
  };

  return (
    <>
      <PageHeader
        title={t("allTx.title")}
        subtitle={t(personal ? "allTx.subtitle.personal" : "allTx.subtitle")}
        action={
          <Link href={personal ? "/personal/spending#list" : "/cashflow#activity"} className={btnLink}>
            <ArrowLeft aria-hidden className="size-4" />
            {t(personal ? "allTx.back.personal" : "allTx.back")}
          </Link>
        }
      />

      {error && !data && <LoadError error={error} onRetry={refresh} />}
      {!data && !error && <Skeleton className="h-96 rounded-2xl" />}

      {data && (
        <div className="flex min-w-0 flex-col gap-4">
          {/* Type chips: one tap for expenses, salaries, suppliers ... Counts follow the other filters. */}
          <div role="group" aria-label={t("allTx.types")} className="flex gap-2 overflow-x-auto p-0.5 pb-1">
            {[{ key: undefined as string | undefined, text: t("allTx.type.all"), count: undefined as number | undefined }]
              .concat(
                data.summary.by_type
                  .filter((k) => k.count > 0 || k.key === filters.type)
                  .map((k) => ({ key: k.key as string | undefined, text: label(k, lang), count: k.count as number | undefined })),
              )
              .map((chip) => {
                const on = filters.type === chip.key;
                return (
                  <button
                    key={chip.key ?? "all"}
                    type="button"
                    aria-pressed={on}
                    onClick={() => update({ type: chip.key })}
                    className={cn(
                      "inline-flex min-h-11 shrink-0 items-center gap-2 rounded-full border px-4 text-base font-medium whitespace-nowrap",
                      "focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-verdigris",
                      on ? "border-ink bg-ink text-white" : "border-border bg-card text-ink hover:bg-muted",
                    )}
                  >
                    {chip.text}
                    {chip.count !== undefined && (
                      <span className={cn("text-base tabular-nums", on ? "text-white/80" : "text-muted-foreground")}>{chip.count}</span>
                    )}
                  </button>
                );
              })}
          </div>

          <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_16rem]">
            <div>
              <label htmlFor={`${ids}-q`} className="mb-1 block text-base font-medium text-ink">
                {t("allTx.search")}
              </label>
              <div className="relative">
                <Search aria-hidden className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  id={`${ids}-q`}
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder={t("allTx.searchPlaceholder")}
                  className={cn(field, "pl-9")}
                />
              </div>
            </div>
            <div>
              <label htmlFor={`${ids}-sort`} className="mb-1 block text-base font-medium text-ink">
                {t("allTx.sort")}
              </label>
              <select
                id={`${ids}-sort`}
                value={sortChoice}
                onChange={(e) => {
                  const [sort, order] = e.target.value.split("-") as [TxSort, TxOrder];
                  update({ sort, order });
                }}
                className={field}
              >
                {SORTS.map((s) => (
                  <option key={s} value={s}>
                    {t(`allTx.sort.${s}`)}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <MoreFilters
            data={data}
            filters={filters}
            count={moreCount}
            update={update}
            onClear={() => {
              setSearch("");
              update({ category: undefined, account: undefined, from: undefined, to: undefined, direction: undefined, changed: undefined, q: undefined, type: undefined });
            }}
          />

          <Totals data={data} />

          <div ref={listRef} tabIndex={-1} className="min-w-0 rounded-2xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris">
            <p role="status" aria-live="polite" className={cn(notice ? "flex flex-wrap items-center gap-3 rounded-xl bg-accent px-4 py-2 text-base text-ink" : "sr-only")}>
              {notice?.text}
              {notice?.undo && (
                <button
                  type="button"
                  className={btnLink}
                  onClick={async () => {
                    const undo = notice.undo!;
                    setNotice(null);
                    try {
                      await undo();
                      setNotice({ text: t("allTx.undone") });
                    } catch {
                      setNotice({ text: t("allTx.failed") });
                    }
                    void refresh();
                  }}
                >
                  {t("allTx.undo")}
                </button>
              )}
            </p>
            {data.items.length === 0 ? (
              <p className="mt-3 rounded-2xl border border-border bg-card px-4 py-6 text-base text-muted-foreground">{t("allTx.empty")}</p>
            ) : (
              <ul aria-label={t("allTx.list")} className="mt-3 divide-y divide-border rounded-2xl border border-border bg-card">
                {data.items.map((tx) => (
                  <Row
                    key={tx.id}
                    tx={tx}
                    workspace={workspace}
                    categories={data.categories}
                    types={data.types}
                    open={editing === tx.id}
                    onOpen={() => setEditing(editing === tx.id ? null : tx.id)}
                    onDone={(n) => {
                      setEditing(null);
                      setNotice(n);
                      void refresh();
                    }}
                    money={money}
                    catLabel={catLabel}
                    date={formatDate(tx.date, locale)}
                  />
                ))}
              </ul>
            )}
          </div>
          <Pagination page={data.page} pageCount={data.page_count} onChange={go} total={data.total} pageSize={data.page_size} className="mt-0" />
          <a href={`${API_URL}${txApi.csv(workspace, filters)}`} download className={cn(btnLink, "self-start")}>
            <Download aria-hidden className="size-4" />
            {t("allTx.csv")}
          </a>
        </div>
      )}
    </>
  );
}

function MoreFilters({
  data,
  filters,
  count,
  update,
  onClear,
}: {
  data: TxPage;
  filters: TxFilters;
  count: number;
  update: (p: Partial<TxFilters>) => void;
  onClear: () => void;
}) {
  const { t, lang } = useI18n();
  const ids = useId();
  const [open, setOpen] = useState(count > 0);
  return (
    <details open={open} onToggle={(e) => setOpen(e.currentTarget.open)} className="group rounded-2xl border border-border bg-card px-4 py-1 open:pb-4">
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 rounded text-base font-semibold text-ink focus-visible:outline-2 focus-visible:outline-verdigris [&::-webkit-details-marker]:hidden">
        <ChevronDown aria-hidden className="size-4 shrink-0 transition-transform group-open:rotate-180" />
        {count > 0 ? t("allTx.moreActive", { count }) : t("allTx.more")}
      </summary>
      <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <div>
          <label htmlFor={`${ids}-cat`} className="mb-1 block text-base font-medium text-ink">
            {t("allTx.category")}
          </label>
          <select id={`${ids}-cat`} value={filters.category ?? ""} onChange={(e) => update({ category: e.target.value || undefined })} className={field}>
            <option value="">{t("allTx.category.all")}</option>
            <CategoryOptions categories={data.categories} types={data.types} lang={lang} />
          </select>
        </div>
        {data.accounts.length > 1 && (
          <div>
            <label htmlFor={`${ids}-acc`} className="mb-1 block text-base font-medium text-ink">
              {t("allTx.account")}
            </label>
            <select id={`${ids}-acc`} value={filters.account ?? ""} onChange={(e) => update({ account: e.target.value || undefined })} className={field}>
              <option value="">{t("allTx.account.all")}</option>
              {data.accounts.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
          </div>
        )}
        <div>
          <label htmlFor={`${ids}-dir`} className="mb-1 block text-base font-medium text-ink">
            {t("allTx.direction")}
          </label>
          <select
            id={`${ids}-dir`}
            value={filters.direction ?? ""}
            onChange={(e) => update({ direction: (e.target.value || undefined) as TxFilters["direction"] })}
            className={field}
          >
            <option value="">{t("allTx.direction.all")}</option>
            <option value="in">{t("allTx.direction.in")}</option>
            <option value="out">{t("allTx.direction.out")}</option>
          </select>
        </div>
        <div>
          <label htmlFor={`${ids}-from`} className="mb-1 block text-base font-medium text-ink">
            {t("allTx.from")}
          </label>
          <input
            id={`${ids}-from`}
            type="date"
            value={filters.from ?? ""}
            min={data.date_from}
            max={filters.to ?? data.date_to}
            onChange={(e) => update({ from: e.target.value || undefined })}
            className={field}
          />
        </div>
        <div>
          <label htmlFor={`${ids}-to`} className="mb-1 block text-base font-medium text-ink">
            {t("allTx.to")}
          </label>
          <input
            id={`${ids}-to`}
            type="date"
            value={filters.to ?? ""}
            min={filters.from ?? undefined}
            max={data.date_to}
            onChange={(e) => update({ to: e.target.value || undefined })}
            className={field}
          />
        </div>
        <label className="flex min-h-11 items-center gap-3 self-end text-base text-ink">
          <input
            type="checkbox"
            checked={!!filters.changed}
            onChange={(e) => update({ changed: e.target.checked || undefined })}
            className="size-5 accent-verdigris-deep"
          />
          {t("allTx.onlyChanged")}
        </label>
      </div>
      <button type="button" onClick={onClear} className={cn(btnLink, "mt-2")}>
        {t("allTx.clear")}
      </button>
    </details>
  );
}

function CategoryOptions({ categories, types, lang }: { categories: TxCategory[]; types: TxKind[]; lang: string }) {
  return (
    <>
      {types
        .filter((k) => categories.some((c) => c.type === k.key))
        .map((k) => (
          <optgroup key={k.key} label={label(k, lang)}>
            {categories
              .filter((c) => c.type === k.key)
              .map((c) => (
                <option key={c.key} value={c.key}>
                  {label(c, lang)}
                </option>
              ))}
          </optgroup>
        ))}
    </>
  );
}

function Totals({ data }: { data: TxPage }) {
  const { t, locale } = useI18n();
  const s = data.summary;
  const tiles = [
    { label: t("allTx.sum.in"), value: s.in_cents, tone: "text-verdigris-deep" },
    { label: t("allTx.sum.out"), value: s.out_cents, tone: "text-ink" },
    { label: t("allTx.sum.net"), value: s.net_cents, tone: s.net_cents < 0 ? "text-shortfall" : "text-ink" },
  ];
  return (
    <section aria-label={t("allTx.sum.label")}>
      <p className="mb-2 text-base text-muted-foreground tabular-nums">
        {s.count === 1 ? t("allTx.sum.count1") : t("allTx.sum.count", { count: s.count })}
      </p>
      <dl className="grid grid-cols-3 gap-2 sm:gap-3">
        {tiles.map((x) => (
          <div key={x.label} className="min-w-0 rounded-2xl border border-border bg-card px-3 py-2.5 sm:px-4">
            <dt className="truncate text-base text-muted-foreground">{x.label}</dt>
            <dd className={cn("truncate text-base font-semibold tabular-nums sm:text-lg", x.tone)}>
              {formatMoney(x.value, locale, { sign: x.value !== 0 && x.label === t("allTx.sum.net") })}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function Row({
  tx,
  workspace,
  categories,
  types,
  open,
  onOpen,
  onDone,
  money,
  catLabel,
  date,
}: {
  tx: TxItem;
  workspace: TxWorkspace;
  categories: TxCategory[];
  types: TxKind[];
  open: boolean;
  onOpen: () => void;
  onDone: (n: Notice) => void;
  money: (c: number, opts?: { sign?: boolean; precise?: boolean }) => string;
  catLabel: (key: string) => string;
  date: string;
}) {
  const { t, lang } = useI18n();
  const name = tx.counterparty || tx.description;
  const current = lang === "el" ? tx.category_label_el : tx.category_label;
  return (
    <li className="px-4 py-3">
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <p className="truncate text-base font-medium text-ink">{name}</p>
          <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-base text-muted-foreground">
            <span className="tabular-nums">{date}</span>
            {tx.account_name && <span className="hidden truncate md:inline">· {tx.account_name}</span>}
            <button
              type="button"
              onClick={onOpen}
              aria-expanded={open}
              aria-label={t("allTx.changeFor", { name, category: current })}
              className="-my-1 inline-flex min-h-11 items-center gap-1.5 rounded-lg px-1 font-medium text-verdigris-deep underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-verdigris"
            >
              {current}
              <Pencil aria-hidden className="size-3.5" />
            </button>
            {tx.changed && (
              <span className="inline-flex items-center gap-1 rounded-full bg-accent px-2 text-base font-medium text-ink">
                <UserCheck aria-hidden className="size-3.5" />
                {tx.changed === "counterparty" ? t("allTx.changedRule", { name }) : t("allTx.changedByYou")}
              </span>
            )}
          </div>
        </div>
        <span className={cn("shrink-0 pt-0.5 text-base font-semibold tabular-nums", tx.amount_cents > 0 ? "text-verdigris-deep" : "text-ink")}>
          {money(tx.amount_cents, { sign: true, precise: true })}
        </span>
      </div>
      {open && <Editor tx={tx} name={name} workspace={workspace} categories={categories} types={types} onCancel={onOpen} onDone={onDone} catLabel={catLabel} />}
    </li>
  );
}

function Editor({
  tx,
  name,
  workspace,
  categories,
  types,
  onCancel,
  onDone,
  catLabel,
}: {
  tx: TxItem;
  name: string;
  workspace: TxWorkspace;
  categories: TxCategory[];
  types: TxKind[];
  onCancel: () => void;
  onDone: (n: Notice) => void;
  catLabel: (key: string) => string;
}) {
  const { t, lang } = useI18n();
  const ids = useId();
  const [category, setCategory] = useState(tx.category);
  const [always, setAlways] = useState(tx.changed === "counterparty");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const selectRef = useRef<HTMLSelectElement>(null);
  useEffect(() => selectRef.current?.focus(), []);

  const run = async (fn: () => Promise<Notice>) => {
    setBusy(true);
    setFailed(false);
    try {
      onDone(await fn());
    } catch {
      setFailed(true);
      setBusy(false);
    }
  };

  const save = () =>
    run(async () => {
      const res = await txApi.change(workspace, tx.id, category, always);
      const prev = res.previous;
      return {
        text: t("allTx.done", { name, category: catLabel(category) }),
        undo: async () => {
          if (prev.changed === null) await txApi.reset(workspace, tx.id);
          else {
            if (always && prev.changed === "transaction") await txApi.reset(workspace, tx.id);
            await txApi.change(workspace, tx.id, prev.category, prev.changed === "counterparty");
          }
        },
      };
    });

  const reset = () =>
    run(async () => {
      const res = await txApi.reset(workspace, tx.id);
      const prev = res.previous;
      return {
        text: t("allTx.doneReset", { name, category: catLabel(tx.auto_category) }),
        undo: async () => void (await txApi.change(workspace, tx.id, prev.category, prev.changed === "counterparty")),
      };
    });

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
      aria-label={t("allTx.edit.title", { name })}
      className="mt-3 rounded-xl border border-border bg-limestone p-3 sm:p-4"
    >
      <label htmlFor={`${ids}-c`} className="mb-1 block text-base font-medium text-ink">
        {t("allTx.edit.select")}
      </label>
      <select ref={selectRef} id={`${ids}-c`} value={category} onChange={(e) => setCategory(e.target.value)} className={cn(field, "sm:max-w-sm")}>
        <CategoryOptions categories={categories} types={types} lang={lang} />
      </select>
      <label className="mt-3 flex min-h-11 items-start gap-3 text-base text-ink">
        <input type="checkbox" checked={always} onChange={(e) => setAlways(e.target.checked)} className="mt-1 size-5 shrink-0 accent-verdigris-deep" />
        <span>
          {t("allTx.edit.always", { name })}
          <span className="block text-base text-muted-foreground">{t("allTx.edit.alwaysHint", { name })}</span>
        </span>
      </label>
      <p className="mt-2 text-base text-muted-foreground">{t("allTx.edit.note")}</p>
      {failed && (
        <p role="alert" className="mt-2 text-base text-shortfall">
          {t("allTx.failed")}
        </p>
      )}
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button type="submit" disabled={busy || (category === tx.category && always === (tx.changed === "counterparty"))} className={btnPrimary}>
          {t("allTx.edit.save")}
        </button>
        <button type="button" onClick={onCancel} className={btnSecondary}>
          {t("allTx.edit.cancel")}
        </button>
        {tx.changed && (
          <button type="button" disabled={busy} onClick={() => void reset()} className={btnLink}>
            {t("allTx.edit.reset", { category: catLabel(tx.auto_category) })}
          </button>
        )}
      </div>
    </form>
  );
}
