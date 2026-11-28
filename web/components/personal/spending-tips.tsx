"use client";

import { useState } from "react";

import { DecisionCard } from "@/components/ui/decision";
import { ShowMore } from "@/components/ui/show-more";
import { useI18n } from "@/lib/i18n";
import { pick } from "@/lib/personal-api";
import { type Tip, tipsApi } from "@/lib/picks-api";

import { useMoney } from "./ui";

/** Open tips and the ones approved here (they show what was done); "Not now" hides a tip. */
export function visibleTips(tips: Tip[] | undefined): Tip[] {
  return (tips ?? []).filter((x) => x.status !== "dismissed");
}

/** One short line per category for the bars: the first open tip of that category. */
export function tipHints(tips: Tip[] | undefined, lang: "en" | "el"): Record<string, string> {
  const out: Record<string, string> = {};
  for (const x of tips ?? []) if (x.status === "proposed" && !out[x.category]) out[x.category] = pick(x, "hint", lang);
  return out;
}

function TipCard({ tip, onChanged }: { tip: Tip; onChanged: () => void }) {
  const { t, lang } = useI18n();
  const money = useMoney();
  const [error, setError] = useState("");
  const title = pick(tip, "title", lang);
  const label = pick(tip.action, "label", lang);
  const decide = async (decision: "approve" | "dismiss") => {
    setError("");
    try {
      await tipsApi.decide(tip.id, decision);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      onChanged();
    }
  };
  const figure =
    tip.figure_cents > 0 ? t(`tips.figure.${tip.figure}`, { amount: money(tip.figure_cents) }) : undefined;
  return (
    <DecisionCard
      testId={`tip-${tip.id}`}
      source={t(`tips.partner.${tip.partner}`)}
      title={title}
      figure={figure}
      why={
        <>
          <p>{pick(tip, "why", lang)}</p>
          {error && (
            <p role="alert" className="mt-1 text-shortfall">
              {t("tips.failed", { reason: error })}
            </p>
          )}
        </>
      }
      className={tip.status === "approved" ? "border-verdigris/30 bg-accent" : undefined}
      done={tip.status === "approved" ? pick(tip as Required<Tip>, "done", lang) : undefined}
      primary={
        tip.action.type === "link"
          ? { label, ariaLabel: `${label}: ${title}`, href: tip.action.href }
          : {
              label,
              ariaLabel: `${label}: ${title}`,
              confirm: pick(tip.action, "confirm", lang),
              onClick: () => decide("approve"),
            }
      }
      secondary={{ ariaLabel: `${t("ui.notNow")}: ${title}`, onClick: () => decide("dismiss") }}
    />
  );
}

/** "Pyxis suggests for your spending": one decision card per category (the biggest first, then "Show more"). */
export function SpendingTips({ tips, onChanged }: { tips: Tip[]; onChanged: () => void }) {
  const { t } = useI18n();
  const shown = visibleTips(tips);
  if (shown.length === 0) return null;
  return (
    <section aria-labelledby="tips-title" className="min-w-0" data-testid="spending-tips" id="tips">
      <h2 id="tips-title" className="text-lg font-semibold text-ink">
        {t("tips.title")}
      </h2>
      <p className="mt-0.5 text-base text-muted-foreground">{t("tips.subtitle")}</p>
      <ShowMore
        items={shown}
        pageSize={1}
        getKey={(x) => x.id}
        className="mt-3 grid gap-3 md:grid-cols-2"
        label={t("tips.title")}
        render={(x) => <TipCard tip={x} onChanged={onChanged} />}
      />
    </section>
  );
}
