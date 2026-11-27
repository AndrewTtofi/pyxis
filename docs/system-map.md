# How Pyxis fits together

## 1. The whole system

```mermaid
flowchart LR
  subgraph People
    OWNER["Business owner<br/>(Maria's bakery)"]
    HOME["Household<br/>(Maria at home)"]
    MUNI["Nicosia Municipality"]
  end

  subgraph Web["Web app · Next.js (EN / EL)"]
    BIZ["Business pages<br/>Overview · Cash flow · Invoices & bills<br/>Agents · Can I afford it? · Reports + PDF<br/>Financing + Growth · Suppliers & offers<br/>Smart Nicosia · Weekly brief"]
    PER["Personal pages<br/>Overview · Spending · Save<br/>Invest · Better deals"]
    ASK["Ask Pyxis<br/>chat + voice, EN / EL"]
    IMP["Upload statement<br/>(1bank CSV / OFX)"]
    SHARE["Share<br/>WhatsApp · Viber · Email"]
  end

  subgraph API["API · FastAPI"]
    SRC{"Data source per side<br/>demo · BoC · statement"}
    FC["Forecast engine<br/>90 days + 12-month growth path"]
    AG["Agents<br/>Collections · Payments · Compliance<br/>Financing · Procurement"]
    AST["Assistant<br/>rules engine · Claude (optional)"]
    PF["Personal engine<br/>budgets · subscriptions · goals · invest"]
    OFF["Offers engine<br/>same-quality cheaper suppliers"]
    GR["Growth plan<br/>oven loan · marketplace · tenders"]
    CITY["Smart Nicosia<br/>events · footfall · street view<br/>city fees · roadworks simulator · parking pricing"]
    PDF["Report PDF"]
    APPR["Approval gate<br/>nothing runs without a tap"]
  end

  DB[("Postgres<br/>append-only audit log")]

  subgraph Partners["Prize partners"]
    BOC["Bank of Cyprus<br/>PSD2 accounts · B2B mass payments<br/>loans · deposits · investments"]
    JIN["Jinius<br/>invoices · bills · sales<br/>Marketplace · Tenders"]
    NIC["Nicosia Municipality<br/>open data (real snapshot + samples)"]
  end

  JCC["JCC pay links"]
  CLAUDE["Claude API<br/>(only with a key)"]

  OWNER --> BIZ
  HOME --> PER
  OWNER & HOME --> ASK
  OWNER & HOME --> IMP
  MUNI --> CITY

  BIZ & PER & ASK & IMP --> API
  BIZ --> SHARE

  SRC --> FC & PF
  BOC --> SRC
  IMP --> SRC
  JIN --> FC & AG
  NIC --> CITY --> FC
  FC --> AG & GR & AST & PDF
  PF --> AST
  OFF --> AST & GR
  JIN --> OFF
  AST -.-> CLAUDE
  AG --> APPR
  AST --> APPR
  GR --> APPR
  OFF --> APPR
  APPR --> BOC
  APPR --> JIN
  AG --> JCC
  APPR --> DB
  API --> DB
```

## 2. The demo story: from squeeze to growth

```mermaid
sequenceDiagram
  autonumber
  actor M as Maria
  participant P as Pyxis
  participant B as Bank of Cyprus
  participant J as Jinius
  participant N as Nicosia Municipality

  M->>P: Connect Bank of Cyprus (Open Banking consent)
  P->>B: Accounts, balances, 6 months of transactions
  P->>J: Invoices, supplier bills, sales
  P->>N: City events and footfall
  P-->>M: "€4,607 short on 12 February": timing, not losses<br/>(13th salary, then VAT and the quarterly flour order before two late customers pay)
  P-->>M: Plan: chase invoices, time payments, set VAT aside
  M->>P: Approve all (audited)
  P->>B: Supplier batch as a B2B mass payment
  P->>J: Reminders with JCC pay links
  P-->>M: Gap shrinks to €668
  B-->>M: Bridge offer sized to the gap
  M->>B: Apply in one tap → cash stays above zero
  P-->>M: Now grow: oven loan + Jinius Marketplace shop + Jinius Tenders
  M->>B: Apply for the growth package
  P-->>M: 12-month view rises: +€19,087 in year 1, oven paid back in 9 months
  Note over M,B: Win-win: Maria grows · BoC lends €7,500 at 12.2× cover<br/>Jinius gains a merchant · Municipality sees the street
  M->>P: "Μπορώ να αγοράσω φούρνο 3.000 ευρώ;" (voice, Greek)
  P-->>M: Answer with chart and the next step to approve
```

## 3. Every action goes through approval

```mermaid
flowchart LR
  A["Agent or assistant<br/>prepares a proposal"] --> B{"Owner taps<br/>Approve?"}
  B -- yes --> C["Execute<br/>(BoC payment, Jinius reminder,<br/>quote via Jinius Tenders,<br/>loan application, savings move)"]
  B -- no --> D["Dismissed"]
  C --> E[("Audit log<br/>append-only, enforced by the database")]
  D --> E
```

## 4. Where the data comes from

| Side | Demo (default) | Real today | Real next |
| --- | --- | --- | --- |
| Business | Scenario for Maria's bakery | 1bank statement upload | BoC PSD2 live (credentials pending), Jinius API (contract pending) |
| Personal | Scenario for Maria at home | 1bank statement upload | BoC PSD2 live |
| Offers | Demo catalogue (fictional suppliers) | n/a | Jinius Marketplace and Tenders API |
| City | Sample footfall events (in the forecast), sample cohort and works | Snapshot of real open data: Municipality events, car parks, squares; Waze closures; Met forecast; bus stops; nextbike (`CITY_LIVE=true` refreshes) | Smart Parking and pedestrian-counter feeds from the Municipality |
