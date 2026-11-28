// Inventory: equipment, stock and the upcoming needs they create (GET /inventory, GET /inventory/needs).
// Each need has a plain sentence, an OK / Soon / Now status (icon + colour + word) and one main action:
// claim under warranty, a Jinius Tenders quote, pay from cash, a Bank of Cyprus pre-approval (the smart-loans
// screen), or a Jinius
// Marketplace order request. Technical details sit behind a disclosure. CC BY-SA 4.0.
import SwiftUI

// MARK: Models (mirrors api/app/routers/inventory.py)

nonisolated struct InventoryOut: Decodable, Sendable {
    let today: String
    let assets: [InvAsset]
    let stock: [InvStock]
}

nonisolated struct InvAsset: Decodable, Sendable, Identifiable {
    let id: String
    let kind: String
    let name: String
    let nameEl: String
    let purchaseDate: String
    let purchasePriceCents: Int
    let condition: String
    let nextService: String?
    let serviceCostCents: Int
    let serviceProvider: String?
    let warrantyUntil: String?
    let warrantyActive: Bool
    let energyKwhYear: Int?
    let ageYears: Double
    let yearsLeft: Double
    let lifeUsedPct: Int
    let issue: String?
    let issueEl: String?
}

nonisolated struct InvStock: Decodable, Sendable, Identifiable {
    let id: String
    let category: String
    let name: String
    let nameEl: String
    let unit: String
    let unitEl: String
    let level: Double
    let usagePerDay: Double
    let daysCover: Double?
    let nextDelivery: String?
    let supplier: String?
    let status: String
}

nonisolated struct InvNeedsOut: Decodable, Sendable {
    let needs: [InvNeed]
    let sourceNote: String
    let sourceNoteEl: String
}

nonisolated struct InvCash: Decodable, Sendable {
    let verdict: String
    let text: String
    let textEl: String
}

nonisolated struct InvListing: Decodable, Sendable, Identifiable {
    let id: String
    let supplier: String
    let product: String
    let productEl: String
    let priceCents: Int
    let sameQuality: Bool
    let upgrade: Bool
    let growthPlan: Bool
    let deliveryDays: Int
}

nonisolated struct InvOption: Decodable, Sendable {
    let kind: String
    let enabled: Bool
    let path: String?
    let body: JSONValue?
    let inPlan: Bool?
    let requested: Bool?
    let savingYearCents: Int?
    let supplier: String?
    let amountCents: Int?
    let monthlyCents: Int?
    let termMonths: Int?
    let growthPlan: Bool?
    let listings: [InvListing]?
    let orderedListingId: String?
}

nonisolated struct InvNeed: Decodable, Sendable, Identifiable {
    let id: String
    let kind: String
    let itemId: String
    let title: String
    let titleEl: String
    let plain: String
    let plainEl: String
    let why: String
    let whyEl: String
    let date: String
    let costCents: Int
    let level: String
    let primary: String?
    let status: String
    let cash: InvCash?
    let options: [InvOption]
}

nonisolated struct InvActionResult: Decodable, Sendable {
    let message: String?
    let messageEl: String?
}

// MARK: Screen

struct InventoryView: View {
    @Environment(AppModel.self) private var app
    enum Tab: String, CaseIterable { case equipment, stock, needs }
    @State private var tab: Tab = .needs

