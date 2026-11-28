// Personal overview: net worth, accounts, this month, insights, coming up (GET /personal/overview). CC BY-SA 4.0.
import SwiftUI

struct PersonalOverviewView: View {
    @Environment(AppModel.self) private var app
    /// Statement imported on the personal side: no name to greet (web: data.source === "import").
    @State private var imported = false
    /// Savings suggestions still waiting, for the status sentence.
    @State private var suggestions: [PersonalSavings.Suggestion]?
    /// "On Jinius" (picks teaser) · "Your city" (the resident's city), one at a time like the web Home's tabs.
    @State private var partnerTab = "picks"

    var body: some View {
        ScrollView {
            Loaded({ try await $0.get("/personal/overview", as: PersonalOverview.self) }) { o, _ in
                VStack(alignment: .leading, spacing: 20) {
                    header(o)
                    FoundCard(workspace: "personal")
                    accounts(o)
                    month(o)
                    insights(o)
                    partnerTabs
                    GoalNudge()
                    NextMovesSection(workspace: "personal")
                    links
                    upcoming(o)
                }
                .padding(Metrics.gutter)
                .padding(.bottom, 24)
            }
        }
        .task(id: "\(app.dataVersion)") {
            async let status: ImportStatus? = try? app.api.get("/import/status")
            async let savings: PersonalSavings? = try? app.api.get("/personal/savings")
            imported = await status?.personal.source == "import"
            suggestions = await savings?.suggestions.filter { $0.status == "proposed" }
        }
        .screenBackground()
        .navigationTitle(app.t("nav.personal"))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar { PyxisToolbar() }
        .inkNavigationBar()
    }

