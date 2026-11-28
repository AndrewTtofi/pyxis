// Business Home, opening like the web Home (web/components/home/business-home.tsx): the date, "Good morning,
// Maria. Here's your day.", one sentence about the cash ("You'll be €4,607 short on 12 February.") with
// "Why is this happening?" behind a disclosure, then Decisions · Next moves · Opportunities as tabs (one
// decision card at a time), four big tiles, the forecast chart, and everything else under "More". CC BY-SA 4.0.
import AuthenticationServices
import SwiftUI

enum ChartPeriod: String, Hashable { case days, months }

struct BusinessOverviewView: View {
    @Environment(AppModel.self) private var app
    @State private var model = BusinessOverviewModel()
    @State private var picked: ChartPeriod?
    /// Decisions put aside with "Not now" during this visit.
    @State private var putAside: Set<String> = []
    /// "Now grow" stays on screen (as "sent") right after the owner applies.
    @State private var growthJustSent = false
    /// Decisions · Next moves · Opportunities.
    @State private var homeTab = "decisions"

    var body: some View {
        ScrollViewReader { proxy in
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    GreetingHeader(
                        day: Greeting.longDay(model.forecast?.summary.today, app.lang),
                        greeting: Greeting.text(app, name: model.ownerName.map { Greeting.localName(app, $0) } ?? ""),
                        role: app.t("home.briefing"))

                    // Money Pyxis found you (only what the owner said yes to), and what more is waiting.
                    FoundCard(workspace: "business")

                    if let f = model.forecast {
                        CashStoryCard(forecast: f, path: model.path)
                            .id("top")
                    } else if let err = model.loadError {
                        LoadErrorView(message: err) { Task { await model.load(app.api) } }
                    } else {
                        LoadingCard(text: app.t("plan.thinking"), height: 320)
                    }

                    VStack(alignment: .leading, spacing: 12) {
                        PageTabs(label: app.t("moves.tabsLabel"), items: [
                            TabItem(id: "decisions", title: app.t("moves.tab.decisions"),
                                    count: model.proposals == nil ? nil : model.openCount),
                            TabItem(id: "moves", title: app.t("moves.tab.moves"), count: model.movesCount),
                            // Smart Nicosia: the next city event and what to do about it (stock, staff, deliveries).
                            TabItem(id: "city", title: app.t("cityLife.home.tab")),
                            TabItem(id: "opportunities", title: app.t("opps.homeTitle"), count: model.oppsCount),
                        ], selection: $homeTab, name: "homeTab")
                        switch homeTab {
                        case "moves":
                            NextMovesSection(workspace: "business", exclude: { $0.isPlan }, shown: 2, showHeader: false)
                        case "city":
                            CityHomeTab()
                        case "opportunities":
                            OpportunitiesSection(shown: 2, showHeader: false)
                        default:
                            topDecision(proxy)
                        }
                    }
                    .id("decision")

                    BusinessTiles()

                    if let f = model.forecast {
                        chart(f)
                            .pyxisCard(padding: 14)
                    }

                    MoreRow()

                    if let f = model.forecast {
                        Text(app.t("forecast.asOf", app.date(f.summary.today, .long)))
                            .font(.footnote)
                            .foregroundStyle(Color.mutedInk)
                    }
                }
                .padding(Metrics.gutter)
                .padding(.bottom, 24)
            }
            .refreshable { await model.load(app.api) }
            .task(id: app.dataVersion) {
                async let counts: Void = model.loadHome(app.api, lang: app.lang, profile: app.profile)
                await model.load(app.api)
                await counts
                if let target = app.scrollTarget, model.forecast != nil {
                    app.scrollTarget = nil
                    try? await Task.sleep(for: .milliseconds(400))
                    proxy.scrollTo(target, anchor: .top)
                }
            }
            .onChange(of: app.scrollTarget) { _, target in
                // Navigation from the assistant or an alert (e.g. /financing#grow) while the overview is loaded.
                guard let target, model.forecast != nil else { return }
                app.scrollTarget = nil
                Task {
                    try? await Task.sleep(for: .milliseconds(350))
                    withAnimation { proxy.scrollTo(target, anchor: .top) }
                }
            }
            .onAppear { takeTabRequest() }
            .onChange(of: app.tabRequest) { takeTabRequest() }
            .onChange(of: app.lang) { Task { await model.loadHome(app.api, lang: app.lang, profile: app.profile) } }
        }
        .screenBackground()
        .navigationTitle(app.t("nav.overview"))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            PyxisToolbar()
            ToolbarItem(placement: .topBarTrailing) { AlertsBell() }
        }
        .inkNavigationBar()
    }

    private func takeTabRequest() {
        if let t = app.tabRequest.removeValue(forKey: "home") { homeTab = t }
    }

    // MARK: The one decision that matters now

    /// In order: Pyxis's open steps, the Bank of Cyprus bridge offer, "Now grow", then a running guided plan's
    /// next step (the next moves have their own tab).
    @ViewBuilder
    private func topDecision(_ proxy: ScrollViewProxy) -> some View {
        if model.proposals == nil && model.loadError == nil {
            LoadingCard(text: app.t("plan.thinking"), height: 120)
        } else if !model.pending.isEmpty && !putAside.contains("plan") {
            PlanDecisionCard(model: model) { withAnimation { _ = putAside.insert("plan") } }
        } else if let offer = model.offer, offer.status == "proposed", !putAside.contains("offer") {
            FinancingOfferCard(offer: offer, busy: model.busy.contains(offer.id)) {
                await model.approve([offer.id], api: app.api)
                app.dataChanged()
            } onNotNow: {
                withAnimation { _ = putAside.insert("offer") }
            }
        } else if model.showGrowth, let path = model.path, path.application == nil || growthJustSent,
                  !putAside.contains("grow") {
            NowGrowCard(path: path, sending: model.growthSending) {
                let ok = await model.applyGrowth(api: app.api)
                if ok {
                    growthJustSent = true
                    picked = .months
                    app.dataChanged()
                    try? await Task.sleep(for: .milliseconds(500))
                    withAnimation { proxy.scrollTo("chart", anchor: .top) }
                }
                return ok
            } onSeeChart: {
                picked = .months
                withAnimation { proxy.scrollTo("chart", anchor: .top) }
            } onNotNow: {
                withAnimation { _ = putAside.insert("grow") }
            }
        } else {
            VStack(alignment: .leading, spacing: 12) {
                GuidedNextStepRow()
                Label(app.t("home.decisions.none"), systemImage: "checkmark.circle.fill")
                    .font(.body)
                    .foregroundStyle(Color.ink)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .pyxisCard()
                    .accessibilityIdentifier("decisionsNone")
                if (model.movesCount ?? 0) > 0 {
                    Button(app.t("home.decisions.seeMoves", String(model.movesCount ?? 0))) {
                        withAnimation { homeTab = "moves" }
                    }
                    .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                    .accessibilityIdentifier("decisionsSeeMoves")
                }
            }
        }
    }

    // MARK: Chart

    private var period: ChartPeriod {
        guard let path = model.path else { return .days }
        return picked ?? (path.bridgeApplied ? .months : .days)
    }

    @ViewBuilder
    private func chart(_ f: Forecast) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            if model.path != nil {
                Picker(app.t("growth.view.label"), selection: Binding(get: { period }, set: { picked = $0 })) {
                    Text(app.t("growth.view.days")).tag(ChartPeriod.days)
                    Text(app.t("growth.view.months")).tag(ChartPeriod.months)
                }
                .pickerStyle(.segmented)
                .accessibilityIdentifier("chartPeriod")
            }
            if period == .months, let path = model.path {
                GrowthPathChart(path: path)
                    .transition(.opacity)
                WinWinStrip(path: path)
            } else {
                ForecastChart(forecast: f)
                    .transition(.opacity)
            }
        }
        .id("chart")
        .animation(.easeInOut(duration: 0.25), value: period)
    }
}

