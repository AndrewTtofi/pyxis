"use client";

import Image from "next/image";
import { useCallback, useEffect, useState } from "react";

import { Logo } from "@/components/brand/logo";
import { cn } from "@/lib/utils";

/*
 * The pitch, in the organisers' structure (Pitching Template): 4 minutes INCLUDING questions, so about
 * 3 minutes of talk with the live demo in the middle; problem, solution + challenge, goal/audience/business
 * model, what was built during the hackathon, demo, close. No team slide (their rule). Appendix for Q&A.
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
  bridgeWithout: "€5,500",
  perSme: "€490",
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
    time: "0:00–0:15",
    body: (
      <div className="grid items-center gap-8 lg:grid-cols-[1.35fr_0.65fr]">
        <div>
          <Logo tone="dark" size={48} className="mb-12 sm:mb-16" />
          <Display className="max-w-5xl text-[clamp(2.4rem,4.9vw,4.75rem)] leading-[1.04]">
            Every SME in Cyprus has a bank.
            <span className="block text-sea">Almost none has a CFO.</span>
          </Display>
          <Small className="mt-12 opacity-70">IDEA Innovation Center, Nicosia · 29 November 2026</Small>
        </div>
        <Image
          src="/pitch/constellation.png"
          alt="The Pyxis constellation, the mariner's compass: alpha, beta and gamma Pyxidis in a compass ring"
          width={1400}
          height={1400}
          sizes="(min-width: 1024px) 30vw, 0px"
          className="mx-auto hidden h-auto w-full max-w-md lg:block"
          priority
        />
        <p className="text-center text-sm italic opacity-70 lg:col-start-2">
          It keeps ships on course. Pyxis keeps cash on course.
        </p>
      </div>
    ),
    notes:
      "Every SME in Cyprus has a bank. Almost none has a CFO. Pyxis is that CFO, built on Bank of Cyprus Open Banking and Jinius, and it earns money for the business, the bank and Jinius. (Only if you're ahead of time: \"Why Pyxis? It's the mariner's compass in the stars. It keeps ships on course; we keep cash on course.\")",
  },
  {
    id: "problem",
    time: "0:15–0:45",
    body: (
      <>
        <Title>SMEs don&rsquo;t run out of profit. They run out of timing.</Title>
        <TimingChart />
        <Small className="mt-2">
          {FIG.smesCyprus} SMEs in Cyprus employ 82.7% of the people in its business economy. Almost none has a finance team.
        </Small>
      </>
    ),
    notes:
      "SMEs don't run out of profit. They run out of timing. Take a profitable bakery. In February, VAT, the quarterly flour order and two late payers land in the same week. The owner finds out when a payment bounces. The bank finds out last, when only expensive options are left. Cyprus has 64,586 of these firms, and hardly any has a finance team.",
  },
  {
    id: "solution",
    time: "0:45–1:15",
    body: (
      <div className="grid items-center gap-10 lg:grid-cols-[0.75fr_1.25fr]">
        <div>
          <Title>A CFO in your pocket.</Title>
          <ul className="mt-8 space-y-3 text-[clamp(1.25rem,2.3vw,2.125rem)] leading-tight font-semibold">
            <li>Sees cash problems 75 days ahead.</li>
            <li>Fixes them with your yes.</li>
            <li>Turns them into growth.</li>
          </ul>
          <p className="mt-8 text-[clamp(1.125rem,1.8vw,1.5rem)] leading-snug font-semibold text-copper-deep">
            Built for the SMEs and Open Banking challenge.
          </p>
          <Small className="mt-2">Also covers: AI, financial wellbeing, Smart Cities, RegTech.</Small>
        </div>
        <Phones />
      </div>
    ),
    notes:
      "Pyxis is a finance director in your pocket. Through Open Banking it reads the company's bank account, plus its invoices on Jinius, and spots cash problems seventy-five days ahead. Its AI helpers prepare the fix: chase late payers, time supplier payments, set VAT aside. Nothing moves until the owner says yes. Built for the SMEs and Open Banking challenge, and it touches four more.",
  },
  {
    id: "business",
    time: "1:15–1:55",
    body: (
      <>
        <Title>Goal, audience and business model.</Title>
        <p className="mt-6 max-w-4xl text-[clamp(1.125rem,1.9vw,1.6rem)] leading-snug">
          <b>Goal:</b> a CFO for every Bank of Cyprus business client. <b>Audience:</b> {FIG.smesCyprus} SMEs in Cyprus and
          their staff and households, then any EU bank and any sector. <b>Ready for Bank of Cyprus now:</b> only its published
          APIs, plus a partner API and portal for the bank and Jinius.
        </p>
        <div className="mt-8 grid gap-8 md:grid-cols-3">
          <Winner who="The SME" n={FIG.yearOne} label="more in year one, from one growth plan" earn="€29 a month" />
          <Winner who="Bank of Cyprus" n={FIG.bridge} label={`a well-timed bridge, not a ${FIG.bridgeWithout} rescue loan`} earn="10% of the interest on loans we originate" />
          <Winner who="Jinius" n={FIG.marketplace} label="marketplace sales from one bakery" earn="1% of those sales, from its fees" />
        </div>
        <p className="mt-8 text-[clamp(1.25rem,2.2vw,2rem)] font-bold">
          ≈ {FIG.perSme} per SME a year. <span className="font-normal opacity-70">Three parties gain; Pyxis earns from each.</span>
        </p>
      </>
    ),
    notes:
      "Our goal is a CFO for every business client of Bank of Cyprus. It runs only on the bank's published APIs, so the bank can switch it on now. Three winners, and we earn from each. Maria gains nineteen thousand euros in year one; she pays us twenty-nine euros a month. The bank doesn't have to turn down, or take a risk on, a five-and-a-half-thousand rescue loan. It lends a small, safe thousand-euro bridge at the right moment. Maria keeps her profit, grows, and comes back for a bigger loan to expand. The bank stops being just a lender and becomes a partner in something bigger. It shares ten percent of that interest with us. Jinius gains a merchant selling nearly ten thousand on its marketplace; it shares one percent of those sales. About four hundred and ninety euros a year per client.",
  },
  {
    id: "built",
    time: "1:55–2:15",
    body: (
      <>
        <Title>Built during the hackathon.</Title>
        <div className="mt-8 grid items-center gap-10 lg:grid-cols-[0.8fr_1.2fr]">
          <div>
            <ol className="space-y-3">
              {[
                ["Friday", "Idea, BoC sandbox connected, forecast, AI helpers"],
                ["Saturday", "Jinius, approvals and payments, web and iOS apps, partner portals"],
                ["Sunday", "Live payments on the sandbox, tests, monitoring, this pitch"],
              ].map(([when, what]) => (
                <li key={when} className="grid grid-cols-[6.5rem_1fr] gap-3 text-base sm:text-lg">
                  <span className="font-semibold text-copper-deep">{when}</span>
                  <span>{what}</span>
                </li>
              ))}
            </ol>
            <div className="mt-8 border-t border-ink/15 pt-6">
              <NowItem t="1,000" d="automated tests (API, browser, iOS), green on every push" />
            </div>
          </div>
          <SystemDiagram />
        </div>
        <Small className="mt-6">
          Next.js 16 and React 19, FastAPI and PostgreSQL, SwiftUI, Claude with tool use. Around it: Prometheus, Grafana and Elastic, CI on every push, Terraform for Azure.
        </Small>
      </>
    ),
    notes:
      "All of this was built here, on live APIs: eighteen Bank of Cyprus sandbox endpoints, the Jinius API and Nicosia open data. They power a web app, an iPhone app and two partner portals, built with Next.js, FastAPI, SwiftUI and Claude. About a thousand automated tests. Let me show you.",
  },
  {
    id: "demo",
    tone: "dark",
    time: "2:15–3:40",
    body: <DemoSlide />,
    notes:
      "[0:00, Home on both screens] This is Maria's bakery, on the web and on her iPhone. Her cash looks fine until the eleventh of February.\n[0:09, Cash flow] One day later, she's four thousand six hundred euros short. Her sales are growing. The problem is timing.\n[0:22, Approve all] Pyxis has a plan: remind the hotel, pay the flour mill later but on time, and batch the supplier payments. One tap approves it all, and the gap falls to six hundred and sixty-eight.\n[0:37, the bridge] To cover the rest, the bank offers a one-thousand-euro bridge loan. One more tap, and February is safe.\n[0:51, Now grow] Because the business is growing, Pyxis suggests more: a new oven, a Jinius shop and cheaper flour.\n[0:58, applied on the iPhone] Maria applies from her phone, and the laptop updates at once: nineteen thousand more in year one. The oven pays for itself in nine months.",
  },
  {
    id: "close",
    tone: "dark",
    time: "3:40–4:00",
    body: (
      <div className="grid items-center gap-8 lg:grid-cols-[1.35fr_0.65fr]">
        <div>
          <Logo tone="dark" size={44} className="mb-12 sm:mb-16" />
          <Display className="max-w-4xl">Every SME deserves a CFO.</Display>
          <Lead className="text-sea opacity-100">Pyxis gives them one. Thank you.</Lead>
        </div>
        <Image src="/pitch/constellation.png" alt="" width={1400} height={1400} sizes="(min-width: 1024px) 28vw, 0px" className="mx-auto hidden h-auto w-full max-w-sm opacity-70 lg:block" />
      </div>
    ),
    notes:
      "Maria found out in November, not February. Every SME deserves a CFO. Pyxis gives them one, and their bank and Jinius grow with them. It works for any lender in Europe and any sector, and we're ready to pilot with Nicosia's small businesses. Thank you.",
  },
  {
    id: "appendix",
    tone: "dark",
    appendix: true,
    time: "Q&A",
    body: (
      <>
        <Display>Appendix</Display>
        <Lead>The evaluation, criterion by criterion; unit economics, sales, trust, Smart Nicosia, market, positioning, roadmap.</Lead>
      </>
    ),
    notes:
      "(Only if a judge asks. Jump to the slide that matches the question.)",
  },
  {
    id: "eval-technology",
    appendix: true,
    time: "Q&A",
    body: (
      <EvalSlide
        title="Technology and integration"
        weight="40%"
        rows={[
          ["How complete?", "Every demo flow works end to end, on web and iOS at parity, plus BoC and Jinius portals. About 1,000 automated tests"],
          ["3rd-party systems", "Bank of Cyprus: 18 live sandbox endpoints. Jinius integration API. 6 Nicosia open-data feeds. JCC. Claude"],
          ["Functional features", "Forecast, 6 AI helpers, payments, payroll, VAT, reminders, loans, suppliers, inventory, staff, goals, transactions, city"],
          ["Business value", "Loans sized to the gap (12× cover), BoC payments and salary accounts, Jinius sales and instalments"],
          ["Different technologies", "One API for web, iOS and portals; monitoring, logs and Terraform deploy from one compose"],
          ["State of the art", "Next.js 16, React 19, FastAPI, PostgreSQL, SwiftUI, Claude tool use, OIDC, Prometheus, Grafana, Elastic, Terraform"],
        ]}
      />
    ),
    notes:
      "On technology: Pyxis is complete end to end, on the web and on the iPhone, with portals for the bank and for Jinius and about a thousand automated tests. It's integrated with eighteen live Bank of Cyprus sandbox endpoints, the Jinius integration API, Nicosia open data, JCC and Claude. And it's built on current technology: Next.js and React, FastAPI and PostgreSQL, SwiftUI, and Claude with tool use, with Prometheus, Grafana, Elastic and Terraform around it.",
  },
  {
    id: "eval-impact",
    appendix: true,
    time: "Q&A",
    body: (
      <EvalSlide
        title="Impact and business model"
        weight="40%"
        rows={[
          ["Can BoC apply it now?", "Yes: only its published APIs; a partner API with webhooks and a portal for BoC and Jinius; revocable consent; audit log; deploy-ready"],
          ["Fintech impact", "Warns 75 days ahead, fixes for free first, then lends what is left: the bridge falls from €5,500 to €1,000"],
          ["People and audience", "64,586 SMEs in Cyprus (82.7% of jobs), their staff and households; then Greece and the EU"],
          ["Thematic areas", "SMEs and Open Banking, AI, financial wellbeing, inclusive fintech (plain Greek, voice), Smart Cities, RegTech"],
          ["Complete proposal", "Business model and unit economics (≈ €490 per SME a year), distribution, market, trust, roadmap, working build"],
        ]}
      />
    ),
    notes:
      "Bank of Cyprus can apply it immediately: it uses only the bank's published APIs, and the bank and Jinius already have their own partner portal and API. The impact is earlier, smaller and safer lending. In our demo the bridge falls from five and a half thousand euros to one thousand, because the free fixes come first. It reaches 64,586 SMEs in Cyprus, their staff and their households, and then Greece and the rest of the EU.",
  },
  {
    id: "eval-innovation",
    appendix: true,
    time: "Q&A",
    body: (
      <EvalSlide
        title="Innovation"
        weight="20%"
        rows={[
          ["Why people keep using it", "It shows what it found you in euros, and what is still waiting. Free for staff and households, with partner perks"],
          ["New way to solve it", "A CFO that acts: the fix is prepared (payment, reminder, loan), nothing moves without a yes"],
          ["Combined technologies", "Bank data, e-invoicing, city open data and AI in one forecast that can pay, borrow and sell"],
          ["Open data and APIs", "BoC PSD2 and B2B, Jinius, 6 Nicosia CC BY feeds, JCC, EC statistics, our own open REST API and webhooks"],
          ["Other sectors", "Any SME sector, households, municipalities (roadworks timing); any EU bank via PSD2 and any e-invoicing network"],
        ]}
      />
    ),
    notes:
      "What's new is a CFO that acts. It doesn't stop at a chart: it prepares the payment, the reminder or the loan, and waits for a yes. It combines bank data, the e-invoicing network and city open data in one forecast. People keep using it because it shows, in euros, what it has found them. And it moves to any bank in the EU through Open Banking, and to any SME sector.",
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
      "Per SME, about four hundred and ninety euros a year: a twenty-nine-euro monthly subscription, a ten per cent share of the bank's interest on the loans we originate, and one per cent of Jinius marketplace sales. Acquisition is cheap, because Bank of Cyprus and Jinius distribute us. These are illustrative assumptions, not a forecast.",
  },
  {
    id: "sales",
    appendix: true,
    time: "Q&A",
    body: (
      <>
        <Title>Sales strategy: our partners sell for us</Title>
        <SalesSteps />
      </>
    ),
    notes:
      "We don't buy ads; the partners sell for us. First, a pilot: Bank of Cyprus relationship managers bring twenty Nicosia businesses, free for three months, and we measure the euros collected and the days of warning. Then the bank switches it on for business clients: seeing ahead is free, and the helpers that act cost twenty-nine euros a month. Jinius offers it to its invoicing network. Finally, it spreads by itself: every SME brings its staff to the personal side, and other European banks can offer it on the same Open Banking rails.",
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
    notes:
      "An AI that moves money has to earn trust. Every action is a proposal that needs the owner's yes. Every action is written to an audit log that the database won't let anyone change. Open Banking consent can be revoked in one click, and we never store the bank's tokens.",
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
          <li><b>Footfall in the forecast.</b> Events, car parks and road closures adjust expected sales; residents see fees, parking and weekend events.</li>
          <li><b>Open data.</b> nicosia.org.cy, traffic4cyprus.org.cy, the Met Department (CC BY 4.0); streets under 5 businesses never shown.</li>
        </ul>
      </>
    ),
    notes:
      "For Nicosia, city data moves money. Events, roadworks and car parks go into the forecast. The municipality can see what timing costs a street: moving the Onasagorou roadworks to mid-February leaves eight businesses short of their safety cushion instead of thirteen. It's all open data, and residents see their city fees, parking and weekend events too.",
  },
  {
    id: "market",
    appendix: true,
    time: "Q&A",
    body: (
      <>
        <Title>Cyprus first. Then Greece and the EU.</Title>
        <dl className="mt-10 grid gap-8 sm:mt-14 md:grid-cols-3 md:items-end">
          <Market n={FIG.smesCyprus} where="SMEs in Cyprus" size="text-[clamp(2.5rem,4.4vw,4rem)]" />
          <Market n={FIG.smesGreece} where="in Greece" size="text-[clamp(2.75rem,5.2vw,4.75rem)] whitespace-nowrap" />
          <Market n={FIG.smesEu} where="in the EU" size="text-[clamp(3rem,6vw,5.5rem)] whitespace-nowrap" />
        </dl>
        <Lead>The same rails everywhere: open banking (PSD2) and EU e‑invoicing. Our partners distribute us:</Lead>
        <Funnel />
        <Small className="mt-6">European Commission, SME Performance Review 2024 (2023 estimates).</Small>
      </>
    ),
    notes:
      "We start in Cyprus, with 64,586 SMEs, then Greece, with seven hundred and eighty thousand, and the EU, with almost twenty-six million. The rails are the same everywhere: Open Banking and e-invoicing are EU-wide. That means one bank partner and one invoicing network per country.",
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
      "Accounting software looks back. Bank apps show today's balance. Forecasting tools stop at a chart. Pyxis sees seventy-five days ahead, acts with a yes, and is wired into the bank's lending and Jinius's network. That's also our moat: the partners distribute it.",
  },
  {
    id: "roadmap",
    appendix: true,
    time: "Q&A",
    body: (
      <>
        <Title>Roadmap</Title>
        <RoadmapTimeline />
      </>
    ),
    notes:
      "Next month we finish what the demo implies on real data. In the first quarter, a pilot with twenty Nicosia businesses on their real accounts. Then lock-screen approvals and VAT returns, real lending decisions through the bank, and by the end of 2027 every Bank of Cyprus business client.",
  },
  {
    id: "roadmap-board",
    appendix: true,
    time: "Q&A",
    body: (
      <>
        <Title>Done and next, on GitHub</Title>
        <Image
          src="/pitch/roadmap-board.jpg"
          alt="The Pyxis roadmap project on GitHub: a board with a column of work built during the hackathon, then columns for Phase 0 to Phase 4"
          width={1532}
          height={384}
          className="mt-6 h-auto w-full rounded-xl border border-ink/15"
        />
        <Small className="mt-3 opacity-70">The Pyxis roadmap project: 16 items built during the hackathon, 26 planned, each one a GitHub issue.</Small>
      </>
    ),
    notes:
      "Every item is a GitHub issue. Sixteen were built during these three days; twenty-six are planned, grouped by phase.",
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
  // The real apps on real devices: the web app on a MacBook and the iOS app on an iPhone (transparent PNG).
  return (
    <Image
      src="/pitch/web-and-iphone.png"
      alt="Pyxis Home on the web and on the iPhone: cash is fine until 11 February, then €4,607 short; 5 decisions wait for a yes."
      width={2511}
      height={1560}
      sizes="(min-width: 1024px) 60vw, 100vw"
      className="h-auto w-full"
      priority
    />
  );
}

/**
 * The demo slot: the side-by-side web + iPhone video (local file, kept out of git), playing muted as soon as
 * the slide shows. Without the file (a fresh clone) the slide falls back to the three numbers.
 */
