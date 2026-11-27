"use client";

import { Download, SquareParking } from "lucide-react";
import { useState } from "react";

import { btn } from "@/components/personal/ui";
import { ShowMore } from "@/components/ui/show-more";
import { API_URL } from "@/lib/api";
import { cityPaths, type ParkingPricing } from "@/lib/city-api";
import { formatDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

function price(cents: number, locale: string) {
  return (cents / 100).toLocaleString(locale, { style: "currency", currency: "EUR", minimumFractionDigits: 2 });
}

/** "Automated parking pricing based on traffic data": a recommended hourly price per real
 * municipal car park and week, from footfall, real events and real Waze road closures. */
export function ParkingPricingView() {
  const { t, lang, locale } = useI18n();
  const data = useApi<ParkingPricing>(cityPaths.parking(lang)).data;
  if (!data) return null;
  return (
    <div className="mt-8 min-w-0 border-t border-border pt-6" data-testid="parking-pricing">
      <h3 className="inline-flex items-center gap-2 text-lg font-semibold text-ink">
        <SquareParking aria-hidden className="size-5" strokeWidth={1.8} />
        {t("city.parking.title")}
      </h3>
      <p className="mt-1 max-w-3xl text-sm text-muted-foreground">{t("city.parking.subtitle", { base: price(data.base_cents, locale) })}</p>
      <p className="mt-2 max-w-3xl font-medium text-ink">{data.summary}</p>
      <ShowMore
        items={data.areas}
        pageSize={4}
        getKey={(a) => a.car_park}
        className="mt-3 grid gap-3 md:grid-cols-2"
        label={t("city.parking.title")}
        render={(a) => (
          <li className="min-w-0 rounded-xl border border-border bg-card p-3">
            <p className="font-semibold text-ink">
              {a.url ? (
                <a href={a.url} target="_blank" rel="noreferrer" className="underline-offset-2 hover:underline">
                  {a.car_park}
                </a>
              ) : (
                a.car_park
              )}
            </p>
            <p className="text-xs text-muted-foreground">{t("city.parking.near", { street: a.street, m: a.distance_m })}</p>
            <ol className="mt-2 flex flex-wrap gap-1.5">
              {a.weeks.map((w) => (
                <li
                  key={w.start}
                  title={w.reasons.join(", ")}
                  className={cn(
                    "rounded-lg px-2 py-1 text-xs tabular-nums",
                    w.change_cents > 0 ? "bg-[#f3d29a] text-ink" : w.change_cents < 0 ? "bg-accent text-verdigris-deep" : "bg-muted text-ink",
                  )}
                >
                  <span className="block text-[11px] text-muted-foreground">{formatDate(w.start, locale)}</span>
                  <span className="font-semibold">{price(w.price_cents, locale)}</span>
                </li>
              ))}
            </ol>
            {a.weeks[0].reasons.length > 0 && <p className="mt-1.5 text-xs text-muted-foreground">{t("city.parking.why", { reasons: a.weeks[0].reasons.join(", ") })}</p>}
          </li>
        )}
      />
      <p className="mt-2 text-xs text-muted-foreground">
        {t("city.parking.sources", { date: formatDate(data.sources.car_parks.fetched, locale, "long") })}
      </p>
    </div>
  );
}

/** The weekly "Economic pulse of Nicosia" PDF for the Municipality (anonymised, k ≥ 5). */
export function PulseDownload() {
  const { t, lang } = useI18n();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  async function download() {
    setBusy(true);
    setFailed(false);
    try {
      const res = await fetch(`${API_URL}${cityPaths.pulsePdf(lang)}`, { cache: "no-store" });
      if (!res.ok) throw new Error(String(res.status));
      const blob = await res.blob();
      const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1];
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = name ?? "nicosia-pulse.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="mt-4 flex flex-wrap items-center gap-3">
      <button type="button" className={btn.secondary} disabled={busy} onClick={() => void download()}>
        <Download aria-hidden className="size-4" />
        {busy ? t("city.pulse.busy") : t("city.pulse.download")}
      </button>
      <span className="text-sm text-muted-foreground">{t("city.pulse.note")}</span>
      {failed && (
        <span role="alert" className="text-sm font-medium text-carob-deep">
          {t("city.pulse.failed")}
        </span>
      )}
    </div>
  );
}
