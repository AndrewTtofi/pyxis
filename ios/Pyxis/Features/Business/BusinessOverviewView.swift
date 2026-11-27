// Business overview: headline, key stats, forecast (90 days / 12 months), the agents' plan, the bridge offer,
// "Now grow" and the win-win. Mirrors web/components/dashboard.tsx + forecast-hero.tsx. CC BY-SA 4.0.
import SwiftUI

enum ChartPeriod: String, Hashable { case days, months }

struct BusinessOverviewView: View {
    @Environment(AppModel.self) private var app
    @State private var model = BusinessOverviewModel()
    @State private var picked: ChartPeriod?

    var body: some View {
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 20) {
                    if let f = model.forecast {
                        HeadlineBlock(forecast: f, path: model.path)
                            .id("top")
                        // A guided plan is running (app/plans_guided): its next step comes first.
                        GuidedNextStepRow()
                        StatsGrid(summary: f.summary)
                        chartCard(f).id("chart")
                    } else if let err = model.loadError {
                        LoadErrorView(message: err) { Task { await model.load(app.api) } }
                    } else {
                        LoadingCard(text: app.t("plan.thinking"), height: 420)
                    }

                    if let offer = model.offer {
                        FinancingOfferCard(offer: offer, busy: model.busy.contains(offer.id)) {
                            await model.approve([offer.id], api: app.api)
                            app.dataChanged()
                        }
                        .id("offer")
                    }

                    if model.showGrowth, let path = model.path {
                        NowGrowCard(path: path, sending: model.growthSending) {
                            let ok = await model.applyGrowth(api: app.api)
                            if ok {
                                picked = .months
                                app.dataChanged()
                                try? await Task.sleep(for: .milliseconds(500))
                                withAnimation { proxy.scrollTo("chart", anchor: .top) }
                            }
                            return ok
                        } onSeeChart: {
                            picked = .months
                            withAnimation { proxy.scrollTo("chart", anchor: .top) }
                        }
                        .id("grow")
                    }

                    PlanSection(model: model)
                        .id("plan")

                    // Jinius order requests, shown to the owner first (sent to Jinius only with consent).
                    OpportunitiesSection()
                        .id("opportunities")

                    // Bank of Cyprus and Jinius services beyond the plan, the bridge offer and "Now grow".
                    StaffNudge()
                    NextMovesSection(workspace: "business", exclude: { [showGrowth = model.showGrowth] a in
                        a.isPlan || (showGrowth && a.kind == "growth_loan")
                    })
                    .id("moves")

                    BusinessMoreLinks()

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
                await model.load(app.api)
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

    private var period: ChartPeriod {
        guard let path = model.path else { return .days }
        return picked ?? (path.bridgeApplied ? .months : .days)
    }

    @ViewBuilder
    private func chartCard(_ f: Forecast) -> some View {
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
        .animation(.easeInOut(duration: 0.25), value: period)
        .pyxisCard(padding: 14)
    }
}

// MARK: Headline

private struct HeadlineBlock: View {
    @Environment(AppModel.self) private var app
    let forecast: Forecast
    let path: GrowthTrajectory?

    var body: some View {
        let s = forecast.summary
        let short = s.gapCents > 0
        let planHelped = s.baselineGapCents > s.gapCents
        VStack(alignment: .leading, spacing: 10) {
            Text(headline(s, short: short))
                .font(.system(.title, design: .default).weight(.bold))
                .foregroundStyle(short ? Color.ink : Color.verdigrisDeep)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isHeader)
                .accessibilityIdentifier("headline")
            Text(subline(s, short: short, planHelped: planHelped))
                .font(.body)
                .foregroundStyle(Color.mutedInk)
            if short, let why = path?.why {
                Text(whyLine(why))
                    .font(.callout)
                    .foregroundStyle(Color.ink)
                    .padding(12)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color.accentSoft, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                    .accessibilityIdentifier("whyDip")
            }
        }
    }

