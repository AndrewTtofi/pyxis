"use client";

import Link from "next/link";

import { LoadError } from "@/components/load-error";
import { OpportunitiesSection } from "@/components/opportunities/opportunities-list";
import { btn, useMoney } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { MoreDetails } from "@/components/ui/decision";
import { PageTabs } from "@/components/ui/page-tabs";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { JINIUS, type JiniusActivity } from "@/lib/jinius-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { JiniusMockBadge } from "./mock-badge";
import { JiniusShopPreview } from "./shop-draft";
import { JiniusSupplierInvites } from "./supplier-invites";

/** J5 "Through Jinius": invoices, public-sector payments, tenders, suppliers and marketplace. */
export function JiniusActivityView() {
  const { t } = useI18n();
  const { data, error, refresh } = useApi<JiniusActivity>(JINIUS.activity);
  if (error && !data) return <LoadError error={error} onRetry={refresh} />;
  if (!data) {
    return (
      <div className="grid gap-4" aria-busy="true">
        <Skeleton className="h-32 rounded-2xl" />
        <Skeleton className="h-48 rounded-2xl" />
      </div>
    );
  }
  return (
    <div className="max-w-5xl min-w-0">
      <PageTabs
        label={t("jinius.tabs")}
        tabs={[
          { id: "opportunities", label: t("jinius.tab.opportunities"), content: <OpportunitiesSection /> },
          {
            id: "invoices",
            label: t("jinius.tab.invoices"),
            content: (
              <div className="flex flex-col gap-8">
                <JiniusMockBadge className="self-start" />
                <Invoices data={data} />
                <PublicSector data={data} />
              </div>
            ),
          },
          {
            id: "suppliers",
            label: t("jinius.tab.suppliers"),
            anchors: ["jinius-suppliers"],
            content: (
              <div className="flex flex-col gap-8">
                <JiniusSupplierInvites />
                <MoreDetails summary={t("jinius.tab.suppliersMore")}>
                  <div className="grid gap-4 md:grid-cols-3">
                    <Tenders data={data} />
                    <Suppliers data={data} />
                    <Marketplace data={data} />
                  </div>
                </MoreDetails>
              </div>
            ),
          },
          { id: "shop", label: t("jinius.tab.shop"), content: <JiniusShopPreview /> },
        ]}
      />
    </div>
  );
}

function Tile({ label, value, sub, tone }: { label: string; value: string; sub?: string; tone?: "late" | "good" }) {
  return (
    <div className="min-w-0 rounded-xl border border-border bg-card p-4">
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className={cn("mt-1 text-2xl font-semibold tracking-tight tabular-nums", tone === "late" ? "text-shortfall" : "text-ink")}>{value}</p>
      {sub && <p className="mt-0.5 text-sm text-muted-foreground tabular-nums">{sub}</p>}
    </div>
  );
}

function Invoices({ data }: { data: JiniusActivity }) {
  const { t } = useI18n();
  const money = useMoney();
  const i = data.invoices;
  const count = (n: number) => (n === 1 ? t("jinius.inv.count1") : t("jinius.inv.count", { count: n }));
  return (
    <section aria-labelledby="jinius-inv" className="min-w-0">
      <h2 id="jinius-inv" className="mb-3 text-lg font-semibold text-ink">
        {t("jinius.inv.title")}
      </h2>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Tile label={t("jinius.inv.sent")} value={money(i.sent_cents)} sub={count(i.sent)} />
        <Tile label={t("jinius.inv.paid")} value={money(i.paid_cents)} sub={count(i.paid)} />
        <Tile label={t("jinius.inv.open")} value={money(i.open_cents)} sub={count(i.open)} />
        <Tile label={t("jinius.inv.overdue")} value={money(i.overdue_cents)} sub={count(i.overdue)} tone={i.overdue > 0 ? "late" : undefined} />
      </div>
    </section>
  );
}

