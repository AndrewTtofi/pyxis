// "Picked for you on the Jinius Marketplace" (GET /personal/picks, web/components/marketplace/picks.tsx): items
// chosen from what the person already pays for, each with the why line and the usual buy flow (cash, Bank of
// Cyprus instalments or a smart loan, all confirmed and audited by the API). The teaser sits on the personal
// Home. CC BY-SA 4.0.
import SwiftUI

struct PicksForYou: View {
    @Environment(AppModel.self) private var app
    @State private var data: PersonalPicks?
    /// What's on screen: a pick just ordered stays (showing "Ordered") instead of vanishing on refresh, and new
    /// picks join at the end (web `useStablePicks`).
    @State private var shown: [MarketListing] = []
    @State private var interest: String?
    @State private var failed: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Label(app.t("picks.title"), systemImage: "storefront")
                .font(.title3.weight(.bold)).foregroundStyle(Color.ink)
                .labelStyle(TintedIconLabel())
                .accessibilityAddTraits(.isHeader)
            Text(app.t("picks.subtitle")).font(.subheadline).foregroundStyle(Color.mutedInk)
                .fixedSize(horizontal: false, vertical: true)
            if let data {
                if shown.isEmpty {
                    Text(app.t("picks.empty")).font(.subheadline).foregroundStyle(Color.mutedInk)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .pyxisCard()
                } else {
                    filters(data)
                    if let note = data.interests.first(where: { $0.key == interest }), let n = note.note {
                        Text(app.t.pick(n, note.noteEl))
                            .font(.body).foregroundStyle(Color.ink)
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .padding(12)
                            .background(Color.carobSoft, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                            .accessibilityIdentifier("picksNote")
                    }
                    let list = interest == nil ? shown : shown.filter { $0.interest == interest }
                    ShowMoreList(list, step: 2, name: "picks") { x in
                        MarketListingCard(x: x) { PickWhy(x: x) }
                    }
                    .id(interest ?? "all")
                    Label(app.t.pick(data.sourceNote, data.sourceNoteEl), systemImage: "info.circle")
                        .font(.footnote).foregroundStyle(Color.mutedInk)
                }
            } else if let failed {
                LoadErrorView(message: failed) { Task { await load() } }
            } else {
                LoadingCard(text: app.t("market.loading"), height: 160)
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("picks")
        .task(id: "\(app.dataVersion)-\(app.lang.rawValue)") { await load() }
    }

    private func filters(_ data: PersonalPicks) -> some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                chip(nil, app.t("picks.filter.all"))
                ForEach(data.interests) { i in chip(i.key, app.t.pick(i.label, i.labelEl)) }
            }
            .padding(.vertical, 2)
        }
        .accessibilityElement(children: .contain)
        .accessibilityLabel(app.t("picks.filter.label"))
    }

    private func chip(_ key: String?, _ label: String) -> some View {
        let on = interest == key
        return Button(label) { withAnimation { interest = key } }
            .font(.subheadline.weight(.semibold))
            .padding(.horizontal, 14).frame(minHeight: Metrics.minTap)
            .foregroundStyle(on ? Color.white : Color.ink)
            .background(on ? Color.ink : Color.white, in: Capsule())
            .overlay(Capsule().strokeBorder(on ? Color.ink : Color.hairline))
            .accessibilityAddTraits(on ? .isSelected : [])
            .accessibilityIdentifier("picksFilter.\(key ?? "all")")
    }

    private func load() async {
        do {
            let d = try await app.api.get("/personal/picks?limit=24", as: PersonalPicks.self)
            shown = Self.stable(shown, d.items)
            data = d
            failed = nil
        } catch is CancellationError {
        } catch {
            if data == nil { failed = (error as? APIError)?.message(app.lang) ?? error.localizedDescription }
        }
    }

    /// Keep the listings already on screen (refreshed where the API still has them), then add the new ones.
    static func stable(_ shown: [MarketListing], _ fresh: [MarketListing]) -> [MarketListing] {
        let byId = Dictionary(fresh.map { ($0.id, $0) }, uniquingKeysWith: { a, _ in a })
        let kept = shown.map { byId[$0.id] ?? $0 }
        let keptIds = Set(kept.map(\.id))
        return kept + fresh.filter { !keptIds.contains($0.id) }
    }
}

/// The "why" under each pick: what the person already pays for, then what the item is good for.
private struct PickWhy: View {
    @Environment(AppModel.self) private var app
    let x: MarketListing

    var body: some View {
        if let why = x.why {
            Label {
                Text(app.t.pick(why, x.whyEl)).font(.subheadline).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
            } icon: {
                Image(systemName: "sparkles").font(.footnote).foregroundStyle(Color.verdigrisDeep)
            }
            .accessibilityIdentifier("pickWhy")
        }
        if let reason = x.reason, !reason.isEmpty {
            Text(app.t.pick(reason, x.reasonEl)).font(.subheadline).foregroundStyle(Color.mutedInk)
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}

/// Personal Home, "On Jinius": the first two picks and a link to all of them.
struct PicksTeaser: View {
    @Environment(AppModel.self) private var app
    @State private var data: PersonalPicks?
    @State private var loaded = false

    var body: some View {
        Group {
            if let data, let first = data.items.first {
                VStack(alignment: .leading, spacing: 8) {
                    Label(app.t("picks.teaser.title"), systemImage: "storefront")
                        .font(.headline).foregroundStyle(Color.ink)
                        .labelStyle(TintedIconLabel())
                        .accessibilityAddTraits(.isHeader)
                    // Why once (the first pick's), then the picks themselves.
                    if let why = first.why {
                        Text(app.t.pick(why, first.whyEl)).font(.subheadline).foregroundStyle(Color.mutedInk)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    VStack(alignment: .leading, spacing: 4) {
                        ForEach(data.items) { x in
                            Label {
                                Text(app.t("picks.teaser.item", app.t.pick(x.title, x.titleEl), app.money(x.totalCents)))
                                    .font(.body).foregroundStyle(Color.ink)
                                    .fixedSize(horizontal: false, vertical: true)
                            } icon: {
                                Image(systemName: "circle.fill").font(.system(size: 6)).foregroundStyle(Color.ink)
                            }
                        }
                    }
                    Button { app.navigate(href: "/personal/offers#picks") } label: {
                        Label(app.t("picks.teaser.all"), systemImage: "chevron.right")
                            .labelStyle(TrailingIconLabel())
                            .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                            .frame(maxWidth: .infinity, minHeight: Metrics.minTap, alignment: .leading)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityIdentifier("picksTeaserAll")
                }
                .pyxisCard(fill: Color.accentSoft.opacity(0.6), stroke: Color.verdigris.opacity(0.4))
                .accessibilityElement(children: .contain)
                .accessibilityIdentifier("picksTeaser")
            } else if data == nil && !loaded {
                LoadingCard(text: app.t("market.loading"), height: 100)
            } else {
                Text(app.t("picks.empty")).font(.subheadline).foregroundStyle(Color.mutedInk)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .pyxisCard()
            }
        }
        .task(id: "\(app.dataVersion)-\(app.lang.rawValue)") {
            data = (try? await app.api.get("/personal/picks?limit=2", as: PersonalPicks.self)) ?? data
            loaded = true
        }
    }
}

/// A label with its icon in verdigris and the title in the text colour.
struct TintedIconLabel: LabelStyle {
    func makeBody(configuration: Configuration) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            configuration.icon.foregroundStyle(Color.verdigrisDeep).accessibilityHidden(true)
            configuration.title
        }
    }
}
