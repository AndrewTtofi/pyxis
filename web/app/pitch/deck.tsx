"use client";

import Image from "next/image";
import { useCallback, useEffect, useState } from "react";

import { IngotMark, Logo } from "@/components/brand/logo";
import { cn } from "@/lib/utils";

/*
 * The 4-minute investor pitch: ten main slides, then an appendix for Q&A.
 * One idea per slide on screen; everything else lives in the speaker notes ("n").
 *
 * Demo figures: Maria's bakery, read from the running app (MOCK_MODE demo, DEMO_TODAY 27 Nov 2026) on 28 Nov:
 *   Home / GET /forecast               "fine until 11 February", "€4,607 short on 12 February"
 *   after "Approve all"                €668 short on 17 February; €1,000 Bank of Cyprus bridge closes it
 *   Now grow / GET /financing/growth   +€19,087 in year 1, oven pays for itself in 9 months, 12.2× cover
 *   /funding (Cash or loan?)           finance the €6,500 oven at €155/month, hire a second baker in January
 * If scenario.py changes, re-read them in the app and update FIG (api/tests/test_forecast.py locks the story).
 * Market: EC SME Performance Review 2024 country sheets (2023 estimates, non-financial business economy).
 */
const FIG = {
  gap: "€4,607",
  gapDate: "12 February",
  fineUntil: "11 February",
  bridge: "€1,000",
  yearOne: "+€19,087",
  payback: "9 months",
  cover: "12×",
  marketplace: "€9,900",
  smesCyprus: "64,586",
  smesGreece: "780,630",
  smesEu: "25.8M",
};

type Slide = {
  id: string;
  tone?: "dark";
  appendix?: boolean;
  body: React.ReactNode;
  time: string;
  notes: string;
};

const Display = ({ children, className }: { children: React.ReactNode; className?: string }) => (
  <h1 className={cn("headline-flair text-[clamp(2.4rem,6vw,5.75rem)] leading-[1.04] font-bold", className)}>{children}</h1>
);
const Title = ({ children, className }: { children: React.ReactNode; className?: string }) => (
  <h2 className={cn("headline-flair max-w-5xl text-[clamp(2rem,4.6vw,4.25rem)] leading-[1.06] font-bold", className)}>{children}</h2>
);
const Lead = ({ children, className }: { children: React.ReactNode; className?: string }) => (
  <p className={cn("mt-6 max-w-3xl text-[clamp(1.125rem,1.9vw,1.75rem)] leading-snug opacity-80", className)}>{children}</p>
);
const Small = ({ children, className }: { children: React.ReactNode; className?: string }) => (
  <p className={cn("text-sm opacity-60 sm:text-base", className)}>{children}</p>
);