// MARK: One sentence about the cash

private struct CashStoryCard: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dynamicTypeSize) private var typeSize
    let forecast: Forecast
    let path: GrowthTrajectory?

    var body: some View {
        let s = forecast.summary
        let short = s.gapCents > 0
        let planHelped = s.baselineGapCents > s.gapCents
        VStack(alignment: .leading, spacing: 12) {
            Label {
                Text(app.t(short ? "a11y.status.short" : "a11y.status.fine"))
            } icon: {
                Image(systemName: short ? "exclamationmark.triangle.fill" : "checkmark.circle.fill")
            }
            .font(.subheadline.weight(.semibold))
            .foregroundStyle(short ? Color.shortfall : Color.verdigrisDeep)
            .accessibilityLabel(app.t("a11y.status", app.t(short ? "a11y.status.short" : "a11y.status.fine")))
            Text(headline(s, short: short))
                .font(.title.weight(.bold))
                .foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isHeader)
                .accessibilityIdentifier("headline")
            // At the accessibility text sizes the second sentence waits behind "Why?" so the next step stays close.
            if !typeSize.isAccessibilitySize {
                Text(subline(s, short: short, planHelped: planHelped))
                    .font(.body)
                    .foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if short || typeSize.isAccessibilitySize {
                DetailsDisclosure(title: app.t(short ? "overview.why" : "decision.details"), identifier: "whyDipDetails") {
                    VStack(alignment: .leading, spacing: 8) {
                        if typeSize.isAccessibilitySize {
                            Text(subline(s, short: short, planHelped: planHelped))
                        }
                        if short, let why = path?.why {
                            Text(whyLine(why)).accessibilityIdentifier("whyDip")
                        }
                    }
                    .font(.body)
                    .foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                }
            }
        }
        .pyxisCard(padding: 16)
    }

    private func headline(_ s: ForecastSummary, short: Bool) -> AttributedString {
        guard short else {
            // "Your cash is fine until …": the day it would dip under the safety cushion, else the forecast's end.
            let until = s.firstBelowBufferDate ?? forecast.points.last?.date ?? s.lowestDate
            return AttributedString(app.t("overview.fine", app.date(until, .dayMonth)))
        }
        let marker = "\u{1}"
        let template = app.t("forecast.short", marker, app.date(s.lowestDate, .dayMonth))
        let parts = template.components(separatedBy: marker)
        var out = AttributedString(parts.first ?? "")
        var amount = AttributedString(app.money(s.gapCents))
        amount.foregroundColor = .shortfall
        out += amount
        out += AttributedString(parts.dropFirst().joined())
        return out
    }

    private func subline(_ s: ForecastSummary, short: Bool, planHelped: Bool) -> String {
        if short && planHelped { return app.t("forecast.shortAfterPlan", app.money(s.baselineGapCents)) }
        if short { return app.t("forecast.shortSub", app.date(s.firstNegativeDate ?? s.lowestDate, .dayMonth)) }
        return app.t("overview.fineSub", app.money(s.lowestBalanceCents), app.date(s.lowestDate, .dayMonth))
    }

    private func whyLine(_ why: GrowthTrajectory.Why) -> String {
        var c = DateComponents(); c.year = 2026; c.month = why.busiestMonth; c.day = 15
        let month = Fmt.date(Calendar(identifier: .gregorian).date(from: c) ?? .now, app.lang, .month)
        let uplift = Fmt.number(why.busiestMonthUpliftPct, app.lang)
        let peak = Fmt.number(why.peakSharePct.rounded(), app.lang)
        if let bill = why.bigBillCents, let billDate = why.bigBillDate, let vat = why.vatCents, let vatDate = why.vatDate {
            return app.t("growth.why", month, uplift, peak, app.money(bill), app.date(billDate), app.money(vat), app.date(vatDate))
        }
        return app.t("growth.whyNoBill", month, uplift, peak)
    }
}

