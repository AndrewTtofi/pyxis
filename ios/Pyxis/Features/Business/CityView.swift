// Smart Nicosia (web /city, web/components/city/*), one tab at a time like the web: Your street (what the
// city's calendar does to sales, Pyxis's suggestions) · Events (footfall chart, events) · Today (weather risk)
// · What you owe (Nicosia Municipality's fees, schedule via Bank of Cyprus or pay by card on JCCsmart, after
// "Do this now?") · For the city (the "Economic pulse" PDF, parking prices that follow the street) ·
// Roadworks (the shop's bridge offer and the policy simulator, k-anonymous). CC BY-SA 4.0.
import Charts
import SwiftUI

struct CityView: View {
    @Environment(AppModel.self) private var app
    @State private var tab = "street"

    var body: some View {
        Page(title: app.t("nav.city"), subtitle: app.t("city.subtitle")) {
            PageTabs(label: app.t("city.tabs.label"), items: [
                TabItem(id: "street", title: app.t("city.tabs.street")),
                TabItem(id: "events", title: app.t("city.tabs.events")),
                TabItem(id: "today", title: app.t("city.tabs.today")),
                TabItem(id: "owe", title: app.t("city.tabs.owe")),
                TabItem(id: "municipality", title: app.t("city.tabs.municipality")),
                TabItem(id: "roadworks", title: app.t("city.tabs.roadworks")),
            ], selection: $tab, name: "cityTab")
            switch tab {
            case "events", "street":
                Loaded({ [lang = app.lang] in try await $0.get("/city/overview?lang=\(lang.rawValue)", as: CityOverview.self) }) { c, _ in
                    if tab == "events" { CityEventsTab(c: c) } else { CityStreetTab(c: c) }
                }
            case "today": WeatherRiskCard()
            case "owe": OweCityTab()
            case "municipality":
                VStack(alignment: .leading, spacing: 20) {
                    PulseDownload()
                    ParkingPricingSection()
                }
            case "roadworks":
                VStack(alignment: .leading, spacing: 20) {
                    ShopRoadworksOffer()
                    RoadworksSimulator()
                }
            default: EmptyView()
            }
        }
        .onAppear { if let t = app.tabRequest.removeValue(forKey: "city") { tab = t } }
        .onChange(of: app.tabRequest) { if let t = app.tabRequest.removeValue(forKey: "city") { tab = t } }
    }
}

// MARK: Your street

private struct CityStreetTab: View {
    @Environment(AppModel.self) private var app
    let c: CityOverview

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            VStack(alignment: .leading, spacing: 8) {
                Label(app.t("city.where", c.shop.street, c.shop.area), systemImage: "mappin.and.ellipse")
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(Color.verdigrisDeep)
                Text(headline)
                    .font(.title3.weight(.bold))
                    .foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("cityHeadline")
                Text(app.money(c.totalEffectCents, sign: true))
                    .font(.largeTitle.weight(.bold)).monospacedDigit()
                    .foregroundStyle(c.totalEffectCents >= 0 ? Color.verdigrisDeep : Color.shortfall)
                    .accessibilityLabel(app.t("city.effect"))
                    .accessibilityValue(app.money(c.totalEffectCents, sign: true))
                if c.signalEnabled {
                    Text(app.t("city.headline.body")).font(.subheadline).foregroundStyle(Color.mutedInk)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            .pyxisCard()

            if !c.suggestions.isEmpty {
                SectionHeader(title: app.t("city.suggestions"))
                ShowMoreList(c.suggestions, step: 3, name: "citySuggestions") { s in
                    DecisionCard(
                        source: s.partner == "jinius" ? .jinius : s.partner == "boc" ? .boc : .pyxis,
                        sourceLabel: app.t("city.partner.\(s.partner)"),
                        title: s.title,
                        primary: s.href == nil ? nil : s.cta,
                        primaryIcon: "chevron.right",
                        primaryID: "citySuggestion.\(s.id)",
                        primaryHint: s.cta.map { app.t("a11y.opens", $0) },
                        onPrimary: { if let href = s.href { app.navigate(href: href) } }
                    ) {
                        DetailsDisclosure {
                            Text(s.body).font(.body).foregroundStyle(Color.ink).fixedSize(horizontal: false, vertical: true)
                        }
                    }
                }
            }
            Label(c.sourceNote, systemImage: "info.circle").font(.footnote).foregroundStyle(Color.mutedInk)
        }
    }