    var body: some View {
        Page(title: app.t("inv.title"), subtitle: app.t("inv.subtitle")) {
            Picker(app.t("inv.tabs"), selection: $tab) {
                Text(app.t("inv.tab.equipment")).tag(Tab.equipment)
                Text(app.t("inv.tab.stock")).tag(Tab.stock)
                Text(app.t("inv.tab.needsShort")).tag(Tab.needs)
            }
            .pickerStyle(.segmented)
            .accessibilityIdentifier("inventory.tabs")
            // The oven replacement: Pyxis's cash-or-loan advice in one line (app/funding).
            FundingNudgeRow(context: "inventory")
            // Smart Nicosia: what the city's busy (or quiet) weeks mean for stock and deliveries (behind a disclosure,
            // as on the web).
            DetailsDisclosure(title: app.t("cityLife.prep.stockTitle"), identifier: "inventoryCity") {
                CityPrepTips(kinds: ["stock", "delivery"], title: app.t("cityLife.prep.stockTitle"), name: "inventoryCityTips")
            }

            Loaded({ api async throws -> (InventoryOut, InvNeedsOut) in
                async let inv = api.get("/inventory", as: InventoryOut.self)
                async let needs = api.get("/inventory/needs", as: InvNeedsOut.self)
                return try await (inv, needs)
            }) { data, reload in
                switch tab {
                case .needs: NeedsList(data: data.1, reload: reload)
                case .equipment: EquipmentList(assets: data.0.assets, needs: data.1.needs)
                case .stock: StockList(stock: data.0.stock)
                }
            }
            .id(app.dataVersion)
        }
    }
}

/// OK / Soon / Now: icon + colour + word.
/// An inventory level ("Act now" / "Soon" / "OK") as a status pill: icon + colour + word.
struct LevelPill: View {
    @Environment(AppModel.self) private var app
    let level: String

    var body: some View {
        StatusPill(text: app.t("inv.level.\(level)"), tone: level == "now" ? .bad : level == "soon" ? .warn : .good)
    }
}

private struct NeedsList: View {
    @Environment(AppModel.self) private var app
    let data: InvNeedsOut
    let reload: () async -> Void

    var body: some View {
        let order = ["now": 0, "soon": 1, "ok": 2]
        let items = data.needs.sorted { (order[$0.level] ?? 3, $0.date) < (order[$1.level] ?? 3, $1.date) }
        VStack(alignment: .leading, spacing: 14) {
            Text(app.t("inv.needs.title")).font(.title3.weight(.semibold)).foregroundStyle(Color.ink)
            if items.isEmpty {
                Text(app.t("inv.needs.empty")).pyxisCard()
            }
            ShowMoreList(items, step: 4, name: "needs", spacing: 14) { need in
                NeedCard(need: need, reload: reload)
            }
            Label(app.t.pick(data.sourceNote, data.sourceNoteEl), systemImage: "info.circle")
                .font(.footnote)
                .foregroundStyle(Color.mutedInk)
        }
    }
}

private struct NeedCard: View {
    @Environment(AppModel.self) private var app
    let need: InvNeed
    let reload: () async -> Void
    @State private var busy = false
    @State private var message: String?
    /// The action waiting for "Yes, do it": what to call and what to say.
    @State private var pendingRun: PendingRun?

    struct PendingRun { let path: String?; let body: JSONValue?; let message: String }

