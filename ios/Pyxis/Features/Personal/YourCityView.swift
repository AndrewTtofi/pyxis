// Smart Nicosia for a resident (GET /city/resident, web/components/city/resident.tsx): Your city, with tabs
// For you · This weekend · Your drive · Local shops · What you owe. Each card is one sentence and one step:
// schedule the household's city bill with Bank of Cyprus (POST /city/fees/{id}/pay) or order from a local shop on
// Jinius (POST /city/resident/local/{id}/order), both after "Do this now?" and audited by the API; the others open
// the detail. The personal Home shows the headline and the top two cards (`YourCityTab`). CC BY-SA 4.0.
import SwiftUI

struct YourCityView: View {
    @Environment(AppModel.self) private var app
    @State private var tab = "for-you"

    var body: some View {
        Page(title: app.t("cityLife.p.title"), subtitle: app.t("cityLife.p.subtitle")) {
            Loaded({ [lang = app.lang] in try await $0.get("/city/resident?lang=\(lang.rawValue)", as: Resident.self) }) { r, reload in
                VStack(alignment: .leading, spacing: 16) {
                    Label(app.t("city.dataLabel", r.sourceLabel), systemImage: "building.columns")
                        .font(.footnote).foregroundStyle(Color.mutedInk)
                    Text(r.headline)
                        .font(.title3.weight(.semibold)).foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                        .accessibilityIdentifier("residentHeadline")
                    PageTabs(label: app.t("cityLife.p.tabs"), items: [
                        TabItem(id: "for-you", title: app.t("cityLife.p.tab.forYou"), count: r.cards.filter { $0.action != nil }.count),
                        TabItem(id: "weekend", title: app.t("cityLife.p.tab.weekend")),
                        TabItem(id: "route", title: app.t("cityLife.p.tab.route")),
                        TabItem(id: "local", title: app.t("cityLife.p.tab.local")),
                        TabItem(id: "fees", title: app.t("cityLife.p.tab.fees")),
                    ], selection: $tab, name: "cityLifeTab")
                    switch tab {
                    case "weekend": WeekendEvents(r: r)
                    case "route": RouteAndParking(r: r)
                    case "local": LocalShops(shops: r.shops, reload: reload)
                    case "fees":
                        VStack(alignment: .leading, spacing: 10) {
                            Text(app.t("cityLife.p.feesNote")).font(.subheadline).foregroundStyle(Color.mutedInk)
                                .fixedSize(horizontal: false, vertical: true)
                            OweCityTab(householdOnly: true)
                        }
                    default: ResidentCards(r: r, shown: 4, reload: reload)
                    }
                    DetailsDisclosure(title: app.t("cityLife.p.sampleTitle"), identifier: "citySample") {
                        Text(app.t("cityLife.p.sample")).font(.footnote).foregroundStyle(Color.mutedInk)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
        }
        .onAppear { takeTab() }
        .onChange(of: app.tabRequest) { takeTab() }
    }

    private func takeTab() {
        if let t = app.tabRequest.removeValue(forKey: "yourCity") { tab = t }
    }
}

/// Personal Home, "Your city": the headline and the top cards, with a link to the whole page.
struct YourCityTab: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Loaded({ [lang = app.lang] in try await $0.get("/city/resident?lang=\(lang.rawValue)", as: Resident.self) }) { r, reload in
            VStack(alignment: .leading, spacing: 12) {
                Label(r.headline, systemImage: "mappin.and.ellipse")
                    .font(.headline).foregroundStyle(Color.ink)
                    .labelStyle(TintedIconLabel())
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityAddTraits(.isHeader)
                ResidentCards(r: r, shown: 2, reload: reload)
                NavigationLink(value: Route.yourCity) {
                    Label(app.t("cityLife.p.all"), systemImage: "chevron.right")
                        .labelStyle(TrailingIconLabel())
                        .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                        .frame(maxWidth: .infinity, minHeight: Metrics.minTap, alignment: .leading)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityIdentifier("yourCityAll")
            }
            .accessibilityElement(children: .contain)
            .accessibilityIdentifier("homeCity")
        }
    }
}

private func cardIcon(_ kind: String) -> String {
    switch kind {
    case "fees": "building.columns"
    case "parking": "parkingsign.square"
    case "route": "point.topleft.down.to.point.bottomright.curvepath"
    case "events": "calendar"
    case "transport": "bicycle"
    default: "basket"
    }
}

private func partnerSource(_ partner: String) -> DecisionSource {
    switch partner {
    case "boc": .boc
    case "jinius": .jinius
    default: .pyxis
    }
}

/// The resident's city cards as decisions (first `shown`, then "Show more").
private struct ResidentCards: View {
    @Environment(AppModel.self) private var app
    let r: Resident
    let shown: Int
    let reload: () async -> Void

    var body: some View {
        if r.cards.isEmpty {
            Text(app.t("cityLife.p.none")).font(.subheadline).foregroundStyle(Color.mutedInk)
                .frame(maxWidth: .infinity, alignment: .leading)
                .pyxisCard()
        } else {
            ShowMoreList(r.cards, step: shown, name: "cityCards") { c in ResidentCardView(c: c, r: r, reload: reload) }
        }
    }
}

private struct ResidentCardView: View {
    @Environment(AppModel.self) private var app
    let c: Resident.Card
    let r: Resident
    let reload: () async -> Void
    @State private var asking = false
    @State private var busy = false
    @State private var done: String?
    @State private var error: String?

    var body: some View {
        let saving = (c.kind == "parking" || c.kind == "transport") ? app.t("cityLife.p.saving", app.money(c.amountCents ?? 0)) : nil
        DecisionCard(
            source: partnerSource(c.partner),
            sourceLabel: app.t("cityLife.p.partner.\(c.partner)"),
            title: c.title,
            benefit: saving,
            status: done.map { ($0, .good) },
            primary: done == nil ? c.cta : nil,
            primaryID: "cityCard.\(c.kind)",
            primaryHint: c.action != nil ? app.t("decision.hint") : nil,
            busy: busy,
            titleID: "cityCardTitle.\(c.kind)",
            onPrimary: {
                if c.action != nil { asking = true } else { app.navigate(href: c.href) }
            },
            extra: {
                Label {
                    Text(c.body).font(.body).foregroundStyle(Color.ink).fixedSize(horizontal: false, vertical: true)
                } icon: {
                    Image(systemName: cardIcon(c.kind)).foregroundStyle(Color.mutedInk)
                }
                if let error { StatusNote(text: app.t("action.failed", error), error: true) }
            },
            details: { EmptyView() }
        )
        .accessibilityIdentifier("cityCard.\(c.id)")
        .confirmDecision(isPresented: $asking, message: confirm, yesID: "confirmCity") { Task { await run() } }
    }

    private var confirm: String {
        switch c.action {
        case "pay_fee":
            return app.t("cityLife.p.payConfirm", app.money(c.amountCents ?? 0), r.feesNextDue.map { app.date($0, .long) } ?? "")
        case "order_local":
            let shop = r.shops.first { $0.id == c.targetId }?.name ?? ""
            return app.t("cityLife.p.orderConfirm", shop, app.money(c.amountCents ?? 0))
        default: return ""
        }
    }

    private func run() async {
        guard let target = c.targetId else { return }
        busy = true
        error = nil
        defer { busy = false }
        do {
            if c.action == "pay_fee" {
                let _: CityFees.Item = try await app.api.post("/city/fees/\(target)/pay", FeePayRequest(method: "boc"))
                done = app.t("cityLife.p.scheduled")
            } else if c.action == "order_local" {
                let shop: LocalShop = try await app.api.post("/city/resident/local/\(target)/order")
                done = app.t("cityLife.p.ordered", shop.reference ?? "")
            }
            app.dataChanged()
        } catch let e as APIError {
            error = e.message(app.lang)
        } catch {
            self.error = error.localizedDescription
        }
    }
}

private struct WeekendEvents: View {
    @Environment(AppModel.self) private var app
    let r: Resident

    var body: some View {
        let dates = "\(app.date(r.weekendStart))–\(app.date(r.weekendEnd))"
        VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: app.t("cityLife.p.weekendTitle", dates), subtitle: app.t("cityLife.p.weekendSubtitle"))
            if r.weekend.isEmpty {
                Text(app.t("cityLife.p.noWeekend")).font(.subheadline).foregroundStyle(Color.mutedInk).pyxisCard()
            } else {
                ShowMoreList(r.weekend, step: 4, name: "weekend", spacing: 10) { e in
                    VStack(alignment: .leading, spacing: 6) {
                        HStack(alignment: .firstTextBaseline, spacing: 10) {
                            Text(e.name).font(.body.weight(.semibold)).foregroundStyle(Color.ink)
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .fixedSize(horizontal: false, vertical: true)
                            Pill(text: e.free ? app.t("cityLife.p.free") : app.t("cityLife.p.price", app.money(e.priceCents)),
                                 fill: e.free ? .accentSoft : .limestoneDeep, foreground: e.free ? .verdigrisDeep : .ink)
                        }
                        Text("\(app.date(e.day)) · \(e.time) · \(e.place)")
                            .font(.subheadline).foregroundStyle(Color.mutedInk)
                            .fixedSize(horizontal: false, vertical: true)
                        if let url = URL(string: e.url) {
                            Link(destination: url) {
                                Label("nicosia.org.cy", systemImage: "arrow.up.right.square")
                                    .labelStyle(TrailingIconLabel())
                                    .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                                    .frame(minHeight: Metrics.minTap)
                            }
                            .accessibilityLabel(app.t("cityLife.p.eventLink", e.name))
                        }
                    }
                    .pyxisCard(padding: 14)
                    .accessibilityElement(children: .contain)
                }
            }
        }
    }
}

