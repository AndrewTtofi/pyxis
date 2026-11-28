# How Pyxis fits together

Five diagrams: the whole system, the demo story, the approval chain, how it is run and watched, and where the data
comes from. Detail per component: [architecture.md](architecture.md). Every endpoint: [api-reference.md](api-reference.md).

## 1. The whole system

```mermaid
flowchart LR
  subgraph People
    OWNER["Business owner<br/>(Maria's bakery)"]
    HOME["Household<br/>(Maria at home)"]
    STAFF["Staff<br/>(join link)"]
    OFFICER["BoC loan officer<br/>Jinius team"]
  end

  subgraph Clients["Clients (EN / EL)"]
    WEB["Web app · Next.js<br/>business + personal pages<br/>Ask Pyxis · statement upload<br/>/pitch deck"]
    IOS["iOS app · SwiftUI<br/>same screens, voice"]
    PORTAL["Partner portals<br/>/partner/boc · /partner/jinius"]
  end

  subgraph API["API · FastAPI (api/app)"]
    SRC{"Data source per workspace<br/>demo · BoC · statement<br/>(sources.py, factory.py)"}
    FC["Forecast engine<br/>90 days + 12-month path"]
    AG["Helpers (agents)<br/>Collections · Payments · Compliance<br/>Financing · Procurement · Funding<br/>banking actions"]
    ORC["Orchestrator<br/>proposal → approve → execute"]
    AST["Ask Pyxis<br/>rules engine · language model (optional)<br/>read-only tools"]
    PF["Personal engine<br/>budgets · goals · goal paths · invest"]
    BIZ["Business modules<br/>offers · growth · loans · funding<br/>guided plans · inventory · staff<br/>transactions · value · reports PDF"]
    CITY["Smart Nicosia<br/>events · footfall · parking<br/>fees · roadworks · pulse PDF"]
    PAPI["Partner API /partner/v1<br/>X-Partner-Key"]
    WH["Webhooks<br/>HMAC-SHA256, replay-safe"]
    LOCK["Money locks<br/>(Postgres advisory lock)"]
    OBS["/metrics · JSON logs<br/>X-Request-ID"]
  end

  DB[("Postgres<br/>proposals · plan adjustments<br/>workspace state · partner items<br/>audit_log (append-only trigger)")]

  subgraph Partners["Partner APIs"]
    BOC["Bank of Cyprus sandbox<br/>PSD2 consent · accounts · balances · statements<br/>payments · B2B mass payments + signer"]
    JIN["Jinius integration API v3<br/>invoices · mark paid · shops · orders<br/>legal entities · remittances"]
    JINM["Jinius mock gateway<br/>invites · tenders · shop set-up"]
    JCC["JCC<br/>mock gateway · test gateway"]
    NIC["Nicosia open data<br/>data.gov.cy snapshot + samples"]
    LLM["Language model<br/>Claude · OpenAI · Gemini · ... · local Ollama<br/>(only with ASSISTANT_ENGINE=llm)"]
  end

  OWNER & HOME --> WEB & IOS
  STAFF --> WEB
  OFFICER --> PORTAL

  WEB & IOS & PORTAL --> API
  BOC --> SRC
  SRC --> FC & PF
  JIN --> FC & AG
  NIC --> CITY --> FC
  FC --> AG & BIZ & AST
  PF --> AST
  AG --> ORC
  BIZ --> ORC
  AST -. "suggests a button" .-> ORC
  AST -.-> LLM
  ORC --> LOCK
  LOCK --> BOC
  ORC --> JIN & JINM & JCC
  BIZ --> PAPI
  PORTAL --> PAPI
  PAPI --> WH
  ORC & PAPI --> DB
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
  participant N as Nicosia open data

  M->>P: Connect Bank of Cyprus (Open Banking consent)
  P->>B: Accounts, balances, 6 months of transactions
  P->>J: Invoices, supplier bills, sales
  P->>N: City events and footfall
  P-->>M: "€4,607 short on 12 February": timing, not losses<br/>(13th salary, then VAT and the quarterly flour order before two late customers pay)
  P-->>M: Plan: chase invoices, time payments, set VAT aside
  M->>P: Yes to all (audited)
  P->>B: Supplier batch as a B2B mass payment
  P->>J: Reminders with JCC pay links
  P-->>M: Gap shrinks to €668
  B-->>M: €1,000 bridge offer sized to the gap
  M->>B: Apply in one tap → cash stays above zero
  P-->>M: Now grow: oven loan + Jinius Marketplace shop + Jinius Tenders
  M->>B: Apply for the growth package
  P-->>M: 12-month view rises: +€19,087 in year 1, oven paid back in 9 months
  Note over M,B: Win-win: Maria grows · BoC lends with repayments covered 12×<br/>Jinius gains a merchant (€9,900 of sales) · the city sees the street
  M->>P: "Πώς μπορώ να αναπτυχθώ#59;" (voice, Greek)
  P-->>M: Answer with a chart and the next step to approve
```