function DemoSlide() {
  const [video, setVideo] = useState(true);
  if (video) {
    return (
      <figure className="mx-auto w-full max-w-5xl">
        <video
          src="/pitch/demo.mp4"
          poster="/pitch/demo-poster.jpg"
          autoPlay
          muted
          playsInline
          controls
          onError={() => setVideo(false)}
          className="aspect-video w-full rounded-2xl bg-black shadow-[0_24px_60px_-28px_rgb(0_0_0/0.6)]"
          aria-label="Demo: Maria's bakery on the web and on her iPhone, side by side"
        />
        <figcaption className="mt-4 text-center text-base opacity-70">
          −{FIG.gap} on {FIG.gapDate} → €0 with a {FIG.bridge} bridge → {FIG.yearOne} in year one. The oven pays for itself in {FIG.payback}.
        </figcaption>
      </figure>
    );
  }
  return (
    <>
      <Small className="opacity-70">Live demo: Maria&rsquo;s bakery, Nicosia</Small>
      <ol className="mt-8 grid gap-10 sm:mt-12 lg:grid-cols-[1.1fr_0.8fr_1.1fr] lg:gap-10">
        <ProofStep n={`−${FIG.gap}`} tone="warn" t={`short on ${FIG.gapDate}. Pyxis saw it in November.`} />
        <ProofStep n="€0" tone="calm" t={`gap left after free fixes and a ${FIG.bridge} bridge.`} />
        <ProofStep n={FIG.yearOne} tone="good" t="in year one: an oven on a BoC loan, a Jinius shop, cheaper flour." />
      </ol>
      <Lead className="mt-12 text-white sm:mt-16">The oven pays for itself in {FIG.payback}.</Lead>
    </>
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

/** What a party gains (the big number), then what Pyxis earns from it. */
function Winner({ who, n, label, earn }: { who: string; n: string; label: string; earn: string }) {
  return (
    <div className="border-t-[3px] border-copper pt-5">
      <h3 className="text-xl font-semibold sm:text-2xl">{who}</h3>
      <p className="mt-5 text-[clamp(2.5rem,4.4vw,4rem)] leading-none whitespace-nowrap font-bold text-verdigris-deep tabular-nums">{n}</p>
      <p className="mt-2 text-lg leading-snug">{label}</p>
      <p className="mt-5 text-base sm:text-lg">
        <span className="font-semibold text-copper-deep">We earn: </span>
        <span className="opacity-80">{earn}</span>
      </p>
    </div>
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

/** One evaluation criterion: each of the organisers' questions with Pyxis's answer. */
function EvalSlide({ title, weight, rows }: { title: string; weight: string; rows: [string, string][] }) {
  return (
    <>
      <Title>
        {title} <span className="text-copper-deep">{weight}</span>
      </Title>
      <table className="mt-8 w-full max-w-5xl text-left text-base sm:text-lg">
        <tbody>
          {rows.map(([q, a]) => (
            <tr key={q} className="border-t border-ink/15">
              <th scope="row" className="py-2.5 pr-6 align-top font-semibold sm:w-64">{q}</th>
              <td className="py-2.5 align-top opacity-80">{a}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

/** What Pyxis connects to -> the Pyxis platform -> what is built on it. */
function SystemDiagram() {
  const src = [
    ["Bank of Cyprus", "18 live sandbox endpoints"],
    ["Jinius", "integration API"],
    ["Nicosia open data", "6 feeds"],
    ["JCC", "card payments"],
    ["Claude", "assistant, tool use"],
  ];
  const out = [
    ["Web app", "Greek and English"],
    ["iPhone app", "SwiftUI"],
    ["BoC and Jinius portals", "partner API + webhooks"],
  ];
  const Box = ({ t, d, tone }: { t: string; d: string; tone: "in" | "out" }) => (
    <li className={cn("rounded-xl border px-4 py-2.5", tone === "in" ? "border-ink/15 bg-white" : "border-transparent bg-accent")}>
      <p className="text-base font-semibold leading-tight">{t}</p>
      <p className="text-sm opacity-70">{d}</p>
    </li>
  );
  return (
    <figure aria-label="Pyxis connects Bank of Cyprus, Jinius, Nicosia open data, JCC and Claude, and serves a web app, an iPhone app and partner portals" className="grid min-w-0 grid-cols-1 items-center gap-3 sm:grid-cols-[1fr_auto_0.9fr_auto_1fr]">
      <ul className="space-y-2">{src.map(([t, d]) => <Box key={t} t={t} d={d} tone="in" />)}</ul>
      <span aria-hidden className="text-center text-2xl opacity-40"><span className="sm:hidden">↓</span><span className="hidden sm:inline">→</span></span>
      <div className="rounded-2xl bg-ink px-5 py-6 text-white">
        <p className="text-xl font-bold">Pyxis</p>
        <p className="mt-1 text-sm opacity-80">forecast · 6 AI helpers · approvals · audit log</p>
      </div>
      <span aria-hidden className="text-center text-2xl opacity-40"><span className="sm:hidden">↓</span><span className="hidden sm:inline">→</span></span>
      <ul className="space-y-3">{out.map(([t, d]) => <Box key={t} t={t} d={d} tone="out" />)}</ul>
    </figure>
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
        <span className="tabular-nums opacity-60">
          Pyxis · BoC Fintech Hackathon 7.0 <span className="mx-2">·</span>
          {s.appendix ? (appendixNo === 0 ? "Appendix" : `Appendix ${appendixNo}`) : `${i + 1} / ${MAIN}`}
        </span>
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

const ROADMAP: { phase: string; when: string; from: number; to: number; what: string; done?: boolean }[] = [
  { phase: "Built", when: "27–29 Nov 2026", from: 0, to: 0, what: "Live BoC sandbox and Jinius, web and iPhone, six AI helpers", done: true },
  { phase: "Follow-through", when: "Dec 2026", from: 0, to: 1, what: "Jinius on real documents, JCC test pay links" },
  { phase: "Pilot", when: "Q1 2027", from: 1, to: 4, what: "20 Nicosia businesses, logins and roles, production PSD2" },
  { phase: "Product", when: "Q2 2027", from: 4, to: 7, what: "Lock-screen approvals, VAT returns, an accountant view" },
  { phase: "Bank integration", when: "Q3 2027", from: 7, to: 10, what: "Real BoC lending decisions, 1bank signing for batches" },
  { phase: "Scale", when: "Q4 2027", from: 10, to: 13, what: "Every BoC business client, more Cypriot cities" },
];

/** The phases on a Dec 2026 → Dec 2027 track (13 months); the hackathon is a dot at the start. */
function RoadmapTimeline() {
  const pct = (m: number) => `${(m / 13) * 100}%`;
  return (
    <figure aria-label="Roadmap from the hackathon in November 2026 to every BoC business client by December 2027" className="mt-8 w-full max-w-6xl">
      <ol className="space-y-4">
        {ROADMAP.map((r) => (
          <li key={r.phase} className="grid grid-cols-1 items-center gap-x-6 gap-y-1 sm:grid-cols-[10rem_minmax(0,1fr)_minmax(0,1.3fr)]">
            <div>
              <div className={cn("text-lg font-semibold", r.done && "text-verdigris-deep")}>{r.phase}</div>
              <div className="text-sm opacity-60">{r.when}</div>
            </div>
            <div aria-hidden className="relative hidden h-4 rounded-full bg-ink/10 sm:block">
              {r.done ? (
                <span className="absolute top-1/2 size-4 -translate-y-1/2 rounded-full bg-verdigris-deep" style={{ left: 0 }} />
              ) : (
                <span className="absolute inset-y-0 rounded-full bg-copper" style={{ left: pct(r.from), width: pct(r.to - r.from) }} />
              )}
            </div>
            <p className="text-base sm:text-lg">{r.what}</p>
          </li>
        ))}
      </ol>
      <div aria-hidden className="mt-3 hidden grid-cols-[10rem_minmax(0,1fr)_minmax(0,1.3fr)] gap-x-6 text-sm opacity-60 sm:grid">
        <span />
        <div className="flex justify-between"><span>Dec 2026</span><span>Dec 2027</span></div>
        <span />
      </div>
    </figure>
  );
}

const SALES: { step: string; when: string; who: string; what: string }[] = [
  { step: "Pilot", when: "Q1 2027", who: "BoC relationship managers", what: "20 Nicosia businesses, free for 3 months. We measure € collected and days of warning." },
  { step: "Bundle", when: "2027", who: "Bank of Cyprus and Jinius", what: "Seeing ahead is free for every BoC business client; the helpers that act are €29 a month." },
  { step: "Spread", when: "2028", who: "Staff and other banks", what: "Each SME brings its staff to the personal side; other EU banks offer it on the same rails." },
];

/** Go-to-market in three steps: pilot, bundle, spread. */
function SalesSteps() {
  return (
    <ol className="mt-8 grid max-w-6xl gap-4 sm:grid-cols-3">
      {SALES.map((r, k) => (
        <li key={r.step} className="rounded-2xl border border-ink/15 bg-white p-6">
          <div className="flex items-baseline justify-between gap-3">
            <span className="text-2xl font-semibold text-verdigris-deep">
              {k + 1}. {r.step}
            </span>
            <span className="text-sm opacity-60">{r.when}</span>
          </div>
          <p className="mt-3 font-semibold">{r.who}</p>
          <p className="mt-2 text-base sm:text-lg">{r.what}</p>
        </li>
      ))}
    </ol>
  );
}