    private var headline: String {
        let amount = app.money(abs(c.totalEffectCents))
        if !c.signalEnabled { return app.t("city.off") }
        if c.totalEffectCents > 0 { return app.t("city.headline.up", amount) }
        if c.totalEffectCents < 0 { return app.t("city.headline.down", amount) }
        return app.t("city.headline.none")
    }
}

// MARK: Events

private struct CityEventsTab: View {
    @Environment(AppModel.self) private var app
    let c: CityOverview

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            SectionHeader(title: app.t("city.events.title"), subtitle: app.t("city.events.subtitle"))
            ShowMoreList(c.events, step: 3, name: "cityEvents") { e in
                HStack(alignment: .top, spacing: 12) {
                    Image(systemName: icon(e.kind)).foregroundStyle(Color.verdigrisDeep).frame(width: 24).accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 3) {
                        Text(e.name).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                            .fixedSize(horizontal: false, vertical: true)
                        Text("\(app.t("city.kind.\(e.kind)")) · \(app.date(e.start)) – \(app.date(e.end))")
                            .font(.footnote).foregroundStyle(Color.mutedInk)
                    }
                    Spacer(minLength: 8)
                    if let eff = e.effectCents, e.inForecast {
                        Text(app.money(eff, sign: true)).font(.subheadline.weight(.semibold)).monospacedDigit()
                            .foregroundStyle(eff >= 0 ? Color.verdigrisDeep : Color.shortfall)
                    } else {
                        Text(app.t("city.notice")).font(.caption).foregroundStyle(Color.mutedInk)
                    }
                }
                .pyxisCard(padding: 12)
                .accessibilityElement(children: .combine)
            }

            VStack(alignment: .leading, spacing: 8) {
                Text(app.t("city.footfall")).font(.headline).foregroundStyle(Color.ink)
                Chart(c.weeks) { w in
                    BarMark(x: .value("Week", Fmt.day(w.start) ?? .now, unit: .weekOfYear),
                            y: .value("Footfall", w.footfallIndex))
                        .foregroundStyle(w.footfallIndex >= 100 ? Color.verdigris : Color.carob)
                        .cornerRadius(3)
                        .accessibilityLabel(app.t("city.weekOf", app.date(w.start)))
                        .accessibilityValue(app.t("city.indexValue", String(w.footfallIndex), app.money(w.effectCents, sign: true)))
                    RuleMark(y: .value("Normal", 100))
                        .foregroundStyle(Color.ink.opacity(0.4))
                        .lineStyle(StrokeStyle(lineWidth: 1, dash: [4, 3]))
                        .accessibilityHidden(true)
                }
                .chartXAxis { monthAxis(app.lang, grid: false) }
                .frame(height: 180)
                .accessibilityLabel(app.t("city.footfall"))
                Text(app.t("city.footfallNote")).font(.caption).foregroundStyle(Color.mutedInk)
            }
            .pyxisCard()
        }
    }

    private func icon(_ kind: String) -> String {
        switch kind {
        case "market": "cart"
        case "festival": "sparkles"
        case "sales": "tag"
        case "roadworks": "cone"
        case "parking": "parkingsign"
        default: "calendar"
        }
    }
}

// MARK: Today: weather risk

