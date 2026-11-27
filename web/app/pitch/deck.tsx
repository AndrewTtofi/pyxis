"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { cn } from "@/lib/utils";

type Slide = { id: string; dark?: boolean; body: React.ReactNode; notes: string };

const Big = ({ children, className }: { children: React.ReactNode; className?: string }) => (
  <h1 className={cn("headline-flair text-4xl leading-[1.08] font-bold sm:text-6xl lg:text-7xl", className)}>{children}</h1>
);
const H = ({ children }: { children: React.ReactNode }) => (
  <h2 className="headline-flair text-3xl leading-tight font-bold sm:text-5xl">{children}</h2>
);
const Lead = ({ children, className }: { children: React.ReactNode; className?: string }) => (
  <p className={cn("mt-6 max-w-3xl text-lg leading-relaxed opacity-80 sm:text-2xl", className)}>{children}</p>
);

const slides: Slide[] = [
  {
    id: "title",
    dark: true,
    body: (
      <>
        <p className="text-lg font-semibold text-sea sm:text-xl">Pyxis (πυξίς): the compass for your money</p>
        <Big className="mt-4 max-w-5xl">Maria found out in December, not February.</Big>
        <Lead>Pyxis turns a cash squeeze into growth the bank funds: an AI finance team for every Cypriot small business that sees the crunch 60 days early, closes it, and then shows how a Bank of Cyprus loan pays for itself.</Lead>
      </>
    ),
    notes: "Open with the close line, then tell the story that earns it. Introduce yourself and the team in one sentence.",
  },
  {
    id: "problem",
    body: (
      <>
        <H>Small businesses run Cyprus. They find out about cash problems when a payment bounces.</H>
        <div className="mt-10 grid max-w-5xl gap-8 sm:grid-cols-3">
          <Fact n="84%" label="of private-sector jobs in Cyprus are in SMEs" source="EC SBA Fact Sheet Cyprus, 2018" />
          <Fact n="95%" label="of Cypriot firms are micro businesses with fewer than 10 people" source="Cyprus PIO, 2021" />
          <Fact n="0" label="of them have a CFO. The owner is the finance team, after closing time." source="" />
        </div>
      </>
    ),
    notes:
      "Business lead: confirm the 84% and 95% against the latest SBA country sheet / CYSTAT before the pitch. Point: VAT on the 10th, the 13th salary in December and late-paying customers collide, and nobody sees it coming.",
  },
  {
    id: "solution",
    body: (
      <>
        <H>See the gap early. Then close it.</H>
        <ol className="mt-10 grid max-w-5xl gap-x-10 gap-y-6 text-lg sm:grid-cols-2 sm:text-xl">
          <Step n={1} t="Connect in 60 seconds" d="Bank of Cyprus via Open Banking (PSD2) and Jinius invoices." />
          <Step n={2} t="Cash-flow crystal ball" d="90 days ahead, with the shortfall marked in red and every euro explained." />
          <Step n={3} t="Autopilot agents" d="Chase invoices, time supplier payments, set aside VAT. One tap to approve." />
          <Step n={4} t="Just-in-time financing" d="If a gap remains, Bank of Cyprus offers to cover it, before it happens." />
          <Step n={5} t="Ask Pyxis" d="Talk or type, in Greek or English. It answers from your own data and prepares the next step." />
          <Step n={6} t="Personal money too" d="The same compass at home: spending, savings found, goals, an investing plan." />
          <Step n={7} t="Smart Nicosia signal" d="City footfall adjusts expected sales: Christmas market week, roadworks." />
          <Step n={8} t="Trust layer" d="Nothing moves without approval. Every action audited. Consent revocable." />
        </ol>
      </>
    ),
    notes: "Keep this to 20 seconds; the demo shows it better.",
  },
  {
    id: "demo",
    dark: true,
    body: (
      <>
        <Big>Live demo</Big>
        <Lead>Maria&rsquo;s bakery on Onasagorou Street. A February squeeze caused by growth, closed in two taps, then a growth package the bank funds: +€20,448 in year 1.</Lead>
        <Link href="/" className="mt-10 inline-flex h-14 items-center rounded-md bg-white px-8 text-lg font-semibold text-ink">
          Open Pyxis
        </Link>
      </>
    ),
    notes:
      "Follow docs/demo-script.md. Reset first: POST /api/demo/reset. Backup video in the next tab. The beats: the gap and why (growth, not decline) → approve the plan → the bridge → Now grow: apply for the growth package → the 12-month line rises → everyone wins.",
  },
  {
    id: "ask",
    dark: true,
    body: (
      <>
        <H>Ask it out loud. In Greek.</H>
        <p className="mt-8 max-w-4xl text-2xl leading-snug text-sea sm:text-3xl">&ldquo;Μπορώ να αγοράσω φούρνο 3.000 ευρώ τον Ιανουάριο;&rdquo;</p>
        <Lead className="text-lg sm:text-xl">
          &ldquo;Not yet: the flour bill on 18 February would leave you €2,435 short. Up to €500 is safe now, or €3,500 more financing makes it comfortable.&rdquo; With the chart, and a button for the next step.
        </Lead>
        <div className="mt-10 grid max-w-5xl gap-6 text-lg sm:grid-cols-3">
          <Tile t="Grounded" d="Every number comes from the same forecast as the pages. No made-up figures." />
          <Tile t="Agentic, with a leash" d="It prepares actions; the owner taps to approve; the audit log records both." />
          <Tile t="Works offline" d="A bilingual rules engine answers without the internet. Claude adds open conversation when a key is set." />
        </div>
      </>
    ),
    notes:
      "Innovation and social impact. Ask the oven question with the microphone in Greek (after the plan and the loan in the demo). Mention older owners who would rather speak than type. Voice uses the browser's own speech, so there is no extra cost.",
  },
  {
    id: "personal",
    body: (
      <>
        <H>The same compass at home</H>
        <Lead>Maria the person, not the bakery: one switch, the same bank connection.</Lead>
        <div className="mt-10 grid max-w-5xl gap-8 sm:grid-cols-3">
          <Fact n="€1,914" label="a year Pyxis found: an unused gym, Netflix billed twice, round-ups, idle cash" source="Demo household, approved one tap at a time" />
          <Fact n="3 months" label="safety net tracked, with goals she can fund from the assistant" source="" />
          <Fact n="1 plan" label="cautious, balanced or growth: a mix, a projection and BoC products, labelled not advice" source="" />
        </div>
      </>
    ),
    notes:
      "Hits two published themes word for word: Personal Finance Management with Open Banking APIs, and Inclusive Fintech & Financial Wellbeing. Switch to Personal in the demo and approve one saving.",
  },
  {
    id: "app",
    body: (
      <>
        <H>One forecast behind the whole app</H>
        <div className="mt-10 grid max-w-5xl gap-5 text-lg sm:grid-cols-3">
          <Tile t="Cash flow" d="Every expected payment and its source. What-ifs change every page." />
          <Tile t="Can I afford it?" d="“€6,500 oven in January?” Yes, tight or not yet, and why." />
          <Tile t="Invoices & bills" d="Who owes you, whom you owe, how each customer really pays." />
          <Tile t="Agents" d="What each one watches, may never do, and has done." />
          <Tile t="Financing" d="The offer, its schedule, the options compared." />
          <Tile t="Weekly brief & alerts" d="Monday note and a bell for what needs you now." />
        </div>
        <p className="mt-8 max-w-4xl text-base opacity-70">Plus reports, settings and four personal pages. English and Greek, every chart with a table view, the brief and reminders shareable to WhatsApp, Viber and email.</p>
      </>
    ),
    notes: "Only if time allows; otherwise keep for Q&A. Demo-script.md has a 15-second tour per page.",
  },
  {
    id: "how",
    body: (
      <>
        <H>Built on Bank of Cyprus&rsquo;s own APIs</H>
        <div className="mt-10 grid max-w-5xl gap-6 text-lg sm:grid-cols-2">
          <Tile t="PSD2 Accounts" d="OAuth, subscription (consent), accounts, balances, statements. Real sandbox client." />
          <Tile t="B2B mass payments" d="The supplier run is signed and submitted to /v1/massPayments in the sandbox." />
          <Tile t="Jinius" d="Invoices, supplier bills and marketplace sales feed the forecast and the agents." />
          <Tile t="Forecasting" d="Holt-Winters on deseasonalised sales, recurring-cost detection, customer payment behaviour, Cyprus VAT calendar, 13th salary." />
          <Tile t="Open to other teams" d="Every feature is a documented REST endpoint (OpenAPI at /docs). The assistant's tools are a plug-in point: another team's service becomes one more thing Pyxis can answer." />
          <Tile t="Social sharing" d="The weekly brief and payment reminders go out by WhatsApp, Viber or email in one tap, with no paid messaging API." />
        </div>
        <p className="mt-8 max-w-4xl text-base opacity-70">
          FastAPI, Postgres, Next.js; every integration behind an interface with a demo-data fallback so the demo never depends on Wi-Fi.
        </p>
      </>
    ),
    notes: "Technical soundness, open APIs and complementarity. Mention 235 API tests and 24 browser tests that run the demo and audit every page for accessibility in both languages.",
  },
  {
    id: "trust",
    body: (
      <>
        <H>An agent that moves money has to earn trust</H>
        <ul className="mt-10 max-w-4xl space-y-5 text-lg sm:text-2xl">
          <li><b>Proposals, not actions.</b> Every agent action waits for the owner&rsquo;s tap.</li>
          <li><b>Append-only audit log.</b> Enforced by the database. Who did what, when, in English and Greek.</li>
          <li><b>Revocable, capped consent.</b> PSD2 subscription; payments only after a tap; disconnect in one click.</li>
          <li><b>No bank tokens stored.</b> Secrets only in the server environment; HTTPS everywhere.</li>
          <li><b>Explainable numbers.</b> Every forecast event has a source the owner can inspect.</li>
        </ul>
      </>
    ),
    notes: "Security slide (CONCEPT: give security its own slide). Details in docs/security.md.",
  },
  {
    id: "bank",
    dark: true,
    body: (
      <>
        <H>Pyxis turns a cash squeeze into growth the bank funds</H>
        <div className="mt-10 grid max-w-5xl gap-8 sm:grid-cols-3">
          <Fact dark n="13×" label="Repayments covered by the extra cash: a €6,500 oven loan that pays for itself in 9 months (+€20,448 for Maria in year 1)" source="Demo bakery, estimated from her own account history" />
          <Fact dark n="Lending" label="Bridge first, then growth: working-capital and equipment loans sized to the customer's own cash flow" source="" />
          <Fact dark n="Payments" label="Supplier runs on B2B mass payments; customer collections through JCC" source="" />
          <Fact dark n="Jinius" label="A reason for every SME to put invoices and bills on Jinius" source="" />
          <Fact dark n="Deposits" label="Savings moved into BoC accounts and goals from the personal side" source="" />
          <Fact dark n="Investing" label="Households matched to BoC investment products at the moment they have spare cash" source="" />
        </div>
        <Lead className="text-lg sm:text-xl">Business model: a monthly fee per business (bundled for BoC clients), free for households, plus a share of loans, deposits and investment flows.</Lead>
      </>
    ),
    notes:
      "This is the slide that wins over the bank. Judges from BoC should see a sales channel, not just an app: the free fixes come first, so the bank lends less at lower risk, then funds growth with repayments covered 13 times, and keeps the extra cash in deposits. Jinius gains a merchant (€9,900 of marketplace payments in year 1).",
  },
  {
    id: "disciplines",
    body: (
      <>
        <H>Six disciplines behind one answer</H>
        <div className="mt-10 grid max-w-5xl gap-6 text-lg sm:grid-cols-3">
          <Tile t="Statistics" d="Seasonal forecasting of sales and how each customer really pays." />
          <Tile t="Behavioural finance" d="Nudges, round-ups and goals that make saving the default." />
          <Tile t="Urban data" d="Nicosia footfall moves expected sales for city-centre shops." />
          <Tile t="Tax and regulation" d="Cyprus VAT calendar, 13th salary, PSD2 consent rules." />
          <Tile t="Language and access" d="Greek first, voice in and out, screen-reader tested pages." />
          <Tile t="Software and AI" d="Agents, a tool-using assistant and an audit trail you can trust." />
        </div>
      </>
    ),
    notes: "Interdisciplinary criterion. Name who on the team brings which discipline.",
  },
  {
    id: "criteria",
    body: (
      <>
        <H>How Pyxis meets all eleven criteria</H>
        <table className="mt-6 w-full max-w-5xl text-left text-sm sm:text-base">
          <tbody>
            {[
              ["1 · Goals and specifications", "SMEs, open banking, RegTech, smart cities, AI; personal finance and financial wellbeing"],
              ["2 · Value chain", "Business stays afloat, household saves, BoC lends and gains deposits, Jinius and JCC gain users"],
              ["3 · Complementarity", "Open REST API; other teams' services plug into the assistant as tools"],
              ["4 · Social media and open APIs", "BoC PSD2 + B2B payments, Jinius, JCC, Nicosia data; share to WhatsApp, Viber, email"],
              ["5 · Innovation", "A conversational CFO that acts, with approval, in Greek or English, by voice"],
              ["6 · Technical soundness", "Real sandbox client, signed mass payments, 259 automated tests, offline fallback"],
              ["7 · Data visualisation", "Live charts in every answer; forecast, spending and investing charts, each with a table"],
              ["8 · Interdisciplinary", "Statistics, behavioural finance, urban data, tax rules, accessibility and language"],
              ["9 · Feasibility", "Built on BoC's API store; audit log; deploy config ready"],
              ["10 · Commercial potential", "Lending leads, SaaS fee, deposits, investment products"],
              ["11 · Social impact", "Keeps small businesses alive; voice and plain Greek for older owners; healthier household finances"],
            ].map(([k, v]) => (
              <tr key={k} className="border-t border-border">
                <th className="py-2 pr-6 align-top font-semibold sm:whitespace-nowrap">{k}</th>
                <td className="py-2 opacity-80">{v}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </>
    ),
    notes: "All eleven criteria from the Terms, section 9, in their order. Leave on screen during Q&A.",
  },
  {
    id: "roadmap",
    body: (
      <>
        <H>From hackathon to every BoC business client</H>
        <ol className="mt-10 grid max-w-5xl gap-6 text-lg sm:grid-cols-4">
          <Step n={1} t="Pilot (Q1 2027)" d="20 Nicosia businesses on live PSD2; Jinius API live; JCC pay links." />
          <Step n={2} t="Product (Q2)" d="Multi-user, mobile app, notifications, more sectors." />
          <Step n={3} t="Bank integration (Q3)" d="Real lending decisions, in-app loan journey, 1bank signing." />
          <Step n={4} t="Scale (Q4+)" d="All BoC business clients; Greek-first SME finance assistant." />
        </ol>
      </>
    ),
    notes: "Details in docs/ROADMAP.md.",
  },
  {
    id: "close",
    dark: true,
    body: (
      <>
        <Big className="max-w-5xl">Maria found out in December, not February.</Big>
        <Lead>Multiply that by Cyprus&rsquo;s tens of thousands of small businesses.</Lead>
        <p className="mt-12 text-lg opacity-70">Pyxis, BoC Fintech Hackathon 7.0. Open source under CC BY-SA 4.0.</p>
      </>
    ),
    notes: "Stop talking. Smile. Take questions.",
  },
];

function Fact({ n, label, source, dark }: { n: string; label: string; source: string; dark?: boolean }) {
  return (
    <div>
      <p className={cn("text-5xl font-bold sm:text-6xl", dark ? "text-sea" : "text-verdigris-deep")}>{n}</p>
      <p className="mt-2 text-lg leading-snug sm:text-xl">{label}</p>
      {source && <p className="mt-1 text-sm opacity-60">{source}</p>}
    </div>
  );
}
function Step({ n, t, d }: { n: number; t: string; d: string }) {
  return (
    <li className="flex gap-4">
      <span className="mt-1 text-base font-bold text-verdigris">{n}</span>
      <div>
        <p className="font-semibold">{t}</p>
        <p className="mt-1 text-base leading-relaxed opacity-75">{d}</p>
      </div>
    </li>
  );
}
function Tile({ t, d }: { t: string; d: string }) {
  return (
    <div className="border-l-2 border-verdigris pl-4">
      <p className="font-semibold">{t}</p>
      <p className="mt-1 text-lg leading-relaxed opacity-75">{d}</p>
    </div>
  );
}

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
      if (e.key === "End") setI(slides.length - 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go]);

  useEffect(() => {
    window.history.replaceState(null, "", `#${i + 1}`);
  }, [i]);

  const s = slides[i];
  return (
    <main
      className={cn(
        "relative flex min-h-dvh flex-col transition-colors",
        s.dark ? "bg-ink text-white" : "bg-background text-ink",
      )}
    >
      <section
        aria-roledescription="slide"
        aria-label={`${i + 1} of ${slides.length}`}
        className="mx-auto flex w-full max-w-6xl flex-1 flex-col justify-center px-6 py-16 sm:px-12"
      >
        {s.body}
      </section>
      {notes && (
        <aside className="mx-6 mb-20 rounded-md bg-carob-soft p-4 text-sm text-ink sm:mx-12">
          <b>Speaker notes:</b> {s.notes}
        </aside>
      )}
      <nav className="absolute inset-x-0 bottom-0 flex items-center justify-between gap-4 px-6 py-4 text-sm sm:px-12">
        <span className="opacity-60">
          {i + 1} / {slides.length}
        </span>
        <div className="flex items-center gap-2">
          <button type="button" onClick={() => setNotes((v) => !v)} className="rounded px-3 py-1.5 opacity-70 hover:opacity-100">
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
      <div className="absolute inset-x-0 bottom-0 h-1 bg-current/10">
        <div className="h-1 bg-verdigris transition-all" style={{ width: `${((i + 1) / slides.length) * 100}%` }} />
      </div>
    </main>
  );
}