    var body: some View {
        let primary = need.options.first { $0.kind == need.primary }
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                LevelPill(level: need.level)
                Text(app.date(need.date)).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                Spacer()
                Text(need.costCents > 0 ? app.money(need.costCents) : app.t("inv.need.free"))
                    .font(.title3.weight(.semibold)).monospacedDigit().foregroundStyle(Color.ink)
            }
            Text(app.t.pick(need.title, need.titleEl)).font(.headline).foregroundStyle(Color.ink)
            Text(app.t.pick(need.plain, need.plainEl)).font(.body).foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
            if let s = statusText {
                Label(s, systemImage: "checkmark.circle.fill").font(.subheadline.weight(.semibold))
                    .foregroundStyle(Color.verdigrisDeep)
            }
            if need.primary == "fix_gap" && need.status == "open" {
                Button(app.t("inv.fixGap")) { app.navigate(href: "/") }
                    .buttonStyle(PrimaryButtonStyle(fill: .ink))
                Text(app.t("inv.fixGapBody")).font(.footnote).foregroundStyle(Color.mutedInk)
            } else if let primary {
                optionButton(primary, main: true)
            }
            if let message {
                Text(message).font(.subheadline).foregroundStyle(Color.verdigrisDeep)
            }
            DetailsDisclosure(title: app.t("inv.more"), identifier: "need.\(need.id).more") {
                VStack(alignment: .leading, spacing: 10) {
                    if let c = need.cash {
                        Text(app.t("inv.need.check")).font(.subheadline.weight(.semibold))
                        Text(app.t.pick(c.text, c.textEl)).font(.subheadline)
                    }
                    Text(app.t("inv.whyDetail")).font(.subheadline.weight(.semibold))
                    Text(app.t.pick(need.why, need.whyEl)).font(.subheadline).foregroundStyle(Color.mutedInk)
                    ForEach(Array(need.options.enumerated()), id: \.offset) { _, o in
                        if o.kind != need.primary { optionButton(o, main: false) }
                    }
                }
                .font(.subheadline)
                .foregroundStyle(Color.ink)
            }
        }
        .pyxisCard()
        .confirmDecision(item: $pendingRun, yesID: "confirmNeed", message: { $0.message }) { r in run(r.path, r.body) }
    }

    private func ask(_ o: InvOption, _ label: String, body: JSONValue? = nil) {
        var text = "\(label): \(app.t.pick(need.title, need.titleEl))"
        if o.kind == "cash", case .object(let b)? = o.body, case .string(let d)? = b["date"] {
            text = app.t("inv.opt.cashConfirm", app.money(o.amountCents ?? need.costCents), app.date(d))
        }
        pendingRun = PendingRun(path: o.path, body: body ?? (o.kind == "cash" ? o.body : nil), message: text)
    }

    private var statusText: String? {
        switch need.status {
        case "paid": app.t("inv.need.status.paid")
        case "claimed": app.t("inv.need.status.claimed")
        case "ordered": app.t("inv.need.status.ordered")
        default: nil
        }
    }

    @ViewBuilder
    private func optionButton(_ o: InvOption, main: Bool) -> some View {
        switch o.kind {
        case "free_fix":
            styled(Button(app.t("inv.opt.freeFix")) { ask(o, app.t("inv.opt.freeFix")) }.disabled(!o.enabled || busy), main: main)
                .accessibilityHint(app.t("decision.hint"))
                .accessibilityIdentifier("need.\(need.id).free_fix")
        case "cash":
            if o.inPlan == true {
                Label(app.t("inv.opt.cashPlan"), systemImage: "checkmark.circle.fill")
                    .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
            } else {
                styled(Button(app.t("inv.opt.cash")) { ask(o, app.t("inv.opt.cash")) }.disabled(!o.enabled || busy), main: main)
                    .accessibilityHint(app.t("decision.hint"))
                    .accessibilityIdentifier("need.\(need.id).cash")
            }
        case "loan":
            VStack(alignment: .leading, spacing: 4) {
                styled(Button(app.t("inv.opt.loan")) { openLoan(o) }
                    .disabled(!o.enabled || o.path == nil), main: main)
                    .accessibilityIdentifier("need.\(need.id).loan")
                if let m = o.monthlyCents, let t = o.termMonths {
                    Text(app.t("inv.loan.option", app.t("inv.opt.loanIndicative"), app.money(m), String(t)))
                        .font(.footnote).foregroundStyle(Color.mutedInk)
                }
                if o.growthPlan == true {
                    Text(app.t("inv.need.growth")).font(.footnote.weight(.medium)).foregroundStyle(Color.ink)
                }
            }
        case "jinius_tender":
            if o.requested == true {
                Label(app.t("inv.opt.tenderDone"), systemImage: "checkmark.circle.fill")
                    .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                    .accessibilityIdentifier("need.\(need.id).tenderDone")
            } else {
                VStack(alignment: .leading, spacing: 4) {
                    styled(Button(app.t("inv.opt.tender")) { ask(o, app.t("inv.opt.tender")) }.disabled(!o.enabled || busy), main: main)
                        .accessibilityHint(app.t("decision.hint"))
                        .accessibilityIdentifier("need.\(need.id).tender")
                    if let s = o.savingYearCents, let sup = o.supplier, s > 0 {
                        Text(app.t("inv.opt.tenderSaving", sup, app.money(s))).font(.footnote).foregroundStyle(Color.mutedInk)
                    }
                }
            }
        case "jinius_buy":
            VStack(alignment: .leading, spacing: 8) {
                Text(app.t("inv.opt.buyPick")).font(.subheadline.weight(.semibold))
                ForEach((o.listings ?? []).prefix(3)) { l in
                    VStack(alignment: .leading, spacing: 6) {
                        Text("\(app.t.pick(l.product, l.productEl)), \(l.supplier)").font(.subheadline.weight(.semibold))
                        HStack {
                            if l.growthPlan { Pill(text: app.t("inv.opt.growth")) }
                            Pill(text: app.t(l.sameQuality ? "inv.opt.same" : "inv.opt.upgrade"), fill: .limestone, foreground: .ink)
                            Spacer()
                            Text(app.money(l.priceCents)).font(.subheadline.weight(.semibold)).monospacedDigit()
                        }
                        if o.orderedListingId == l.id {
                            Label(app.t("inv.opt.buyDone"), systemImage: "checkmark.circle.fill")
                                .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                        } else {
                            Button(app.t("inv.opt.buy")) { ask(o, "\(app.t("inv.opt.buy")) \(app.t.pick(l.product, l.productEl))", body: .object(["listing_id": .string(l.id)])) }
                                .buttonStyle(SecondaryButtonStyle())
                                .disabled(!o.enabled || busy)
                        }
                    }
                    .padding(10)
                    .background(l.growthPlan ? Color.accentSoft : Color.limestone, in: RoundedRectangle(cornerRadius: 11))
                }
            }
        default:
            EmptyView()
        }
    }

    @ViewBuilder
    private func styled(_ b: some View, main: Bool) -> some View {
        if main { b.buttonStyle(PrimaryButtonStyle(fill: .ink)) } else { b.buttonStyle(SecondaryButtonStyle()) }
    }

    /// The smart-loans screen (app/loans on iOS) with this need's purpose and amount, on top of Inventory.
    private func openLoan(_ o: InvOption) {
        app.loanRequest = LoanRequest(purpose: app.t.pick(need.title, need.titleEl),
                                      amountCents: o.amountCents ?? need.costCents)
        app.businessPath.append(.loans)
    }

    private func run(_ path: String?, _ body: JSONValue?) {
        guard let path else { return }
        Task {
            busy = true
            do {
                let out = try await app.api.call(method: "POST", path: path, body: body)
                if case .object(let o) = out, case .string(let en)? = o["message"] {
                    var el: String?
                    if case .string(let e)? = o["message_el"] { el = e }
                    message = app.t.pick(en, el)
                }
            } catch {
                message = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
            }
            busy = false
            await reload()
        }
    }
}