## 3. Every action goes through approval

```mermaid
flowchart LR
  A["Helper or assistant<br/>prepares a proposal"] --> B{"Owner taps<br/>Yes, do it?"}
  B -- yes --> L["Lock the item<br/>(no double payment)"]
  L --> C["Execute<br/>BoC mass payment · reminder with JCC link<br/>quote via Jinius Tenders · loan application<br/>savings move · payroll · utility bill"]
  B -- "not now" --> D["Dismissed<br/>(never proposed again)"]
  C --> E[("Audit log<br/>append-only, enforced by the database")]
  D --> E
  C -. "loan application" .-> Q["Partner queue<br/>BoC officer decides in /partner/boc<br/>(or auto-decision in demo)"]
  Q --> E
```

## 4. How it is run, watched and shipped

```mermaid
flowchart TB
  subgraph Local["docker compose up -d (one command)"]
    direction LR
    W["web :3000"] --> A["api :8000"] --> P[("Postgres :5432")]
    subgraph Mon["Monitoring (deploy/monitoring)"]
      PR["Prometheus :9090"] --> AM["Alertmanager :9093"]
      PR --> GR["Grafana :3001<br/>Pyxis · Pyxis AI dashboards"]
      PGX["postgres-exporter"] --> PR
      BB["blackbox probes"] --> PR
      AM --> AL["alert-logger / Slack / email"]
    end
    subgraph Log["Logging (deploy/logging, PYXIS_LOGGING=off to skip)"]
      FB["Filebeat"] --> ES["Elasticsearch :9200"] --> KB["Kibana :5601"]
    end
    A -- "/metrics" --> PR
    A -- "JSON logs (stdout)" --> FB
    BB -.-> W & A
    PGX -.-> P
  end

  subgraph CI["GitHub Actions"]
    direction LR
    CIY["ci.yml<br/>web lint/typecheck/build<br/>api ruff + pytest<br/>Playwright e2e"]
    TF["terraform.yml<br/>fmt · validate · test · tflint"]
    DEP["deploy-azure.yml<br/>off until AZURE_DEPLOY_ENABLED"]
    CIY --> DEP
  end

  subgraph Azure["Azure (Terraform, written and tested, NOT deployed)"]
    direction LR
    ACR["Container Registry"] --> CA["Container Apps<br/>web · api · Prometheus · Grafana"]
    CA --> PGF[("PostgreSQL Flexible Server")]
    CA --> LA["Log Analytics"]
  end

  DEP -. "OIDC, plan + apply" .-> Azure
  VM["Single VM option<br/>deploy/compose.prod.yml<br/>Caddy HTTPS + web + api + Postgres"]
```

## 5. Where the data comes from

| Side | Demo (default, `MOCK_MODE=true`) | Real today | Real next |
| --- | --- | --- | --- |
| Business bank | Scenario for Maria's bakery | BoC PSD2 sandbox (`MOCK_MODE=false`; `BOC_STORY=overlay` keeps the story); 1bank statement upload (CSV / OFX) | BoC production (eIDAS certificates, TPP onboarding) |
| Business invoices and bills | Scenario | Jinius integration environment (`JINIUS_STORY=overlay` keeps the story) | Jinius production (Enterprise entity) |
| Jinius invites, tenders, shop set-up | Mock gateway | n/a (no API endpoint) | Jinius endpoints when they exist |
| Personal | Scenario for Maria at home | 1bank statement upload | BoC PSD2 live |
| Offers | Demo catalogue (fictional suppliers) | n/a | Jinius Marketplace and Tenders API |
| Card payments | JCC mock gateway | JCC test gateway (`JCC_MODE=test`) | JCC production |
| City | Sample footfall events (in the forecast), sample cohort and works | Snapshot of real open data: Municipality events, car parks, squares, markets; traffic alerts; Met forecast; bus stops; nextbike (`CITY_LIVE=true` refreshes) | Smart Parking and pedestrian-counter feeds from the Municipality |
| Loans | Canned decision (auto after `PARTNER_AUTO_DECISION_S`) or an officer in `/partner/boc` | n/a | BoC credit APIs |
| Assistant | Rules engine | Any language model with `ASSISTANT_ENGINE=llm` (hosted with a key, or local) | n/a |
