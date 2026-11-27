"use client";

import { formatMoney } from "@/lib/format";
import type { GrowthTrajectory } from "@/lib/growth-api";
import { useI18n } from "@/lib/i18n";

/** Who gains from the growth package: the owner, Bank of Cyprus and Jinius. Every figure is from the API. */
export function WinWinStrip({ data }: { data: GrowthTrajectory }) {
  const { t, locale } = useI18n();
  const money = (c: number) => formatMoney(c, locale);
  const item = (id: string) => [...data.win_win.business, ...data.win_win.bank].find((i) => i.id === id);
  const cover = data.summary.coverage;

  const you: string[] = [];
  if (data.summary.net_year_cents > 0) you.push(t("growth.ww.net", { amount: money(data.summary.net_year_cents) }));
  if (item("bridge")) you.push(t("growth.ww.noShortfall"));
  const oven = item("oven");
  if (oven) you.push(t("growth.ww.oven", { amount: money(oven.value_cents) }));

  const bank: string[] = [];
  const lending = item("lending");
  if (lending)
    bank.push(
      cover
        ? t("growth.ww.lending", { amount: money(lending.value_cents), cover: cover.toLocaleString(locale) })
        : t("growth.ww.lendingNoCover", { amount: money(lending.value_cents) }),
    );
  const interest = item("interest");
  if (interest) bank.push(t("growth.ww.interest", { amount: money(interest.value_cents) }));
  const deposits = item("deposits");
  if (deposits) bank.push(t("growth.ww.deposits", { amount: money(deposits.value_cents) }));

  const jinius: string[] = [];
  const mkt = item("marketplace");
  if (mkt) jinius.push(t("growth.ww.merchant"), t("growth.ww.marketplace", { amount: money(mkt.value_cents) }));

  const cols = [
    { id: "you", title: t("growth.ww.you"), items: you },
    { id: "bank", title: t("growth.ww.bank"), items: bank },
    { id: "jinius", title: t("growth.ww.jinius"), items: jinius },
  ].filter((c) => c.items.length);
  if (!cols.length) return null;

  return (
    <section aria-labelledby="win-win-title" className="min-w-0" data-testid="win-win-strip">
      <h2 id="win-win-title" className="text-sm font-semibold text-verdigris-deep">
        {t("growth.ww.title")}
      </h2>
      <div className="mt-2 grid gap-2 sm:grid-cols-3 sm:gap-4">
        {cols.map((c) => (
          <div key={c.id} className="min-w-0 rounded-xl bg-verdigris/8 px-3 py-2.5 sm:px-4 sm:py-3">
            <h3 className="text-base font-semibold text-ink">{c.title}</h3>
            <ul className="mt-1 space-y-0.5 text-sm leading-snug text-ink sm:mt-1.5 sm:space-y-1">
              {c.items.map((s) => (
                <li key={s} className="flex gap-2">
                  <span aria-hidden className="mt-0.5 font-bold text-verdigris-deep">
                    ✓
                  </span>
                  <span className="min-w-0 break-words">{s}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}