// MARK: Pyxis's open steps as one decision

private struct PlanDecisionCard: View {
    @Environment(AppModel.self) private var app
    let model: BusinessOverviewModel
    let onNotNow: () -> Void
    @State private var confirming = false

    var body: some View {
        let pending = model.pending
        let total = pending.reduce(0) { $0 + max(0, $1.impactCents) }
        DecisionCard(
            source: .pyxis,
            title: pending.count == 1 ? app.t("plan.card.titleOne") : app.t("plan.card.title", String(pending.count)),
            benefit: total > 0 ? app.t("plan.card.benefit", app.money(total)) : nil,
            primary: pending.count == 1 ? app.t("decision.yes") : app.t("plan.card.all"),
            primaryID: "approveAll",
            primaryHint: app.t("decision.hint"),
            busy: !model.busy.isEmpty,
            notNowID: "planNotNow",
            emphasis: true,
            onPrimary: { confirming = true },
            onNotNow: onNotNow
        ) {
            if let err = model.actionError {
                StatusNote(text: app.t("plan.result.failed", err), error: true)
            }
            DetailsDisclosure(title: app.t("plan.card.see"), identifier: "planSteps") {
                VStack(alignment: .leading, spacing: 10) {
                    ForEach(pending) { p in
                        HStack(alignment: .firstTextBaseline, spacing: 8) {
                            Image(systemName: "circle.fill").font(.system(.caption2)).foregroundStyle(Color.verdigrisDeep)
                                .accessibilityHidden(true)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(app.t.pick(p.title, p.titleEl)).font(.body.weight(.semibold)).foregroundStyle(Color.ink)
                                    .fixedSize(horizontal: false, vertical: true)
                                if p.impactCents > 0 {
                                    Text(app.t("plan.impact", app.money(p.impactCents))).font(.subheadline).foregroundStyle(Color.verdigrisDeep)
                                }
                            }
                        }
                        .accessibilityElement(children: .combine)
                    }
                    NavigationLink(value: Route.suggestions) {
                        Label(app.t("plan.card.see"), systemImage: "chevron.right")
                            .labelStyle(TrailingIconLabel())
                            .font(.body.weight(.semibold))
                            .foregroundStyle(Color.verdigrisDeep)
                            .frame(minHeight: Metrics.minTap)
                    }
                    .accessibilityIdentifier("planSeeAll")
                }
            }
        }
        .confirmDecision(isPresented: $confirming, message: message(pending), yesID: "confirmApprove") {
            let ids = pending.map(\.id)
            Task {
                await model.approve(ids, api: app.api)
                app.dataChanged()
            }
        }
    }

    private func message(_ items: [Proposal]) -> String {
        if items.count == 1, let p = items.first { return app.t("plan.confirmOne", app.t.pick(p.title, p.titleEl)) }
        let moving = items.filter(\.movesMoney).count
        return moving > 0 ? app.t("plan.confirmAllMoney", String(items.count)) : app.t("plan.confirmAll", String(items.count))
    }
}