function PublicSector({ data }: { data: JiniusActivity }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const ps = data.public_sector;
  return (
    <section aria-labelledby="jinius-public" className="min-w-0 rounded-2xl border border-border bg-card p-4 sm:p-5">
      <h2 id="jinius-public" className="text-lg font-semibold text-ink">
        {t("jinius.public.title")}
      </h2>
      <p className="mt-0.5 mb-3 text-sm text-muted-foreground">{t("jinius.public.subtitle", { days: ps.pay_days })}</p>
      {ps.nudges.map((n) => (
        <p key={n.id} className="mb-3 rounded-xl bg-accent px-3 py-2 text-sm font-medium text-verdigris-deep">
          {t("jinius.public.nudge", { title: lang === "el" ? n.title_el : n.title })}
        </p>
      ))}
      {ps.invoices.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("jinius.public.none")}</p>
      ) : (
        <ul className="divide-y divide-border">
          {ps.invoices.map((inv) => (
            <li key={inv.invoice_id} className="flex min-w-0 flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 py-2.5 text-sm">
              <span className="min-w-0">
                <span className="block font-medium break-words text-ink">
                  {inv.customer_name} · {inv.number}
                </span>
                <span className="block text-muted-foreground">
                  {t("jinius.public.issued", { date: formatDate(inv.issue_date, locale), due: formatDate(inv.due_date, locale) })}
                </span>
              </span>
              <span className="text-right">
                <span className="block font-semibold text-ink tabular-nums">{money(inv.amount_cents)}</span>
                <span className={cn("block", inv.paid_date ? "text-muted-foreground" : "text-verdigris-deep")}>
                  {inv.days_to_pay != null
                    ? t("jinius.public.paidIn", { days: inv.days_to_pay })
                    : t("jinius.public.promise", { date: formatDate(inv.promise_date, locale), days: ps.pay_days })}
                </span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Card({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="min-w-0 rounded-2xl border border-border bg-card p-4 sm:p-5">
      <h2 className="mb-2 text-base font-semibold text-ink">{title}</h2>
      {children}
    </section>
  );
}

function Row({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 py-1 text-sm">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-semibold text-ink tabular-nums">{value}</dd>
    </div>
  );
}

function Tenders({ data }: { data: JiniusActivity }) {
  const { t } = useI18n();
  const money = useMoney();
  const x = data.tenders;
  return (
    <Card title={t("jinius.tenders.title")}>
      <dl>
        <Row label={t("jinius.tenders.requested")} value={x.requested} />
        <Row label={t("jinius.tenders.waiting")} value={x.waiting} />
        <Row label={t("jinius.tenders.repliesIn")} value={x.replies_in} />
        <Row label={t("jinius.tenders.awarded")} value={x.awarded} />
      </dl>
      {x.awarded_year_cents > 0 && <p className="mt-2 text-sm text-verdigris-deep">{t("jinius.tenders.saving", { amount: money(x.awarded_year_cents) })}</p>}
      <Link href="/offers" className={cn(btn.link, "mt-2")}>
        {t("jinius.tenders.open")}
      </Link>
    </Card>
  );
}

function Suppliers({ data }: { data: JiniusActivity }) {
  const { t } = useI18n();
  const x = data.suppliers;
  return (
    <Card title={t("jinius.suppliers.title")}>
      <dl>
        <Row label={t("jinius.suppliers.on")} value={x.on_jinius} />
        <Row label={t("jinius.suppliers.invited")} value={x.invited} />
        <Row label={t("jinius.suppliers.toInvite")} value={x.to_invite} />
      </dl>
    </Card>
  );
}

function Marketplace({ data }: { data: JiniusActivity }) {
  const { t } = useI18n();
  const money = useMoney();
  const m = data.marketplace;
  return (
    <Card title={t("jinius.market.title")}>
      <p className="text-2xl font-semibold tracking-tight text-ink tabular-nums">{money(m.orders_cents)}</p>
      <p className="text-sm text-muted-foreground">{t("jinius.market.orders", { count: m.orders, days: m.days })}</p>
      <p className="mt-2 text-sm text-ink">
        {m.shop_status ? t("jinius.market.shopDraft", { count: m.shop_products }) : t("jinius.market.noShop")}
      </p>
    </Card>
  );
}