private struct RouteAndParking: View {
    @Environment(AppModel.self) private var app
    let r: Resident

    private func money(_ c: Int) -> String { app.money(c, precise: c % 100 != 0) }

    var body: some View {
        let p = r.parking
        VStack(alignment: .leading, spacing: 16) {
            VStack(alignment: .leading, spacing: 10) {
                SectionHeader(title: app.t("cityLife.p.routeTitle", r.routeName), subtitle: app.t("cityLife.p.routeFrom", r.homeLabel))
                Label {
                    Text(r.closures.isEmpty ? app.t("cityLife.p.noClosures") : app.t("cityLife.p.closures", r.closures.joined(separator: ", ")))
                        .font(.body).foregroundStyle(Color.ink).fixedSize(horizontal: false, vertical: true)
                } icon: {
                    Image(systemName: "car").foregroundStyle(Color.mutedInk)
                }
                if !r.works.isEmpty {
                    Text(app.t("cityLife.p.works")).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                    ForEach(r.works) { w in
                        VStack(alignment: .leading, spacing: 2) {
                            Text(w.name).font(.body.weight(.semibold)).foregroundStyle(Color.ink)
                            Text("\(app.date(w.start)) – \(app.date(w.end)) · \(w.place)")
                                .font(.subheadline).foregroundStyle(Color.mutedInk)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                        .accessibilityElement(children: .combine)
                    }
                }
            }
            .pyxisCard()
            VStack(alignment: .leading, spacing: 8) {
                Text(app.t("cityLife.p.parkingTitle")).font(.headline).foregroundStyle(Color.ink).accessibilityAddTraits(.isHeader)
                Text(app.t("cityLife.p.parking", money(p.monthCents), String(p.tripsMonth), p.carPark,
                           money(p.carParkCentsPerHour), money(p.streetCentsPerHour), String(p.walkMinutes)))
                    .font(.body).foregroundStyle(Color.ink).fixedSize(horizontal: false, vertical: true)
                if p.savingMonthCents > 0 {
                    Text(app.t("cityLife.p.parkingSave", money(p.savingMonthCents)))
                        .font(.title3.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .pyxisCard()
        }
    }
}

private struct LocalShops: View {
    @Environment(AppModel.self) private var app
    let shops: [LocalShop]
    let reload: () async -> Void
    @State private var ordering: LocalShop?
    @State private var busy: String?
    @State private var error: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: app.t("cityLife.p.localTitle"), subtitle: app.t("cityLife.p.localSubtitle"))
            if let error { StatusNote(text: app.t("action.failed", error), error: true) }
            ShowMoreList(shops, step: 3, name: "localShops") { s in
                DecisionCard(
                    source: .jinius,
                    sourceLabel: "\(s.street) · Jinius",
                    title: s.name,
                    benefit: app.money(s.basketCents),
                    status: s.ordered ? (app.t("cityLife.p.ordered", s.reference ?? ""), .good) : nil,
                    primary: s.ordered ? nil : app.t("cityLife.p.order"),
                    primaryID: "localOrder.\(s.id)",
                    primaryHint: app.t("decision.hint"),
                    busy: busy == s.id,
                    titleID: "localTitle.\(s.id)",
                    onPrimary: { ordering = s },
                    extra: {
                        Text("\(s.what) · \(app.t("cityLife.p.pickup", s.pickup))")
                            .font(.body).foregroundStyle(Color.ink).fixedSize(horizontal: false, vertical: true)
                    },
                    details: { EmptyView() }
                )
                .accessibilityIdentifier("local.\(s.id)")
            }
        }
        .confirmDecision(item: $ordering, yesID: "confirmLocal", message: { s in
            app.t("cityLife.p.orderConfirm", s.name, app.money(s.basketCents))
        }) { s in
            Task { await order(s) }
        }
    }

    private func order(_ s: LocalShop) async {
        busy = s.id
        error = nil
        defer { busy = nil }
        do {
            let _: LocalShop = try await app.api.post("/city/resident/local/\(s.id)/order")
            app.dataChanged()
            await reload()
        } catch let e as APIError {
            error = e.message(app.lang)
        } catch {
            self.error = error.localizedDescription
        }
    }
}
