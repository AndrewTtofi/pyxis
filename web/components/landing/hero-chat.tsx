"use client";

import { Check, Landmark, ReceiptText } from "lucide-react";
import { type CSSProperties, useState } from "react";

import { IngotMark } from "@/components/brand/logo";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";


const delay = (ms: number) => ({ "--d": `${ms}ms` }) as CSSProperties;

// Maria's next 90 days from 27 Nov, in € thousands (shape of the demo forecast: busy December, the
// 13th salary, VAT on 10 Feb and the quarterly flour order on 12 Feb, back above zero by 23 Feb).
const KEYS: [number, number][] = [
  [0, 11.0], [8, 6.5], [20, 12.5], [28, 11.5], [36, 8.5], [46, 9.0], [56, 12.5],
  [65, 9.3], [71, 8.8], [75, 3.1], [77, -4.6], [82, -3.4], [86, -1.4], [89, 0.5],
];
const W = 320;
const H = 112;
const X = (d: number) => 6 + (d * (W - 12)) / 89;
const Y = (v: number) => 8 + ((15 - v) * (H - 16)) / 21;
const ZERO = Y(0);

function value(d: number) {
  const i = KEYS.findIndex(([k]) => k >= d);
  if (i <= 0) return KEYS[0][1];
  const [d0, v0] = KEYS[i - 1];
  const [d1, v1] = KEYS[i];
  const base = v0 + ((v1 - v0) * (d - d0)) / (d1 - d0);
  // Weekly rhythm (weekend takings), damped inside the gap so the dip reads cleanly.
  return base + (base > 1 ? Math.sin((d / 7) * 2 * Math.PI) * 0.9 : 0);
}

const LINE = Array.from({ length: 90 }, (_, d) => `${d ? "L" : "M"}${X(d).toFixed(1)} ${Y(value(d)).toFixed(1)}`).join("");
const AREA = `${LINE}L${X(89)} ${ZERO}L${X(0)} ${ZERO}Z`;

function MiniForecast() {
  const { t } = useI18n();
  return (
    <div className="mt-3">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t("landing.chat.chartLabel")} className="block h-auto w-full">
        <defs>
          <clipPath id="landing-above">
            <rect x="0" y="0" width={W} height={ZERO} />
          </clipPath>
          <clipPath id="landing-below">
            <rect x="0" y={ZERO} width={W} height={H - ZERO} />
          </clipPath>
        </defs>
        <line x1={0} x2={W} y1={ZERO} y2={ZERO} stroke="#768e92" strokeDasharray="3 4" strokeWidth={1} />
        <path d={AREA} clipPath="url(#landing-below)" fill="var(--shortfall)" fillOpacity={0.16} className="landing-gap-fill" style={delay(3500)} />
        <path
          d={LINE}
          pathLength={1}
          clipPath="url(#landing-above)"
          fill="none"
          stroke="var(--verdigris-deep)"
          strokeWidth={2.4}
          strokeLinejoin="round"
          className="landing-draw"
          style={delay(2600)}
        />
        <path
          d={LINE}
          pathLength={1}
          clipPath="url(#landing-below)"
          fill="none"
          stroke="var(--shortfall)"
          strokeWidth={2.4}
          strokeLinejoin="round"
          className="landing-draw"
          style={delay(2600)}
        />
        <circle cx={X(0)} cy={Y(11.0)} r={3.5} fill="var(--verdigris-deep)" />
      </svg>
      <div aria-hidden className="relative mt-1 h-4 text-xs font-medium text-muted-foreground">
        <span className="absolute left-0">{t("landing.chat.today")}</span>
        <span className="absolute -translate-x-1/2 text-shortfall" style={{ left: `${(X(77) / W) * 100}%` }}>
          {t("landing.chat.gap")}
        </span>
      </div>
    </div>
  );
}