private struct WeatherRiskCard: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Loaded({ [lang = app.lang] in try await $0.get("/city/weather?lang=\(lang.rawValue)", as: CityWeather.self) }) { w, _ in
            VStack(alignment: .leading, spacing: 12) {
                SectionHeader(title: app.t("city.weather.title"))
                VStack(alignment: .leading, spacing: 10) {
                    StatusPill(text: w.totalEffectCents < 0 ? app.t("status.soon") : app.t("status.ok"),
                               tone: w.totalEffectCents < 0 ? .warn : .good)
                    Text(w.summary)
                        .font(.body.weight(.semibold))
                        .foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                        .accessibilityIdentifier("weatherSummary")
                    DetailsDisclosure(title: app.t("city.weather.days"), identifier: "weatherDays") {
                        VStack(alignment: .leading, spacing: 0) {
                            ForEach(w.days) { d in
                                HStack(spacing: 10) {
                                    Image(systemName: d.rainMm >= 0.5 ? "cloud.rain" : "sun.max")
                                        .foregroundStyle(d.effectCents < 0 ? Color.carobDeep : Color.verdigrisDeep)
                                        .frame(width: 24).accessibilityHidden(true)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(app.date(d.date, .dayMonth)).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                                        Text(dayLine(d)).font(.footnote).foregroundStyle(Color.mutedInk)
                                    }
                                    Spacer(minLength: 8)
                                    if d.effectCents < 0 {
                                        Text(app.money(d.effectCents, sign: true)).font(.subheadline.weight(.semibold))
                                            .monospacedDigit().foregroundStyle(Color.carobDeep)
                                    }
                                }
                                .padding(.vertical, 8)
                                .accessibilityElement(children: .combine)
                            }
                        }
                    }
                    Text(app.t("city.weather.subtitle")).font(.footnote).foregroundStyle(Color.mutedInk)
                        .fixedSize(horizontal: false, vertical: true)
                }
                .pyxisCard()
            }
        }
    }

    private func dayLine(_ d: CityWeather.Day) -> String {
        var s = "\(app.t("city.weather.rain", Fmt.number(d.rainMm, app.lang, fraction: 1))) · \(Fmt.number(d.tempMaxC.rounded(), app.lang))°C"
        if d.marketDay { s += " · " + app.t("city.weather.market") }
        return s
    }
}

// MARK: What you owe the city

/// "What you owe the city". `householdOnly`: the resident's city (Your city → What you owe) shows only the
/// household's fees.
struct OweCityTab: View {
    @Environment(AppModel.self) private var app
    @State private var payer: String
    private let householdOnly: Bool

    init(householdOnly: Bool = false) {
        self.householdOnly = householdOnly
        _payer = State(initialValue: householdOnly ? "household" : "business")
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            SectionHeader(title: app.t("city.owe.title"), subtitle: app.t("city.owe.subtitle"))
            if app.accountType == .both && !householdOnly {
                Picker(app.t("city.owe.who"), selection: $payer) {
                    Text(app.t("city.owe.business")).tag("business")
                    Text(app.t("city.owe.household")).tag("household")
                }
                .pickerStyle(.segmented)
                .frame(minHeight: Metrics.minTap)
                .accessibilityIdentifier("owePayer")
            }
            Loaded({ [lang = app.lang, payer = payer] in
                try await $0.get("/city/fees?lang=\(lang.rawValue)&payer=\(payer)", as: CityFees.self)
            }) { data, reload in
                fees(data, reload: reload)
            }
            .id(payer)
        }
    }

    @ViewBuilder
    private func fees(_ data: CityFees, reload: @escaping () async -> Void) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(data.totalCents > 0 && data.nextDue != nil
                 ? app.t("city.owe.total", app.money(data.totalCents), app.date(data.nextDue ?? "", .long))
                 : app.t("city.owe.nothing"))
                .font(.headline)
                .foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("oweTotal")
            Label(data.forecastNote, systemImage: "calendar.badge.clock")
                .font(.subheadline)
                .foregroundStyle(Color.verdigrisDeep)
                .fixedSize(horizontal: false, vertical: true)
                .pyxisCard(padding: 12, fill: .accentSoft, stroke: .clear)
            ShowMoreList(data.items, step: 3, name: "fees") { item in
                FeeCard(item: item, payee: data.payee, account: data.payeeAccount, reload: reload)
            }
            DetailsDisclosure(title: app.t("city.owe.sources"), identifier: "oweSources") {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(data.notOwed) { n in
                        Text("\(n.name): \(n.reason)").foregroundStyle(Color.mutedInk)
                    }
                    ForEach(data.facts) { f in
                        VStack(alignment: .leading, spacing: 2) {
                            Text(f.text).foregroundStyle(Color.ink)
                            if let url = URL(string: f.url) {
                                Link(f.source, destination: url).font(.footnote.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                                    .frame(minHeight: Metrics.minTap)
                            }
                        }
                    }
                    Text(data.dueNote).foregroundStyle(Color.mutedInk)
                }
                .font(.subheadline)
                .fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}

