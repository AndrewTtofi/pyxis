// "More" from the business overview: everything that is not the cash sentence, the top decision or the four
// tiles, as a short list of big rows. Each long section (Pyxis's steps, Jinius orders, next moves) has its
// own screen, so no page scrolls on and on. CC BY-SA 4.0.
import SwiftUI

struct BusinessMoreView: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Page(title: app.t("more.title"), subtitle: app.t("more.subtitle")) {
            MoreGroup(title: app.t("more.decide"), rows: [
                (.suggestions, "nav.suggestions", "sparkles"),
                (.opportunities, "opps.title", "storefront"),
                (.moves, "moves.title", "arrow.up.right.circle"),
                (.plans, "guided.title", "checklist"),
                (.staff, "nav.staff", "person.2.badge.plus"),
            ])
            StaffNudge()
            MoreGroup(title: app.t("more.tools"), rows: [
                (.afford, "nav.afford", "cart"),
                (.loans, "loans.title", "banknote"),
                (.agents, "nav.agents", "person.3"),
                (.jinius, "jinius.page.title", "network"),
                (.brief, "nav.brief", "envelope.open"),
                (.offers, "nav.offers", "tag"),
                (.city, "nav.city", "building.2"),
                (.reports, "nav.reports", "chart.bar.doc.horizontal"),
                (.importer, "nav.import", "square.and.arrow.down"),
            ])
        }
    }
}

private struct MoreGroup: View {
    @Environment(AppModel.self) private var app
    let title: String
    let rows: [(Route, String, String)]

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(title).font(.title3.weight(.bold)).foregroundStyle(Color.ink).accessibilityAddTraits(.isHeader)
            VStack(spacing: 0) {
                ForEach(Array(rows.enumerated()), id: \.offset) { i, r in
                    if i > 0 { Divider().padding(.leading, 56) }
                    NavigationLink(value: r.0) {
                        HStack(spacing: 14) {
                            Image(systemName: r.2)
                                .font(.title3.weight(.medium))
                                .foregroundStyle(Color.verdigrisDeep)
                                .frame(minWidth: 28)
                                .accessibilityHidden(true)
                            Text(app.t(r.1)).font(.body).foregroundStyle(Color.ink)
                                .multilineTextAlignment(.leading)
                                .fixedSize(horizontal: false, vertical: true)
                            Spacer(minLength: 8)
                            Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(Color.mutedInk)
                                .accessibilityHidden(true)
                        }
                        .padding(.horizontal, 14)
                        .padding(.vertical, 8)
                        .frame(minHeight: 56)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityIdentifier("link.\(r.0.rawValue)")
                }
            }
            .background(Color.white, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
        }
    }
}

/// Every step Pyxis suggests, one card each, plus what the bank has already said yes to.
struct SuggestionsView: View {
    @Environment(AppModel.self) private var app
    @State private var model: BusinessOverviewModel = {
        let m = BusinessOverviewModel()
        m.ranAgents = true  // the overview already started the agents
        return m
    }()

    var body: some View {
        Page(title: app.t("nav.suggestions"), subtitle: app.t("plan.subtitle")) {
            if let offer = model.offer, offer.status == "executed" {
                FinancingOfferCard(offer: offer, busy: false) {} onNotNow: {}
            }
            PlanSection(model: model)
        }
        .task(id: app.dataVersion) { await model.load(app.api) }
    }
}

struct OpportunitiesView: View {
    @Environment(AppModel.self) private var app
    var body: some View {
        Page(title: app.t("opps.title"), subtitle: app.t("opps.subtitle")) {
            OpportunitiesSection(showHeader: false)
        }
    }
}

struct MovesView: View {
    @Environment(AppModel.self) private var app
    var body: some View {
        Page(title: app.t("moves.title"), subtitle: app.t("moves.subtitle")) {
            NextMovesSection(workspace: "business", exclude: { $0.isPlan }, shown: 3, showHeader: false)
        }
    }
}