function Proposal() {
  const { t } = useI18n();
  const [state, setState] = useState<"open" | "approved" | "dismissed">("open");
  const rows = [
    { icon: ReceiptText, title: t("landing.chat.action1"), note: t("landing.chat.action1Note") },
    { icon: Landmark, title: t("landing.chat.action2"), note: t("landing.chat.action2Note") },
  ];
  return (
    <div className="rounded-2xl border border-border bg-card p-4 shadow-[0_12px_30px_-18px_rgba(11,42,48,0.45)] sm:p-5">
      <p className="text-sm font-semibold text-verdigris-deep">{t("landing.chat.proposes")}</p>
      <ul className="mt-3 space-y-3">
        {rows.map(({ icon: Icon, title, note }) => (
          <li key={title} className="flex gap-3">
            <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full bg-accent text-verdigris-deep">
              <Icon aria-hidden className="size-4" />
            </span>
            <span className="min-w-0">
              <span className="block font-semibold leading-snug break-words text-ink">{title}</span>
              <span className="block text-sm break-words text-muted-foreground">{note}</span>
            </span>
          </li>
        ))}
      </ul>
      {state === "open" ? (
        <div className="mt-4 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setState("approved")}
            className="inline-flex h-10 items-center rounded-full bg-verdigris-deep px-5 text-sm font-semibold text-white hover:bg-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
          >
            {t("landing.chat.approve")}
          </button>
          <button
            type="button"
            onClick={() => setState("dismissed")}
            className="inline-flex h-10 items-center rounded-full px-4 text-sm font-semibold text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
          >
            {t("landing.chat.notNow")}
          </button>
        </div>
      ) : (
        <p role="status" className="mt-4 flex items-start gap-2 text-sm font-medium text-verdigris-deep">
          {state === "approved" && <Check aria-hidden className="mt-0.5 size-4 shrink-0" />}
          {state === "approved" ? t("landing.chat.approved") : t("landing.chat.dismissed")}
        </p>
      )}
    </div>
  );
}

/** The staged conversation: Maria asks in Greek, Pyxis answers with a mini forecast and a proposal. */
export function HeroChat() {
  const { t } = useI18n();
  const gloss = t("landing.chat.questionGloss");
  return (
    <figure
      aria-label={t("landing.chat.label")}
      data-testid="landing-chat"
      className="relative rounded-[2rem] bg-background p-3 text-ink shadow-[0_50px_90px_-40px_rgba(0,0,0,0.75)] ring-1 ring-white/10 sm:p-5"
    >
      <ol className="flex flex-col gap-4">
        <li className={cn("flex flex-col items-end", "landing-stage")} style={delay(900)}>
          <span className="mb-1 pr-2 text-xs font-medium text-muted-foreground">{t("landing.chat.owner")}</span>
          <p lang="el" className="max-w-[88%] rounded-3xl rounded-br-md bg-ink px-4 py-3 text-[1.05rem] leading-snug font-medium text-white">
            {t("landing.chat.question")}
          </p>
          {gloss && <span className="mt-1.5 max-w-[88%] pr-2 text-right text-xs text-muted-foreground">{gloss}</span>}
        </li>

        <li className="grid">
          <div aria-hidden className={cn("col-start-1 row-start-1 flex items-center gap-2 self-start", "landing-typing")} style={delay(1500)}>
            <IngotMark className="size-7" />
            <span className="inline-flex gap-1 rounded-full bg-card px-3 py-2.5">
              {[0, 1, 2].map((i) => (
                <span key={i} className={cn("size-1.5 rounded-full bg-muted-foreground", "landing-dot")} />
              ))}
            </span>
          </div>
          <div className={cn("col-start-1 row-start-1 flex gap-2", "landing-stage")} style={delay(2450)}>
            <IngotMark className="mt-1 size-7" />
            <div className="min-w-0 flex-1 rounded-3xl rounded-tl-md bg-card px-4 py-3.5 sm:px-5">
              <p className="text-[1.05rem] leading-snug text-ink">{t("landing.chat.answer")}</p>
              <MiniForecast />
              <p className="mt-2 border-t border-border pt-2 text-xs text-muted-foreground">{t("landing.chat.source")}</p>
            </div>
          </div>
        </li>

        <li className={cn("sm:pl-9", "landing-stage")} style={delay(3900)}>
          <Proposal />
        </li>
      </ol>
    </figure>
  );
}