const slides: Slide[] = [
  {
    id: "hook",
    tone: "dark",
    time: "0:00–0:20",
    body: (
      <>
        <Logo tone="dark" size={48} className="mb-12 sm:mb-16" />
        <Display className="max-w-5xl">
          Every SME in Cyprus has a bank.
          <span className="block text-sea">Almost none has a CFO.</span>
        </Display>
        <Lead className="max-w-4xl">
          Pyxis is that CFO, and it makes money for the SME, the bank and Jinius at the same time.
        </Lead>
      </>
    ),
    notes:
      "Read the slide, slowly. Then: \"I'm Andrew Ttofi. I run Nepheli Consulting, a small Cypriot company, so I know this from the inside. Most Cypriot SMEs can't afford a finance team, so the owner does the books at night. I built the CFO they can't hire, and I built it on the two networks they already use: Bank of Cyprus and Jinius.\"",
  },
  {
    id: "problem",
    time: "0:20–0:45",
    body: (
      <>
        <Title>SMEs don&rsquo;t run out of profit. They run out of timing.</Title>
        <TimingChart />
      </>
    ),
    notes:
      "\"A profitable bakery can still bounce a payment. In February VAT is due, the big quarterly supplier order lands and two customers pay late, all in the same week. The owner finds out when the payment bounces. The bank finds out last, when the account is already overdrawn, and the only products left are expensive or embarrassing.\"",
  },
  {
    id: "product",
    time: "0:45–1:10",
    body: (
      <div className="grid items-center gap-10 lg:grid-cols-[1.15fr_1fr]">
        <div>
          <Title>A CFO in your pocket.</Title>
          <ul className="mt-8 space-y-3 text-[clamp(1.25rem,2.3vw,2.125rem)] leading-tight font-semibold">
            <li>Sees cash problems 75 days ahead.</li>
            <li>Fixes them with your yes.</li>
            <li>Turns them into growth.</li>
          </ul>
          <Small className="mt-8">Greek or English, by voice, one tap per decision.</Small>
        </div>
        <Phones />
      </div>
    ),
    notes:
      "\"Pyxis connects to the SME's Bank of Cyprus account through Open Banking and to Jinius, where its invoices and bills live. Every morning it says one thing: your cash is fine until a date, or here is the problem and the fix. Its helpers chase late payers, time supplier payments and set VAT aside, and nothing moves until the owner taps yes. On the right, the real app: Home, and 'Cash or loan?', which tells Maria to finance the oven and keep her cash to hire a baker.\"",
  },
  {
    id: "proof",
    tone: "dark",
    time: "1:10–2:10",
    body: (
      <>
        <Small className="opacity-70">Live: Maria&rsquo;s bakery, Nicosia</Small>
        <ol className="mt-8 grid gap-10 sm:mt-12 lg:grid-cols-[1.1fr_0.8fr_1.1fr] lg:gap-10">
          <ProofStep n={`−${FIG.gap}`} tone="warn" t={`short on ${FIG.gapDate}. Pyxis saw it in November.`} />
          <ProofStep n="€0" tone="calm" t={`gap left after free fixes and a ${FIG.bridge} bridge.`} />
          <ProofStep n={FIG.yearOne} tone="good" t="in year one: an oven on a BoC loan, a Jinius shop, cheaper flour." />
        </ol>
        <Lead className="mt-12 text-white sm:mt-16">The oven pays for itself in {FIG.payback}.</Lead>
      </>
    ),
    notes:
      "Switch to the app (reset first: POST /demo/reset). 60 seconds, follow docs/demo-script.md: Connect Bank of Cyprus → Home: \"fine until 11 February, then short by €4,607\" → Cash flow: the red dip, \"growth, not decline\" → Approve all (the supplier batch goes to the BoC sandbox as a signed mass payment) → the dip shrinks to €668 → Apply in one tap: €1,000 bridge → Now grow: +€19,087 in year one, oven pays for itself in 9 months → Apply. If time is short, skip voice. Come back to the deck on the value slide.",
  },
  {
    id: "value",
    time: "2:10–2:45",
    body: (
      <>
        <Title>One CFO. Three winners.</Title>
        <div className="mt-10 grid gap-10 sm:mt-14 md:grid-cols-3 md:gap-8">
          <Winner who="The SME" n={FIG.yearOne} label="a year, from one growth plan" more={["75 days of warning", "Fixes before loans", "Growth it can afford"]} />
          <Winner who="Bank of Cyprus" n={FIG.cover} label="the oven loan's repayments covered from new cash" more={["Staff salary accounts", "Payments on its paid APIs", "Mortgage and car leads"]} />
          <Winner who="Jinius" n={FIG.marketplace} label="marketplace sales from one bakery" more={["E-invoices and tenders", "Instalments paid by BoC", "Suppliers invited"]} />
        </div>
      </>
    ),
    notes:
      "\"Maria keeps €19,087 more in year one. Bank of Cyprus lends €7,500 at the right moment with the oven loan's repayments covered 12 times by the new cash, earns about €1,000 interest over the loans' terms, gains salary accounts for up to four of her staff and her supplier and payroll payments on its paid APIs; the personal side turns savings goals into mortgage and car leads. Jinius gains a merchant with €9,900 of marketplace sales, e-invoices that public bodies pay in 20 days, tenders that save her €2,664 a year on flour, and the suppliers she invites. Every product arrives as help, after the free fixes, which is why owners trust it.\" Figures: demo bakery (docs/why-boc-and-jinius.md).",
  },
  {
    id: "model",
    time: "2:45–3:05",
    body: (
      <>
        <Title>Three revenue lines from one customer.</Title>
        <ol className="mt-10 max-w-4xl divide-y divide-ink/15 border-y border-ink/15 sm:mt-14">
          <RevenueLine who="The SME" what="Monthly subscription" />
          <RevenueLine who="Bank of Cyprus" what="Revenue share on loans and payments we originate" />
          <RevenueLine who="Jinius" what="Transaction fees on invoices, tenders and marketplace sales" />
        </ol>
        <Small className="mt-8">Households and staff use Pyxis free. They are the funnel.</Small>
      </>
    ),
    notes:
      "\"One SME pays us three ways: its subscription; a share of every Bank of Cyprus loan and payment Pyxis originates; and Jinius fees on what flows through its network. Households and staff are free, and they become the bank's next customers.\" Illustrative only, not a forecast (appendix slide): about €29 a month subscription, 10% of the bank's interest on loans we originate, 1% of Jinius marketplace volume, roughly €550 a year per SME like Maria.",
  },
  {
    id: "distribution",
    time: "3:05–3:20",
    body: (
      <>
        <Title>Our partners hand us our customers.</Title>
        <Funnel />
        <Lead className="mt-10">Every Pyxis action earns for BoC and Jinius, so they push it.</Lead>
      </>
    ),
    notes:
      "\"We don't buy customers one by one. Bank of Cyprus offers Pyxis to its business clients, Jinius to its network, and every SME invites its own staff to a free personal Pyxis and a BoC salary account. Because each action Pyxis takes is a loan, a payment or an invoice for them, our partners are our sales force.\"",
  },
  {
    id: "market",
    time: "3:20–3:35",
    body: (
      <>
        <Title>Cyprus first. Then Greece and the EU.</Title>
        <dl className="mt-10 grid gap-8 sm:mt-14 md:grid-cols-3 md:items-end">
          <Market n={FIG.smesCyprus} where="SMEs in Cyprus" size="text-[clamp(2.5rem,4.4vw,4rem)]" />
          <Market n={FIG.smesGreece} where="in Greece" size="text-[clamp(2.75rem,5.2vw,4.75rem)] whitespace-nowrap" />
          <Market n={FIG.smesEu} where="in the EU" size="text-[clamp(3rem,6vw,5.5rem)] whitespace-nowrap" />
        </dl>
        <Lead>The same rails everywhere: open banking (PSD2) and EU e‑invoicing.</Lead>
        <Small className="mt-6">European Commission, SME Performance Review 2024 (2023 estimates).</Small>
      </>
    ),
    notes:
      "\"There are 64,586 SMEs in Cyprus; they employ 82.7% of people in the non-financial business economy, and 93% are micro businesses. Greece has 780,630, the EU 25.8 million. Every EU bank must open its accounts through PSD2, and the EU's e-invoicing rules (VAT in the Digital Age) arrive in 2030, so the playbook travels: one bank and one invoicing network per country.\" Sources: EC SME Performance Review 2024, country fact sheets for Cyprus (docsroom 60558), Greece (60566) and EU27 (61039); 2023 JRC estimates for the non-financial business economy. Cyprus: 64,586 SMEs, 92.8% micro, 82.7% of employment, 76.9% of value added.",
  },
  {
    id: "now",
    time: "3:35–3:48",
    body: (
      <>
        <Title>Why now.</Title>
        <div className="mt-10 grid gap-8 sm:mt-12 md:grid-cols-3">
          <NowItem t="Open banking works" d="18 Bank of Cyprus sandbox endpoints already run live" />
          <NowItem t="E‑invoicing by law" d="EU rules from 2030 make e-invoicing the norm for B2B" />
          <NowItem t="AI can act" d="Not just answer: prepare the payment, wait for a yes" />
        </div>
        <Small className="mt-12 border-t border-ink/15 pt-8">Built this week: web app, iOS app, bank and Jinius portals. Next:</Small>
        <ol className="mt-4 grid gap-4 text-lg sm:grid-cols-3 sm:text-xl">
          <Road n={1} t="SME pilot" />
          <Road n={2} t="Live Jinius API" />
          <Road n={3} t="Every BoC business client" />
        </ol>
      </>
    ),
    notes:
      "\"Three things just changed. Open banking works: eighteen Bank of Cyprus sandbox endpoints already run live (consent, accounts, statements, signed mass payments, payroll, bills, standing orders, funds check). EU rules make e-invoicing the norm for B2B from 2030. And AI can now act, safely, behind an approval. This week I built the web app, the iOS app and portals for the bank and Jinius. Next: a pilot with Nicosia SMEs, the live Jinius API, then every BoC business client.\"",
  },
  {
    id: "close",
    tone: "dark",
    time: "3:48–4:00",
    body: (
      <>
        <IngotMark tone="dark" className="mb-10 size-16 sm:size-20" />
        <Display className="max-w-5xl">Maria found out in November, not February.</Display>
        <Lead className="max-w-4xl">
          Now imagine every SME in Cyprus with a CFO, and a bank and Jinius growing with them.
        </Lead>
        <Founder />
      </>
    ),
    notes:
      "Say the slide. Pause. \"Thank you. I'm Andrew Ttofi, founder of Nepheli Consulting and a platform engineer. I build systems that stay up, and I built Pyxis on my own, this week, on the real Bank of Cyprus and Jinius APIs. I'd love your questions.\" The appendix follows this slide.",
  },
  {
    id: "appendix",
    tone: "dark",
    appendix: true,
    time: "Q&A",
    body: (
      <>
        <Display>Appendix</Display>
        <Lead>Unit economics, trust, Smart Nicosia, the hackathon criteria, positioning.</Lead>
      </>
    ),
    notes: "Backup slides for questions. Home jumps to the hook, End to the close.",
  },
  {
    id: "unit-economics",
    appendix: true,
    time: "Q&A",
    body: (
      <>
        <Title>Unit economics, per SME, a year (illustrative)</Title>
        <Small className="mt-3">Illustrative assumptions, not a forecast. Bank and Jinius figures from the demo bakery.</Small>
        <table className="mt-8 w-full max-w-4xl text-left text-base sm:text-lg">
          <tbody>
            {[
              ["Subscription", "€29 a month", "€348"],
              ["Share of BoC interest on loans we originate", "10% of ≈ €410 (year one)", "€41"],
              ["Jinius fees on marketplace sales", "1% of €9,900", "€99"],
              ["Revenue per SME", "", "≈ €490"],
              ["Cost to acquire", "Partner channels, no paid ads", "Low"],
              ["Illustration: 1,000 BoC business clients", "", "≈ €0.49 million"],
            ].map(([k, how, v], idx, all) => (
              <tr key={k} className={cn("border-t border-ink/15", idx === 3 || idx === all.length - 1 ? "font-semibold" : "")}>
                <th className="py-3 pr-4 align-top font-[inherit]">{k}</th>
                <td className="py-3 pr-4 align-top opacity-70">{how}</td>
                <td className="py-3 text-right align-top tabular-nums">{v}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </>
    ),
    notes:
      "Every number here is an assumption to discuss, not a forecast. The demo bakery: €7,500 of BoC lending (€6,500 oven + €1,000 bridge), €995 interest over the loans' full terms (≈ €410 in year one), €9,900 marketplace sales (our assumption). Without the agents' plan the bridge would have been €5,500: the free fixes come first, so the bank lends less at lower risk.",
  },
  {
    id: "trust",
    appendix: true,
    time: "Q&A",
    body: (
      <>
        <Title>An AI that moves money has to earn trust</Title>
        <ul className="mt-10 max-w-4xl space-y-5 text-[clamp(1.125rem,1.9vw,1.625rem)] leading-snug">
          <li><b>A yes for every action.</b> Agents propose; nothing moves without the owner&rsquo;s tap.</li>
          <li><b>Append-only audit log,</b> enforced by the database.</li>
          <li><b>Open Banking consent,</b> revocable in one click; no bank tokens stored.</li>
          <li><b>Partner APIs with keys</b> for the bank and Jinius portals.</li>
        </ul>
      </>
    ),
    notes: "Details in docs/security.md. Every forecast item shows its source, so every number is explainable.",
  },
  {
    id: "city",
    appendix: true,
    time: "Q&A",
    body: (
      <>
        <Title>Smart Nicosia: city data that moves money</Title>
        <ul className="mt-10 max-w-4xl space-y-5 text-[clamp(1.125rem,1.9vw,1.625rem)] leading-snug">
          <li><b>Roadworks, priced.</b> Moving the Onasagorou works to mid-February leaves 8 businesses short of their safety cushion instead of 13.</li>
          <li><b>Footfall in the forecast.</b> Events, car parks and road closures adjust expected sales.</li>
          <li><b>Open data.</b> nicosia.org.cy and traffic4cyprus.org.cy (CC BY 4.0); streets under 5 businesses never shown.</li>
        </ul>
      </>
    ),
    notes: "For the Nicosia Municipality prize. Bridge financing for the street drops from €10,500 to €7,000 in the roadworks simulator.",
  },
  {
    id: "criteria",
    appendix: true,
    time: "Q&A",
    body: (
      <>
        <Title>The eleven criteria</Title>
        <table className="mt-6 w-full max-w-5xl text-left text-sm sm:text-base">
          <tbody>
            {[
              ["Goals and specifications", "SMEs, open banking, RegTech, smart city, AI"],
              ["Value chain", "SME, Bank of Cyprus, Jinius, staff and households all gain"],
              ["Complementarity", "Open REST API; other services plug into the assistant"],
              ["Social media and open APIs", "BoC PSD2 and B2B, Jinius, JCC, Nicosia data; share to WhatsApp and Viber"],
              ["Innovation", "A CFO that acts, with approval, in Greek, by voice"],
              ["Technical soundness", "Live sandbox calls, signed mass payments, automated tests"],
              ["Data visualisation", "Forecast and growth charts, each with a table view"],
              ["Interdisciplinary", "Statistics, behavioural finance, urban data, tax, accessibility"],
              ["Feasibility", "Built on BoC's API store; deploy ready"],
              ["Commercial potential", "Three revenue lines, partner distribution"],
              ["Social impact", "Keeps SMEs alive; voice and plain Greek for older owners"],
            ].map(([k, v], idx) => (
              <tr key={k} className="border-t border-ink/15">
                <th className="py-2 pr-6 align-top font-semibold sm:whitespace-nowrap">
                  <span className="mr-2 tabular-nums opacity-50">{idx + 1}</span>
                  {k}
                </th>
                <td className="py-2 opacity-80">{v}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </>
    ),
    notes: "The eleven criteria from the Terms, section 9, in their order. Leave on screen during Q&A if asked.",
  },
  {
    id: "positioning",
    appendix: true,
    time: "Q&A",
    body: (
      <>
        <Title>Where Pyxis sits</Title>
        <table className="mt-8 w-full max-w-5xl text-left text-base sm:text-lg">
          <thead>
            <tr className="text-sm opacity-60 sm:text-base">
              <th className="pb-3 pr-4 font-normal" scope="col"><span className="sr-only">Who</span></th>
              <th className="pb-3 pr-4 font-normal" scope="col">Sees ahead</th>
              <th className="pb-3 pr-4 font-normal" scope="col">Acts</th>
              <th className="pb-3 font-normal" scope="col">Funds growth</th>
            </tr>
          </thead>
          <tbody>
            {[
              ["Accounting software", "No: looks back", "No", "No"],
              ["Bank apps", "No: today's balance", "Payments only", "Loan forms"],
              ["Cash-flow forecasting tools", "Yes", "No", "No"],
              ["Pyxis", "75 days", "With a yes", "BoC and Jinius, built in"],
            ].map(([k, ...v], idx) => (
              <tr key={k} className={cn("border-t border-ink/15", idx === 3 && "font-semibold text-verdigris-deep")}>
                <th className="py-3 pr-4 align-top font-[inherit]" scope="row">{k}</th>
                {v.map((c, j) => (
                  <td key={j} className="py-3 pr-4 align-top">{c}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </>
    ),
    notes:
      "Accounting tools record the past; bank apps show today; forecasting tools stop at the chart. Pyxis is the only one that sees ahead, acts behind an approval and is wired into the bank's lending and Jinius's network, which is also our moat: the partners distribute it.",
  },
];

/** The February squeeze: a profitable business dips below zero when three payments collide. */
function TimingChart() {
  // Cash path 1 Nov → 1 Mar in a 1000-wide box (250 per month); zero line at y=220; the low is mid-February.
  const path =
    "M0 130 C90 120 150 70 250 75 C330 80 370 140 450 135 C530 130 600 140 660 175 C720 215 760 290 810 292 C860 294 890 230 930 185 C960 150 980 135 1000 130";
  const marks = [
    { x: 700, label: "VAT" },
    { x: 760, label: "Big supplier order" },
    { x: 820, label: "Late payers" },
  ];
  return (
    <figure className="mt-10 w-full max-w-5xl sm:mt-14">
      <svg viewBox="0 0 1000 384" role="img" aria-label="Cash dips below zero in mid-February, when VAT, a big supplier order and late payers collide." className="w-full">
        <defs>
          <clipPath id="below-zero">
            <rect x="0" y="220" width="1000" height="164" />
          </clipPath>
        </defs>
        <line x1="0" x2="1000" y1="220" y2="220" stroke="currentColor" strokeOpacity={0.25} strokeDasharray="4 6" />
        <text x="0" y="246" fontSize="18" fill="currentColor" opacity={0.55}>€0</text>
        <path d={path} fill="none" stroke="var(--verdigris-deep)" strokeWidth={6} strokeLinecap="round" />
        <path d={path} fill="none" stroke="var(--copper)" strokeWidth={6} strokeLinecap="round" clipPath="url(#below-zero)" />
        {marks.map((m, k) => (
          <g key={m.label}>
            <line x1={m.x} x2={m.x} y1={18 + k * 34} y2={196} stroke="currentColor" strokeOpacity={0.3} />
            <text x={m.x - 8} y={32 + k * 34} textAnchor="end" fontSize="22" fontWeight={600} fill="currentColor">{m.label}</text>
          </g>
        ))}
        <circle cx="810" cy="292" r="9" fill="var(--copper)" />
        <text x="796" y="336" textAnchor="end" fontSize="22" fill="var(--copper-deep)" fontWeight={600}>The owner finds out here</text>
        {["Nov", "Dec", "Jan", "Feb", "Mar"].map((m, k) => (
          <text key={m} x={k * 250} y="376" textAnchor={k === 0 ? "start" : k === 4 ? "end" : "middle"} fontSize="18" fill="currentColor" opacity={0.5}>{m}</text>
        ))}
      </svg>
    </figure>
  );
}

function Phones() {
  return (
    <div className="relative mx-auto flex w-full max-w-md justify-center gap-4 lg:max-w-none">
      {[
        { src: "/pitch/home.png", alt: "Pyxis Home: your cash is fine until 11 February, then you run short by €4,607; 5 decisions wait for your yes." },
        { src: "/pitch/funding.png", alt: "Cash or loan? Pyxis suggests financing the oven and keeping the cash working: €534 more by year end." },
      ].map((s, k) => (
        <div
          key={s.src}
          className={cn(
            "relative aspect-[420/820] w-1/2 max-w-[15rem] overflow-hidden rounded-[1.75rem] border-[6px] border-ink bg-white shadow-[0_24px_60px_-28px_rgb(11_42_48/0.55)]",
            k === 1 && "mt-12",
          )}
        >
          <Image src={s.src} alt={s.alt} width={840} height={1800} sizes="240px" className="h-full w-full object-cover object-top" priority />
        </div>
      ))}
    </div>
  );
}

/** The founder, on the close slide: a face and a name to go with the questions. */
function Founder() {
  return (
    <figure className="mt-12 flex items-center gap-5 border-t border-white/15 pt-8 sm:mt-16">
      <Image src="/team/andrew.jpg" alt="Andrew Ttofi" width={160} height={240} sizes="80px" className="size-16 shrink-0 rounded-full object-cover object-top sm:size-20" />
      <figcaption>
        <p className="text-xl font-semibold sm:text-2xl">Andrew Ttofi</p>
        <p className="mt-1 text-base opacity-70 sm:text-lg">Founder · platform engineer, CEO of Nepheli Consulting · andrewtt.com</p>
      </figcaption>
    </figure>
  );
}

function ProofStep({ n, t, tone }: { n: string; t: string; tone: "warn" | "calm" | "good" }) {
  return (
    <li>
      <p
        className={cn(
          "text-[clamp(3rem,5.4vw,5rem)] leading-none font-bold whitespace-nowrap tabular-nums",
          tone === "warn" && "text-copper-light",
          tone === "calm" && "text-white",
          tone === "good" && "text-sea",
        )}
      >
        {n}
      </p>
      <p className="mt-4 max-w-xs text-lg leading-snug opacity-80 sm:text-xl">{t}</p>
    </li>
  );
}

function Winner({ who, n, label, more }: { who: string; n: string; label: string; more: string[] }) {
  return (
    <div className="border-t-[3px] border-copper pt-5">
      <h3 className="text-xl font-semibold sm:text-2xl">{who}</h3>
      <p className="mt-5 text-[clamp(2.5rem,4.4vw,4rem)] leading-none whitespace-nowrap font-bold text-verdigris-deep tabular-nums">{n}</p>
      <p className="mt-2 text-lg leading-snug">{label}</p>
      <ul className="mt-5 space-y-1.5 text-base opacity-70 sm:text-lg">
        {more.map((m) => (
          <li key={m}>{m}</li>
        ))}
      </ul>
    </div>
  );
}

function RevenueLine({ who, what }: { who: string; what: string }) {
  return (
    <li className="grid gap-1 py-6 sm:grid-cols-[14rem_1fr] sm:items-baseline sm:gap-8">
      <span className="text-lg font-semibold text-copper-deep sm:text-xl">{who}</span>
      <span className="text-[clamp(1.375rem,2.4vw,2.25rem)] leading-tight font-semibold">{what}</span>
    </li>
  );
}

/** Partners bring customers in; Pyxis turns each into business for them. */
function Funnel() {
  const sources = ["Bank of Cyprus business clients", "The Jinius network", "Every SME brings its staff"];
  return (
    <div className="mt-10 flex max-w-5xl flex-col gap-6 sm:mt-14 md:flex-row md:items-center md:gap-10">
      <ul className="w-full max-w-md space-y-3">
        {sources.map((s) => (
          <li key={s} className="rounded-full border border-ink/20 bg-white px-6 py-3 text-lg font-semibold sm:text-xl">
            {s}
          </li>
        ))}
      </ul>
      <svg viewBox="0 0 80 120" aria-hidden className="mx-auto h-16 w-auto rotate-90 text-verdigris md:h-28 md:rotate-0">
        <path d="M4 14 C40 14 40 60 72 60 M4 60 H72 M4 106 C40 106 40 60 72 60" fill="none" stroke="currentColor" strokeWidth={3} />
        <path d="M62 52 L74 60 L62 68" fill="none" stroke="currentColor" strokeWidth={3} strokeLinejoin="round" />
      </svg>
      <div className="flex items-center gap-4 rounded-2xl bg-ink px-8 py-6 text-white">
        <Logo tone="dark" size={48} />
      </div>
    </div>
  );
}

function Market({ n, where, size }: { n: string; where: string; size: string }) {
  return (
    <div>
      <dt className="sr-only">{where}</dt>
      <dd className={cn("leading-none font-bold text-verdigris-deep tabular-nums", size)}>{n}</dd>
      <dd className="mt-3 text-lg sm:text-xl">{where}</dd>
    </div>
  );
}

function NowItem({ t, d }: { t: string; d: string }) {
  return (
    <div>
      <h3 className="text-[clamp(1.5rem,2.4vw,2.25rem)] leading-tight font-bold">{t}</h3>
      <p className="mt-2 max-w-xs text-lg leading-snug opacity-70">{d}</p>
    </div>
  );
}

function Road({ n, t }: { n: number; t: string }) {
  return (
    <li className="flex items-baseline gap-3 font-semibold">
      <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-verdigris-deep text-base text-white">{n}</span>
      {t}
    </li>
  );
}

const MAIN = slides.filter((s) => !s.appendix).length;
const CLOSE = slides.findIndex((s) => s.id === "close");

export function Deck() {
  const [i, setI] = useState(0);
  const [notes, setNotes] = useState(false);
  const go = useCallback((d: number) => setI((v) => Math.min(slides.length - 1, Math.max(0, v + d))), []);

  useEffect(() => {
    const fromHash = Number(window.location.hash.replace("#", "")) - 1;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- restore slide from URL once
    if (fromHash > 0 && fromHash < slides.length) setI(fromHash);
    const onKey = (e: KeyboardEvent) => {
      if (["ArrowRight", "PageDown", " "].includes(e.key)) {
        e.preventDefault();
        go(1);
      }
      if (["ArrowLeft", "PageUp"].includes(e.key)) {
        e.preventDefault();
        go(-1);
      }
      if (e.key === "n") setNotes((v) => !v);
      if (e.key === "Home") setI(0);
      if (e.key === "End") setI(CLOSE);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go]);

  useEffect(() => {
    window.history.replaceState(null, "", `#${i + 1}`);
  }, [i]);

  const s = slides[i];
  const dark = s.tone === "dark";
  const appendixNo = i - MAIN;
  return (
    <main
      data-slide-count={slides.length}
      className={cn("relative flex min-h-dvh flex-col transition-colors", dark ? "bg-ink text-white" : "bg-background text-ink")}
    >
      <section
        aria-roledescription="slide"
        aria-label={s.appendix ? `Appendix ${appendixNo + 1}` : `${i + 1} of ${MAIN}`}
        className="mx-auto flex w-full max-w-6xl flex-1 flex-col justify-center px-6 py-14 sm:px-12"
      >
        {s.body}
      </section>
      {notes && (
        <aside className="mx-6 mb-4 rounded-md bg-carob-soft p-4 text-sm leading-relaxed text-ink sm:mx-12 sm:text-base">
          <b className="tabular-nums">{s.time}</b> {s.notes}
        </aside>
      )}
      <nav className="flex items-center justify-between gap-4 px-6 py-4 text-sm sm:px-12">
        <span className="tabular-nums opacity-60">{s.appendix ? (appendixNo === 0 ? "Appendix" : `Appendix ${appendixNo}`) : `${i + 1} / ${MAIN}`}</span>
        <div className="flex items-center gap-2">
          <button type="button" onClick={() => setNotes((v) => !v)} aria-pressed={notes} className="rounded px-3 py-1.5 opacity-70 hover:opacity-100">
            Notes
          </button>
          <button type="button" aria-label="Previous slide" onClick={() => go(-1)} disabled={i === 0} className="rounded px-3 py-1.5 opacity-70 hover:opacity-100 disabled:opacity-30">
            ←
          </button>
          <button type="button" aria-label="Next slide" onClick={() => go(1)} disabled={i === slides.length - 1} className="rounded px-3 py-1.5 opacity-70 hover:opacity-100 disabled:opacity-30">
            →
          </button>
        </div>
      </nav>
      {!s.appendix && (
        <div className="absolute inset-x-0 bottom-0 h-1 bg-current/10">
          <div className="h-1 bg-verdigris transition-all" style={{ width: `${((i + 1) / MAIN) * 100}%` }} />
        </div>
      )}
    </main>
  );
}