// MARK: Four big tiles

private struct BusinessTiles: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        let tiles: [(Route, String, String, String)] = [
            (.cashflow, "nav.cashflow", "tile.cashflow.sub", "chart.line.uptrend.xyaxis"),
            (.ledger, "nav.ledger", "tile.ledger.sub", "doc.text"),
            (.funding, "tile.loans", "tile.loans.sub", "building.columns"),
            (.inventory, "nav.inventory", "tile.inventory.sub", "shippingbox"),
        ]
        let columns = Array(repeating: GridItem(.flexible(), spacing: 12, alignment: .top), count: size.isAccessibilitySize ? 1 : 2)
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: app.t("shell.ownBusiness"))
            LazyVGrid(columns: columns, spacing: 12) {
                ForEach(tiles, id: \.0) { route, title, sub, icon in
                    NavigationLink(value: route) {
                        VStack(alignment: .leading, spacing: 8) {
                            Image(systemName: icon)
                                .font(.title.weight(.medium))
                                .foregroundStyle(Color.verdigrisDeep)
                                .accessibilityHidden(true)
                            Text(app.t(title))
                                .font(.headline)
                                .foregroundStyle(Color.ink)
                                .multilineTextAlignment(.leading)
                                .fixedSize(horizontal: false, vertical: true)
                            Text(app.t(sub))
                                .font(.subheadline)
                                .foregroundStyle(Color.mutedInk)
                                .multilineTextAlignment(.leading)
                                .fixedSize(horizontal: false, vertical: true)
                            Spacer(minLength: 0)
                        }
                        .frame(maxWidth: .infinity, minHeight: 120, alignment: .topLeading)
                        .pyxisCard(padding: 14)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel(app.t(title))
                    .accessibilityHint(app.t(sub))
                    .accessibilityAddTraits(.isButton)
                    .accessibilityIdentifier("link.\(route.rawValue)")
                }
            }
        }
    }
}