private struct FeeCard: View {
    @Environment(AppModel.self) private var app
    @Environment(\.openURL) private var openURL
    let item: CityFees.Item
    let payee: String
    let account: String
    let reload: () async -> Void
    @State private var confirming: String?
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        let scheduled = item.status == "scheduled"
        let link = item.status == "link" ? item.payment?.payUrl.flatMap(URL.init(string:)) : nil
        DecisionCard(
            source: .boc,
            sourceLabel: payee,
            title: item.name,
            benefit: "\(app.money(item.amountCents)) · \(app.t("city.owe.due", app.date(item.due, .long)))",
            status: status(scheduled),
            primary: scheduled ? nil : app.t("city.owe.payBoc"),
            primaryIcon: "building.columns",
            primaryID: "feeBoc.\(item.id)",
            primaryHint: app.t("decision.hint"),
            busy: busy,
            onPrimary: { confirming = "boc" },
            extra: {
                if !scheduled {
                    if let link {
                        Button {
                            openURL(link)
                        } label: {
                            Label(app.t("city.owe.openJcc"), systemImage: "arrow.up.right.square").frame(maxWidth: .infinity)
                        }
                        .buttonStyle(SecondaryButtonStyle(tint: .ink))
                        .accessibilityIdentifier("feeOpenJcc.\(item.id)")
                    }
                }
                if let error { StatusNote(text: app.t("action.failed", error), error: true) }
            },
            details: {
                VStack(alignment: .leading, spacing: 4) {
                    if !scheduled && link == nil {
                        Button {
                            confirming = "jcc"
                        } label: {
                            Label(app.t("city.owe.payJcc"), systemImage: "creditcard").frame(maxWidth: .infinity)
                        }
                        .buttonStyle(SecondaryButtonStyle(tint: .ink))
                        .disabled(busy)
                        .accessibilityIdentifier("feeJcc.\(item.id)")
                    }
                    DetailsDisclosure {
                        Text(item.basis).font(.subheadline).foregroundStyle(Color.ink).fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
        )
        .accessibilityIdentifier("fee.\(item.id)")
        .confirmDecision(item: $confirming, yesID: "confirmFee", message: { method in
            let amount = app.money(item.amountCents)
            return method == "boc"
                ? app.t("city.owe.confirmBoc", amount, payee, account, app.date(item.due, .long))
                : app.t("city.owe.confirmJcc", amount, payee)
        }) { method in
            Task { await pay(method) }
        }
    }

    private func status(_ scheduled: Bool) -> (String, StatusTone)? {
        if scheduled {
            let date = app.date(item.payment?.executionDate ?? item.due, .long)
            return (app.t("city.owe.scheduled", date, item.payment?.reference ?? ""), .good)
        }
        return item.estimate ? (app.t("city.owe.estimate"), .info) : nil
    }

    private func pay(_ method: String) async {
        busy = true
        error = nil
        defer { busy = false }
        do {
            let out: CityFees.Item = try await app.api.post("/city/fees/\(item.id)/pay", FeePayRequest(method: method))
            if method == "jcc", let url = out.payment?.payUrl.flatMap(URL.init(string:)) { openURL(url) }
            await reload()
        } catch let e as APIError {
            error = e.message(app.lang)
        } catch {
            self.error = error.localizedDescription
        }
    }
}

// MARK: For the city: the Economic pulse PDF and parking prices

private struct PulseDownload: View {
    @Environment(AppModel.self) private var app
    @State private var pdfURL: URL?
    @State private var busy = false
    @State private var failed = false

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Button {
                Task { await download() }
            } label: {
                HStack {
                    if busy { ProgressView().tint(.white) } else { Image(systemName: "arrow.down.doc").accessibilityHidden(true) }
                    Text(busy ? app.t("city.pulse.busy") : app.t("city.pulse.download"))
                }
                .frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(busy)
            .accessibilityIdentifier("pulsePDF")
            Text(app.t("city.pulse.note")).font(.footnote).foregroundStyle(Color.mutedInk)
            if failed { StatusNote(text: app.t("city.pulse.failed"), error: true) }
        }
        .pyxisCard()
        .sheet(item: Binding(get: { pdfURL.map(SharedFile.init) }, set: { if $0 == nil { pdfURL = nil } })) { file in
            ShareSheet(items: [file.url])
        }
    }

    private func download() async {
        busy = true
        failed = false
        defer { busy = false }
        do {
            let data = try await app.api.raw("GET", "/city/pulse.pdf?lang=\(app.lang.rawValue)", accept: "application/pdf")
            let name = app.lang == .el ? "Pyxis-palmos-Lefkosias.pdf" : "Pyxis-Nicosia-pulse.pdf"
            let url = FileManager.default.temporaryDirectory.appendingPathComponent(name)
            try data.write(to: url, options: .atomic)
            pdfURL = url
        } catch {
            failed = true
        }
    }
}

private struct ParkingPricingSection: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Loaded({ [lang = app.lang] in try await $0.get("/city/parking-pricing?lang=\(lang.rawValue)", as: ParkingPricing.self) }) { p, _ in
            VStack(alignment: .leading, spacing: 12) {
                SectionHeader(title: app.t("city.parking.title"))
                Text(p.summary).font(.body.weight(.semibold)).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                ShowMoreList(p.areas, step: 3, name: "parking") { a in area(a, base: p.baseCents) }
                DetailsDisclosure(title: app.t("decision.details"), identifier: "parkingAbout") {
                    Text(app.t("city.parking.subtitle", price(p.baseCents)))
                        .font(.footnote).foregroundStyle(Color.mutedInk).fixedSize(horizontal: false, vertical: true)
                }
            }
        }
    }

    private func price(_ cents: Int) -> String { app.money(cents, precise: true) }

    private func area(_ a: ParkingPricing.Area, base: Int) -> some View {
        let now = a.weeks.first
        return VStack(alignment: .leading, spacing: 6) {
            Text(a.carPark).font(.headline).foregroundStyle(Color.ink)
            Text(app.t("city.parking.near", a.street, String(a.distanceM))).font(.footnote).foregroundStyle(Color.mutedInk)
            if let now {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text(app.t("city.parking.now", price(now.priceCents)))
                        .font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                    change(now.changeCents)
                }
                if !now.reasons.isEmpty {
                    Text(app.t("city.parking.why", now.reasons.joined(separator: ", ")))
                        .font(.footnote).foregroundStyle(Color.mutedInk).fixedSize(horizontal: false, vertical: true)
                }
            }
            DetailsDisclosure(title: app.t("city.parking.weeks"), identifier: "parkingWeeks.\(a.carPark)") {
                VStack(spacing: 6) {
                    ForEach(a.weeks.dropFirst()) { w in
                        HStack {
                            Text(app.date(w.start)).font(.subheadline).foregroundStyle(Color.mutedInk)
                            Spacer()
                            Text(price(w.priceCents)).font(.subheadline.weight(.semibold)).monospacedDigit().foregroundStyle(Color.ink)
                            change(w.changeCents)
                        }
                        .accessibilityElement(children: .combine)
                    }
                }
            }
        }
        .pyxisCard(padding: 12)
    }

    /// Higher / lower / usual price as symbol + colour + word.
    @ViewBuilder
    private func change(_ cents: Int) -> some View {
        if cents > 0 {
            StatusPill(text: app.t("city.parking.up", price(cents)), tone: .warn)
        } else if cents < 0 {
            StatusPill(text: app.t("city.parking.down", price(-cents)), tone: .good)
        } else {
            StatusPill(text: app.t("city.parking.same"), tone: .info)
        }
    }
}