    private func headline(_ s: ForecastSummary, short: Bool) -> AttributedString {
        guard short else { return AttributedString(app.t("forecast.ok")) }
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
        if planHelped { return app.t("forecast.closedSub", app.money(s.baselineGapCents)) }
        return app.t("forecast.okLow", app.money(s.lowestBalanceCents), app.date(s.lowestDate, .dayMonth))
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

// MARK: Stats

private struct StatsGrid: View {
    @Environment(AppModel.self) private var app
    let summary: ForecastSummary

    var body: some View {
        let s = summary
        var stats: [(String, String, Color, String)] = [
            (app.t("forecast.cashToday"), app.money(s.openingBalanceCents), .ink, "cashToday"),
            (app.t("forecast.lowest"), app.money(s.lowestBalanceCents), s.lowestBalanceCents < 0 ? .shortfall : .ink, "lowest"),
        ]
        if s.atRiskCents > 0 { stats.append((app.t("forecast.atRisk"), app.money(s.atRiskCents), .warnText, "atRisk")) }
        if let vat = s.vat { stats.append((app.t("forecast.vatDue", app.date(vat.due)), app.money(vat.amountCents), .ink, "vat")) }
        let rows = stride(from: 0, to: stats.count, by: 2).map { Array(stats[$0..<min($0 + 2, stats.count)]) }
        return Grid(horizontalSpacing: 1, verticalSpacing: 1) {
            ForEach(Array(rows.enumerated()), id: \.offset) { _, row in
                GridRow {
                    ForEach(row, id: \.3) { st in
                        VStack(alignment: .leading, spacing: 4) {
                            Text(st.0).font(.subheadline).foregroundStyle(Color.mutedInk)
                            Spacer(minLength: 0)
                            Text(st.1)
                                .font(.title2.weight(.semibold))
                                .monospacedDigit()
                                .foregroundStyle(st.2)
                                .minimumScaleFactor(0.7)
                                .lineLimit(1)
                        }
                        .padding(.horizontal, 14)
                        .padding(.vertical, 12)
                        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
                        .background(Color.white)
                        .accessibilityElement(children: .combine)
                        .accessibilityIdentifier("stat.\(st.3)")
                        .gridCellColumns(row.count == 1 ? 2 : 1)
                    }
                }
            }
        }
        .background(Color.hairline)
        .clipShape(RoundedRectangle(cornerRadius: Metrics.radiusLarge, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: Metrics.radiusLarge, style: .continuous).strokeBorder(Color.hairline))
    }
}

// MARK: Links to the other business screens

private struct BusinessMoreLinks: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: app.t("shell.ownBusiness"))
            VStack(spacing: 0) {
                link(.cashflow, "nav.cashflow", "chart.line.uptrend.xyaxis")
                Divider().padding(.leading, 52)
                link(.ledger, "nav.ledger", "doc.text")
                Divider().padding(.leading, 52)
                link(.inventory, "nav.inventory", "shippingbox")
                Divider().padding(.leading, 52)
                link(.staff, "nav.staff", "person.2.badge.plus")
                Divider().padding(.leading, 52)
                link(.agents, "nav.agents", "person.3")
                Divider().padding(.leading, 52)
                link(.afford, "nav.afford", "cart")
                Divider().padding(.leading, 52)
                link(.brief, "nav.brief", "envelope.open")
                Divider().padding(.leading, 52)
                link(.offers, "nav.offers", "tag")
                Divider().padding(.leading, 52)
                link(.city, "nav.city", "building.columns")
                Divider().padding(.leading, 52)
                link(.reports, "nav.reports", "chart.bar.doc.horizontal")
                Divider().padding(.leading, 52)
                link(.importer, "nav.import", "square.and.arrow.down")
            }
            .background(Color.white, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
        }
    }

    private func link(_ route: Route, _ key: String, _ icon: String) -> some View {
        NavigationLink(value: route) {
            HStack(spacing: 14) {
                Image(systemName: icon)
                    .font(.body.weight(.medium))
                    .foregroundStyle(Color.verdigrisDeep)
                    .frame(width: 24)
                    .accessibilityHidden(true)
                Text(app.t(key)).foregroundStyle(Color.ink)
                Spacer()
                Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(Color.mutedInk)
                    .accessibilityHidden(true)
            }
            .padding(.horizontal, 14)
            .frame(minHeight: 52)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityIdentifier("link.\(route.rawValue)")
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
        VStack(alignment: .leading, spacing: 10) {
            Text(app.t("error.load", message)).foregroundStyle(Color.shortfall)
            Button(app.t("error.retry"), action: retry).buttonStyle(SecondaryButtonStyle())
        }
        .pyxisCard(fill: .shortfallSoft, stroke: .shortfall.opacity(0.3))
    }
}