    private func header(_ o: PersonalOverview) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            GreetingHeader(
                day: Greeting.longDay(o.asOf, app.lang),
                greeting: Greeting.text(app, name: imported ? "" : Greeting.localName(app, o.person.firstName)),
                role: app.t("home.p.briefing"))
            Text(status(o))
                .font(.body)
                .foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("personalStatus")
            VStack(alignment: .leading, spacing: 4) {
                Text(app.t("p.netWorth")).font(.subheadline).foregroundStyle(Color.mutedInk)
                Text(app.money(o.netWorthCents))
                    .font(.largeTitle.weight(.bold))
                    .monospacedDigit()
                    .foregroundStyle(Color.ink)
                    .accessibilityIdentifier("netWorth")
            }
            .accessibilityElement(children: .combine)
        }
    }

    /// "You've spent €1,888 of the €2,600 that came in this month, with 3 days to go. 2 suggestions could keep
    /// €1,320 a year in your pocket." (web: home.p.status.*)
    private func status(_ o: PersonalOverview) -> String {
        let m = o.month
        let spent = abs(m.spentCents)
        let first = spent <= m.incomeCents
            ? app.t("home.p.status.spent", app.money(spent), app.money(m.incomeCents), String(m.daysLeft))
            : app.t("home.p.status.over", app.money(spent - m.incomeCents), String(m.daysLeft))
        guard let open = suggestions else { return first }
        let total = open.reduce(0) { $0 + $1.yearlySavingCents }
        let second = open.isEmpty ? app.t("home.p.status.calm")
            : open.count == 1 ? app.t("home.p.status.suggestion", app.money(total))
            : app.t("home.p.status.suggestions", String(open.count), app.money(total))
        return first + " " + second
    }

    private func accounts(_ o: PersonalOverview) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: app.t("p.accounts"))
            VStack(spacing: 0) {
                ForEach(Array(o.accounts.enumerated()), id: \.element.id) { i, a in
                    HStack(spacing: 12) {
                        Image(systemName: icon(a.kind))
                            .foregroundStyle(Color.verdigrisDeep)
                            .frame(width: 32, height: 32)
                            .background(Color.accentSoft, in: Circle())
                            .accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(app.t.pick(a.name, a.nameEl)).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                            Text(a.ibanMasked?.isEmpty == false ? a.ibanMasked! : app.t("p.kind.\(a.kind)"))
                                .font(.caption).foregroundStyle(Color.mutedInk)
                        }
                        Spacer()
                        Text(app.money(a.balanceCents))
                            .font(.body.weight(.semibold)).monospacedDigit()
                            .foregroundStyle(a.balanceCents < 0 ? Color.shortfall : Color.ink)
                    }
                    .padding(.horizontal, 14).padding(.vertical, 12)
                    .accessibilityElement(children: .combine)
                    if i < o.accounts.count - 1 { Divider().padding(.leading, 58) }
                }
            }
            .background(Color.white, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
        }
    }

    private func icon(_ kind: String) -> String {
        switch kind {
        case "savings": "banknote"
        case "card": "creditcard"
        case "investment": "chart.line.uptrend.xyaxis"
        default: "building.columns"
        }
    }

    private func month(_ o: PersonalOverview) -> some View {
        let m = o.month
        return VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: app.t("p.month.title"),
                          subtitle: app.t("p.month.subtitle", String(m.daysLeft), Fmt.monthLabel(m.label, app.lang)))
            HStack(spacing: 1) {
                stat(app.t("p.month.in"), app.money(m.incomeCents), .ink)
                stat(app.t("p.month.out"), app.money(m.spentCents), .ink)
                stat(app.t("p.month.saved"), app.money(m.savedCents), m.savedCents >= 0 ? .verdigrisDeep : .shortfall)
            }
            .background(Color.hairline)
            .clipShape(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
            Text(m.savedCents >= 0 ? app.t("p.month.rate", Fmt.number(m.savingsRatePct, app.lang)) : app.t("p.month.rateLow"))
                .font(.subheadline).foregroundStyle(Color.mutedInk)
            ForEach(o.categories.prefix(5)) { c in
                VStack(alignment: .leading, spacing: 4) {
                    HStack {
                        Text(app.t.pick(c.label, c.labelEl)).font(.subheadline).foregroundStyle(Color.ink)
                        Spacer()
                        Text(app.money(c.spentCents)).font(.subheadline.weight(.semibold)).monospacedDigit().foregroundStyle(Color.ink)
                    }
                    let maxSpent = max(o.categories.map(\.spentCents).max() ?? 1, 1)
                    GeometryReader { g in
                        Capsule().fill(Color.limestoneDeep)
                            .overlay(alignment: .leading) {
                                Capsule().fill(c.budgetCents > 0 && c.spentCents > c.budgetCents ? Color.shortfall : Color.verdigris)
                                    .frame(width: g.size.width * CGFloat(c.spentCents) / CGFloat(maxSpent))
                            }
                    }
                    .frame(height: 6)
                    .accessibilityHidden(true)
                }
                .accessibilityElement(children: .combine)
            }
        }
    }

    private func stat(_ label: String, _ value: String, _ color: Color) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(label).font(.caption).foregroundStyle(Color.mutedInk)
            Text(value).font(.headline).monospacedDigit().foregroundStyle(color).fixedSize(horizontal: false, vertical: true)
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.white)
        .accessibilityElement(children: .combine)
    }

    @ViewBuilder
    private func insights(_ o: PersonalOverview) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: app.t("p.insights.title"),
                          subtitle: o.insights.isEmpty ? nil
                            : app.t("p.insights.total", app.money(o.insights.map(\.yearlySavingCents).reduce(0, +))))
            if o.insights.isEmpty {
                Text(app.t("p.insights.empty")).font(.subheadline).foregroundStyle(Color.mutedInk).pyxisCard()
            }
            ShowMoreList(o.insights, name: "insights", spacing: 10) { i in
                NavigationLink(value: Route.save) {
                    HStack(alignment: .top) {
                        VStack(alignment: .leading, spacing: 4) {
                            Text(app.t.pick(i.title, i.titleEl)).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                                .multilineTextAlignment(.leading)
                            Text(app.t("p.insights.perYear", app.money(i.yearlySavingCents)))
                                .font(.footnote.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                        }
                        Spacer()
                        Image(systemName: "chevron.right").font(.footnote).foregroundStyle(Color.mutedInk).accessibilityHidden(true)
                    }
                    .pyxisCard(padding: 14)
                }
                .buttonStyle(.plain)
            }
        }
    }

    private var partnerTabs: some View {
        VStack(alignment: .leading, spacing: 12) {
            PageTabs(label: app.t("p.tabs.label"), items: [
                TabItem(id: "picks", title: app.t("picks.homeTab")),
                TabItem(id: "city", title: app.t("nav.p.city")),
            ], selection: $partnerTab, name: "pHomeTab")
            if partnerTab == "city" { YourCityTab() } else { PicksTeaser() }
        }
    }

    private var links: some View {
        Grid(horizontalSpacing: 10, verticalSpacing: 10) {
            GridRow {
                linkTile(.save, "p.save.title", "leaf")
                linkTile(.invest, "p.invest.title", "chart.line.uptrend.xyaxis")
            }
            GridRow {
                linkTile(.deals, "nav.p.offers", "tag")
                linkTile(.spending, "p.spending.title", "chart.bar.xaxis")
            }
            GridRow {
                linkTile(.bigGoals, "nav.p.goals", "house")
                linkTile(.yourCity, "nav.p.city", "mappin.and.ellipse")
            }
        }
    }

    private func linkTile(_ route: Route, _ key: String, _ icon: String) -> some View {
        NavigationLink(value: route) {
            VStack(spacing: 8) {
                Image(systemName: icon).font(.title3).foregroundStyle(Color.verdigrisDeep).accessibilityHidden(true)
                Text(app.t(key)).font(.footnote.weight(.semibold)).foregroundStyle(Color.ink)
                    .multilineTextAlignment(.center).lineLimit(2).minimumScaleFactor(0.8)
            }
            .frame(maxWidth: .infinity, minHeight: 76)
            .background(Color.white, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
        }
        .buttonStyle(.plain)
        .accessibilityIdentifier("link.\(route.rawValue)")
    }

    private func upcoming(_ o: PersonalOverview) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: app.t("p.upcoming.title"), subtitle: app.t("p.upcoming.subtitle"))
            PagedList(items: Array(o.upcoming.indices), id: \.self, pageSize: 5, name: "upcoming") { i in
                let u = o.upcoming[i]
                    HStack {
                        Text(app.date(u.date)).font(.footnote).foregroundStyle(Color.mutedInk).frame(width: 56, alignment: .leading)
                        Text(app.t.pick(u.label, u.labelEl)).font(.subheadline).foregroundStyle(Color.ink)
                        Spacer()
                        Text(app.money(u.amountCents, sign: true)).font(.subheadline.weight(.semibold)).monospacedDigit()
                            .foregroundStyle(u.amountCents < 0 ? Color.ink : Color.verdigrisDeep)
                    }
                    .padding(.horizontal, 14).padding(.vertical, 10)
                    .accessibilityElement(children: .combine)
            }
        }
    }
}