// MARK: Roadworks: the shop's bridge offer

private struct ShopRoadworksOffer: View {
    @Environment(AppModel.self) private var app
    @State private var confirming = false
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        Loaded({ [lang = app.lang] in
            try await $0.get("/city/roadworks?lang=\(lang.rawValue)&works_id=roadworks-onasagorou-2027&shift_weeks=0", as: Roadworks.self)
        }) { r, reload in
            if let offer = r.shopOffer {
                card(r, offer, reload: reload)
            }
        }
    }

    private func card(_ r: Roadworks, _ offer: Roadworks.ShopOffer, reload: @escaping () async -> Void) -> some View {
        let sent = r.requests.last { $0.audience == "shop" }
        let works = r.works.first { $0.id == r.selected }
        let dates = "\(app.date(offer.start)) – \(app.date(offer.end))"
        return DecisionCard(
            source: .boc,
            title: app.t("city.shopBridge.title", works?.name ?? "", dates),
            benefit: app.t("city.shopBridge.lead", app.money(offer.lostSalesCents)),
            status: sent.map { (app.t("city.shopBridge.sent", $0.ref), .good) },
            primary: sent == nil ? app.t("city.shopBridge.button") : nil,
            primaryIcon: "building.columns",
            primaryID: "shopBridge",
            primaryHint: app.t("decision.hint"),
            busy: busy,
            onPrimary: { confirming = true },
            extra: {
                if let error { StatusNote(text: app.t("action.failed", error), error: true) }
            },
            details: {
                DetailsDisclosure(identifier: "shopBridgeDetails") {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(app.t("city.shopBridge.body", app.money(offer.lostSalesCents), app.t("city.shopBridge.product"),
                                   app.money(offer.amountCents), String(offer.termMonths), app.money(offer.monthlyCents)))
                        Text(app.t("city.shopBridge.rate", Fmt.number(offer.apr * 100, app.lang, fraction: 1)))
                            .foregroundStyle(Color.mutedInk)
                    }
                    .font(.subheadline)
                    .foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                }
            }
        )
        .accessibilityIdentifier("shopBridgeCard")
        .confirmDecision(isPresented: $confirming, message: app.t("city.shopBridge.confirm"), yesID: "confirmShopBridge") {
            Task {
                busy = true
                error = nil
                defer { busy = false }
                do {
                    let _: Roadworks.Request = try await app.api.post(
                        "/city/roadworks/bridge", BridgeRequestBody(worksId: r.selected, shiftWeeks: 0, audience: "shop"))
                    await reload()
                } catch let e as APIError {
                    error = e.message(app.lang)
                } catch {
                    self.error = error.localizedDescription
                }
            }
        }
    }
}