// MARK: More

private struct MoreRow: View {
    @Environment(AppModel.self) private var app
    var body: some View {
        NavigationLink(value: Route.more) {
            HStack(spacing: 14) {
                Image(systemName: "square.grid.2x2").font(.title2).foregroundStyle(Color.verdigrisDeep).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text(app.t("overview.more")).font(.headline).foregroundStyle(Color.ink)
                    Text(app.t("overview.more.sub")).font(.subheadline).foregroundStyle(Color.mutedInk)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 0)
                Image(systemName: "chevron.right").foregroundStyle(Color.mutedInk).accessibilityHidden(true)
            }
            .frame(minHeight: 60)
            .pyxisCard(padding: 14)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(app.t("overview.more"))
        .accessibilityHint(app.t("overview.more.sub"))
        .accessibilityAddTraits(.isButton)
        .accessibilityIdentifier("link.more")
    }
}

// MARK: Shared small views

struct LoadingCard: View {
    let text: String
    var height: CGFloat = 160
    var body: some View {
        VStack(spacing: 12) {
            ProgressView()
            Text(text).font(.subheadline).foregroundStyle(Color.mutedInk).multilineTextAlignment(.center)
        }
        .frame(maxWidth: .infinity, minHeight: height)
        .pyxisCard()
        .accessibilityElement(children: .combine)
    }
}

struct LoadErrorView: View {
    @Environment(AppModel.self) private var app
    let message: String
    let retry: () -> Void
    var body: some View {
        if APIError.isNotConnected(message: message) {
            // Not an error to the owner: the bank isn't connected (any more). One calm prompt, app-wide.
            NotConnectedCard()
        } else {
            VStack(alignment: .leading, spacing: 10) {
                Text(app.t("error.load", message)).foregroundStyle(Color.shortfall)
                Button(app.t("error.retry"), action: retry).buttonStyle(SecondaryButtonStyle())
            }
            .pyxisCard(fill: .shortfallSoft, stroke: .shortfall.opacity(0.3))
        }
    }
}

/// "You're not connected to Bank of Cyprus" + "Connect Bank of Cyprus" (the same connect flow as onboarding).
/// Every screen reloads once connected, so the owner stays on the screen they were on.
struct NotConnectedCard: View {
    @Environment(AppModel.self) private var app
    @Environment(\.webAuthenticationSession) private var webAuth

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Label(app.t("connect.notConnected.title"), systemImage: "building.columns")
                .font(.headline).foregroundStyle(Color.ink)
                .labelStyle(TintedIconLabel())
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isHeader)
            Text(app.t("connect.notConnected.body")).font(.body).foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
            Text(app.t("connect.tickAll")).font(.subheadline).foregroundStyle(Color.mutedInk)
                .fixedSize(horizontal: false, vertical: true)
            Button {
                Task { await app.connect(choice: app.accountType, webAuth: webAuth) }
            } label: {
                HStack(spacing: 8) {
                    if app.connecting { ProgressView().tint(.white) }
                    Text(app.connecting ? app.t("connect.connecting") : app.t("connect.bank"))
                }
                .frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(app.connecting)
            .accessibilityIdentifier("notConnectedConnect")
            if let e = app.connectError { Text(e).font(.footnote).foregroundStyle(Color.shortfall) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .pyxisCard(fill: .accentSoft, stroke: .sea)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("notConnected")
    }
}