private struct EquipmentList: View {
    @Environment(AppModel.self) private var app
    let assets: [InvAsset]
    let needs: [InvNeed]

    private func level(_ a: InvAsset) -> String {
        let rank = ["ok": 0, "soon": 1, "now": 2]
        return needs.filter { $0.itemId == a.id }.map(\.level).max { (rank[$0] ?? 0) < (rank[$1] ?? 0) } ?? "ok"
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text(app.t("inv.eq.title")).font(.title3.weight(.semibold)).foregroundStyle(Color.ink)
            ShowMoreList(assets, step: 4, name: "equipment", spacing: 14) { a in
                VStack(alignment: .leading, spacing: 8) {
                    HStack(alignment: .firstTextBaseline) {
                        LevelPill(level: level(a))
                        Text(app.t.pick(a.name, a.nameEl)).font(.headline).foregroundStyle(Color.ink)
                    }
                    Text(line(a)).font(.body)
                    if let issue = a.issue { Text(app.t.pick(issue, a.issueEl)).font(.subheadline).foregroundStyle(Color.mutedInk) }
                    DisclosureGroup(app.t("inv.details")) {
                        VStack(alignment: .leading, spacing: 6) {
                            KeyValueRow(label: app.t("inv.form.purchaseDate"), value: "\(app.date(a.purchaseDate, .long)), \(app.money(a.purchasePriceCents))")
                            KeyValueRow(label: app.t("inv.eq.life"), value: "\(a.lifeUsedPct)%")
                            KeyValueRow(label: app.t("inv.eq.condition"), value: app.t("inv.eq.cond.\(a.condition)"))
                            KeyValueRow(label: app.t("inv.form.warranty"),
                                        value: a.warrantyActive ? app.date(a.warrantyUntil ?? "", .long) : app.t("inv.eq.noWarranty"))
                            if let e = a.energyKwhYear {
                                KeyValueRow(label: app.t("inv.form.energy"), value: app.t("inv.eq.energy", String(e)))
                            }
                            if let p = a.serviceProvider { KeyValueRow(label: app.t("inv.form.provider"), value: p) }
                        }
                        .padding(.top, 6)
                    }
                    .font(.subheadline.weight(.semibold))
                    .tint(Color.verdigrisDeep)
                }
                .pyxisCard()
            }
        }
    }

    private func line(_ a: InvAsset) -> String {
        let age = String(Int(a.ageYears))
        if let s = a.nextService {
            return app.t("inv.eq.line", age, app.t("inv.eq.nextService", app.date(s)))
        }
        return app.t("inv.eq.lineNoService", age)
    }
}