// MARK: Roadworks policy simulator

struct RoadworksSimulator: View {
    @Environment(AppModel.self) private var app
    @State private var worksId = "roadworks-onasagorou-2027"
    @State private var shift = 0
    @State private var data: Roadworks?
    @State private var loading = false
    @State private var loadError: String?
    @State private var confirming = false
    @State private var sending = false
    @State private var sendError: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            SectionHeader(title: app.t("city.sim.title"), subtitle: app.t("city.sim.subtitle"))
            if let data {
                controls(data)
                compare(data)
                Text(data.insight)
                    .font(.body)
                    .foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.leading, 10)
                    .overlay(alignment: .leading) { Rectangle().fill(Color.verdigris).frame(width: 3) }
                    .accessibilityIdentifier("simInsight")
                streetBridge(data)
                DetailsDisclosure(title: app.t("city.sim.more"), identifier: "simStreets") {
                    streets(data)
                }
                Text(app.t("city.sim.kNote", String(data.kMin))
                     + (data.groupsHidden > 0 ? " " + app.t("city.sim.hidden", String(data.groupsHidden)) : ""))
                    .font(.footnote).foregroundStyle(Color.mutedInk)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("simKNote")
            } else if let loadError {
                LoadErrorView(message: loadError) { Task { await load() } }
            } else {
                LoadingCard(text: app.t("p.loading"), height: 200)
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("roadworksSim")
        .task(id: "\(worksId)-\(shift)-\(app.lang.rawValue)-\(app.dataVersion)") {
            // Wait a moment so tapping + several times asks the API once.
            if data != nil { try? await Task.sleep(for: .milliseconds(250)) }
            guard !Task.isCancelled else { return }
            await load()
        }
    }

    private func load() async {
        loading = true
        defer { loading = false }
        do {
            let r: Roadworks = try await app.api.get(
                "/city/roadworks?lang=\(app.lang.rawValue)&works_id=\(worksId)&shift_weeks=\(shift)")
            data = r
            loadError = nil
        } catch is CancellationError {
        } catch {
            if data == nil { loadError = error.localizedDescription }
        }
    }

    private func span(_ s: Roadworks.Scenario) -> String { "\(app.date(s.start)) – \(app.date(s.end))" }

    private func shiftText(_ n: Int) -> String {
        n == 0 ? app.t("city.sim.asPlanned") : n == 1 ? app.t("city.sim.week1") : app.t("city.sim.weeks", String(n))
    }

    @ViewBuilder
    private func controls(_ r: Roadworks) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            VStack(alignment: .leading, spacing: 4) {
                Text(app.t("city.sim.works")).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                Picker(app.t("city.sim.works"), selection: Binding(get: { worksId }, set: { worksId = $0; shift = 0 })) {
                    ForEach(r.works) { w in
                        Text("\(w.name) (\(app.date(w.start)) – \(app.date(w.end)))").tag(w.id)
                    }
                }
                .pickerStyle(.menu)
                .frame(maxWidth: .infinity, minHeight: Metrics.minTap, alignment: .leading)
                .accessibilityIdentifier("simWorks")
                if let w = r.works.first(where: { $0.id == worksId }) {
                    Text("\(w.place) · \(r.source)").font(.footnote).foregroundStyle(Color.mutedInk)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            VStack(alignment: .leading, spacing: 6) {
                Text(app.t("city.sim.move")).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                HStack(spacing: 10) {
                    stepButton("minus", label: app.t("city.sim.earlier"), id: "simEarlier", enabled: shift > r.shiftMin) { shift -= 1 }
                    Text(shiftText(shift))
                        .font(.headline)
                        .monospacedDigit()
                        .foregroundStyle(Color.ink)
                        .frame(maxWidth: .infinity)
                        .accessibilityLabel(app.t("city.sim.move"))
                        .accessibilityValue(shiftText(shift))
                        .accessibilityIdentifier("simShift")
                        .accessibilityAdjustableAction { dir in
                            switch dir {
                            case .increment: if shift < r.shiftMax { shift += 1 }
                            case .decrement: if shift > r.shiftMin { shift -= 1 }
                            default: break
                            }
                        }
                    stepButton("plus", label: app.t("city.sim.later"), id: "simLater", enabled: shift < r.shiftMax) { shift += 1 }
                }
                if r.best.shiftWeeks != shift && r.best.belowBuffer <= r.moved.belowBuffer {
                    Button(app.t("city.sim.useBest", String(r.best.shiftWeeks), span(r.best))) { shift = r.best.shiftWeeks }
                        .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                        .accessibilityIdentifier("simUseBest")
                }
            }
        }
        .pyxisCard()
    }

    private func stepButton(_ icon: String, label: String, id: String, enabled: Bool, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: icon)
                .font(.title3.weight(.bold))
                .frame(width: Metrics.minTap + 4, height: Metrics.minTap + 4)
                .background(enabled ? Color.accentSoft : Color.limestoneDeep, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                .foregroundStyle(enabled ? Color.verdigrisDeep : Color.mutedInk)
        }
        .buttonStyle(.plain)
        .disabled(!enabled)
        .accessibilityLabel(label)
        .accessibilityIdentifier(id)
    }

    @ViewBuilder
    private func compare(_ r: Roadworks) -> some View {
        let p = r.planned, m = r.moved
        let rows: [(String, String, Int, Int, (Int) -> String)] = [
            ("below", app.t("city.sim.row.below"), p.belowBuffer, m.belowBuffer, { String($0) }),
            ("pushed", app.t("city.sim.row.pushed"), p.pushedBelow, m.pushedBelow, { String($0) }),
            ("sales", app.t("city.sim.row.sales"), p.salesAtRiskCents, m.salesAtRiskCents, { app.money($0) }),
            ("bridge", app.t("city.sim.row.bridge"), p.bridgeCents, m.bridgeCents, { app.money($0) }),
        ]
        VStack(alignment: .leading, spacing: 8) {
            ForEach(rows, id: \.0) { key, label, a, b, fmt in
                VStack(alignment: .leading, spacing: 4) {
                    Text(label).font(.subheadline).foregroundStyle(Color.mutedInk).fixedSize(horizontal: false, vertical: true)
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        Text(fmt(a)).font(.subheadline).monospacedDigit().foregroundStyle(Color.mutedInk)
                        Image(systemName: "arrow.right").font(.caption).foregroundStyle(Color.mutedInk).accessibilityHidden(true)
                        Text(fmt(b)).font(.title3.weight(.bold)).monospacedDigit()
                            .foregroundStyle(b < a ? Color.verdigrisDeep : b > a ? Color.carobDeep : Color.ink)
                        Spacer(minLength: 4)
                        if b < a { StatusPill(text: app.t("city.sim.better"), tone: .good) }
                        if b > a { StatusPill(text: app.t("city.sim.worse"), tone: .warn) }
                    }
                }
                .pyxisCard(padding: 12)
                .accessibilityElement(children: .ignore)
                .accessibilityLabel(label)
                .accessibilityValue(app.t("city.sim.compareValue", fmt(a), fmt(b)))
                .accessibilityIdentifier("sim.\(key)")
            }
            Text(app.t("city.sim.dates", span(p), span(m))).font(.footnote).foregroundStyle(Color.mutedInk)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    @ViewBuilder
    private func streetBridge(_ r: Roadworks) -> some View {
        let m = r.moved
        let sent = r.requests.filter { $0.audience == "street" && $0.worksId == worksId }
        // Already proposed for these works and dates: no second button (another date can still be proposed).
        let done = sent.contains { $0.shiftWeeks == shift }
        DecisionCard(
            source: .boc,
            title: app.t("city.sim.bridgeTitle"),
            benefit: m.belowBuffer > 0 ? app.t("city.sim.bridgeBody", span(m), app.money(m.bridgeCents), String(m.belowBuffer))
                : app.t("city.sim.bridgeNone"),
            primary: m.belowBuffer > 0 && !done ? app.t("city.sim.bridgeButton") : nil,
            primaryIcon: "paperplane",
            primaryID: "streetBridge",
            primaryHint: app.t("decision.hint"),
            busy: sending,
            onPrimary: { confirming = true },
            extra: {
                ForEach(sent) { s in
                    StatusPill(text: app.t("city.sim.bridgeSent", s.ref, String(s.businesses), app.money(s.amountCents)), tone: .good)
                        .accessibilityIdentifier("streetBridgeSent")
                }
                if let sendError { StatusNote(text: app.t("action.failed", sendError), error: true) }
            },
            details: { EmptyView() }
        )
        .confirmDecision(isPresented: $confirming, message: app.t("city.sim.bridgeConfirm"), yesID: "confirmStreetBridge") {
            Task {
                sending = true
                sendError = nil
                defer { sending = false }
                do {
                    let _: Roadworks.Request = try await app.api.post(
                        "/city/roadworks/bridge", BridgeRequestBody(worksId: worksId, shiftWeeks: shift, audience: "street"))
                    await load()
                } catch let e as APIError {
                    sendError = e.message(app.lang)
                } catch {
                    sendError = error.localizedDescription
                }
            }
        }
    }

    private func streets(_ r: Roadworks) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            ForEach(r.streets) { s in
                VStack(alignment: .leading, spacing: 4) {
                    HStack(alignment: .firstTextBaseline) {
                        Text(s.name).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                        if s.isYourStreet { Pill(text: app.t("city.muni.yours")) }
                        Spacer(minLength: 4)
                        Text(app.t("city.muni.businesses", String(s.businesses))).font(.footnote).foregroundStyle(Color.mutedInk)
                    }
                    KeyValueRow(label: app.t("city.sim.col.footfall"), value: String(s.footfallIndex))
                    KeyValueRow(label: app.t("city.sim.col.below"),
                                value: app.t("city.sim.arrow", String(s.planned.belowBuffer), String(s.moved.belowBuffer)))
                    KeyValueRow(label: app.t("city.sim.col.sales"), value: app.money(s.moved.salesAtRiskCents))
                }
                .padding(.vertical, 6)
                .accessibilityElement(children: .combine)
            }
        }
    }
}