private struct StockList: View {
    @Environment(AppModel.self) private var app
    let stock: [InvStock]

    var body: some View {
        let levels = ["reorder": "now", "low": "soon", "ok": "ok"]
        let rank = ["now": 0, "soon": 1, "ok": 2]
        let items = stock.sorted { (rank[levels[$0.status] ?? "ok"] ?? 2, $0.daysCover ?? 0) < (rank[levels[$1.status] ?? "ok"] ?? 2, $1.daysCover ?? 0) }
        VStack(alignment: .leading, spacing: 14) {
            Text(app.t("inv.st.title")).font(.title3.weight(.semibold)).foregroundStyle(Color.ink)
            ShowMoreList(items, step: 4, name: "stock", spacing: 14) { s in
                VStack(alignment: .leading, spacing: 8) {
                    HStack(alignment: .firstTextBaseline) {
                        LevelPill(level: levels[s.status] ?? "ok")
                        Text(app.t.pick(s.name, s.nameEl)).font(.headline).foregroundStyle(Color.ink)
                    }
                    let next = s.nextDelivery.map { app.t("inv.st.lineNext", app.date($0)) } ?? app.t("inv.st.lineNoNext")
                    Text(app.t("inv.st.line", String(Int(s.daysCover ?? 0)), next)).font(.body)
                    DisclosureGroup(app.t("inv.details")) {
                        VStack(alignment: .leading, spacing: 6) {
                            KeyValueRow(label: app.t("inv.form.level"), value: "\(Fmt.number(s.level, app.lang)) \(app.t.pick(s.unit, s.unitEl))")
                            KeyValueRow(label: app.t("inv.form.usage"), value: Fmt.number(s.usagePerDay, app.lang, fraction: 1))
                            if let sup = s.supplier { KeyValueRow(label: app.t("inv.form.supplier"), value: sup) }
                        }
                        .padding(.top, 6)
                    }
                    .font(.subheadline.weight(.semibold))
                    .tint(Color.verdigrisDeep)
                }
                .pyxisCard()
            }
        }
    }
}
