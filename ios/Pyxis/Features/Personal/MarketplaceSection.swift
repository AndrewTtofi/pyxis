// Jinius Marketplace offers for personal purchases (GET /marketplace/search, api/app/opportunities/marketplace.py),
// shown first in Better deals. One main button per offer: "Buy for €X" in cash (confirmation, moves the current
// account), or "Spread the cost with Bank of Cyprus": a smart-loan quote (POST /loans/quote), consent, the
// pre-approval, then "Pay with this loan". Mirrors web/components/marketplace/*. CC BY-SA 4.0.
import SwiftUI

nonisolated struct MarketplaceSearch: Decodable, Sendable {
    let items: [MarketListing]
    let balanceCents: Int?
}

nonisolated struct MarketListing: Decodable, Sendable, Identifiable {
    let id: String
    let title: String
    let titleEl: String
    let merchant: String
    let totalCents: Int
    let deliveryDays: Int
    let rating: Double
    let label: String
    let labelEl: String
    let cashOk: Bool?
}

nonisolated struct MarketOrder: Decodable, Sendable { let id: Int; let ref: String; let deliveryBy: String }

nonisolated struct LoanQuoteOut: Decodable, Sendable {
    nonisolated struct Option: Decodable, Sendable, Identifiable {
        let id: String
        let productEn: String
        let productEl: String
        let termMonths: Int
        let apr: Double
        let monthlyCents: Int
    }
    nonisolated struct Risk: Decodable, Sendable { let grade: String; let submittable: Bool }
    nonisolated struct Shared: Decodable, Sendable { let en: [String]; let el: [String] }
    let id: Int
    let options: [Option]
    let recommendedOptionId: String
    let risk: Risk
    let shared: Shared
}

nonisolated struct LoanApplicationOut: Decodable, Sendable {
    nonisolated struct Decision: Decodable, Sendable { let decision: String; let amountCents: Int; let apr: Double; let termMonths: Int }
    let id: Int
    let ref: String
    let status: String
    let decision: Decision?
    let canAccept: Bool
}

struct MarketplaceSection: View {
    @Environment(AppModel.self) private var app
    @State private var query = "laptop"
    @State private var data: MarketplaceSearch?
    @State private var buying: MarketListing?
    @State private var busy: String?
    @State private var done: [String: String] = [:]
    @State private var error: String?
    @State private var loan: [String: LoanState] = [:]
    @State private var quoteFor: MarketListing?

    enum LoanState { case quoting, quote(LoanQuoteOut), waiting(LoanApplicationOut), decided(LoanApplicationOut), unavailable }

    private let chips = ["laptop", "phone", "bike", "sofa", "washing machine"]

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: app.t("market.title"), subtitle: app.t("market.subtitle"))
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(chips, id: \.self) { c in
                        Button(app.t("market.cat.\(c.replacingOccurrences(of: " ", with: "_"))")) { query = c }
                            .font(.subheadline.weight(.semibold))
                            .padding(.horizontal, 14).frame(minHeight: Metrics.minTap)
                            .foregroundStyle(query == c ? Color.white : Color.ink)
                            .background(query == c ? Color.ink : Color.white, in: Capsule())
                            .overlay(Capsule().strokeBorder(Color.hairline))
                            .accessibilityAddTraits(query == c ? .isSelected : [])
                    }
                }
            }
            if let items = data?.items {
                if items.isEmpty {
                    Text(app.t("market.none")).font(.subheadline).foregroundStyle(Color.mutedInk)
                }
                ForEach(items.prefix(3)) { x in card(x) }
            } else {
                LoadingCard(text: app.t("market.loading"), height: 120)
            }
            if let error {
                Text(app.t("opps.failed", error)).font(.footnote).foregroundStyle(Color.shortfall)
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("marketplace")
        .task(id: "\(query)-\(app.dataVersion)") { await load() }
        .alert(app.t("market.confirmTitle"), isPresented: Binding(get: { buying != nil }, set: { if !$0 { buying = nil } })) {
            Button(app.t("market.confirm")) { if let x = buying { Task { await order(x, payWith: "cash") } } }
                .accessibilityIdentifier("confirmPurchase")
            Button(app.t("opps.cancel"), role: .cancel) {}
        } message: {
            if let x = buying { Text(app.t("market.confirmBody", app.t.pick(x.title, x.titleEl), x.merchant, app.money(x.totalCents))) }
        }
        .sheet(item: $quoteFor) { x in quoteSheet(x) }
    }

    @ViewBuilder
    private func card(_ x: MarketListing) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Label {
                VStack(alignment: .leading, spacing: 3) {
                    Text(app.t.pick(x.title, x.titleEl)).font(.headline).foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                    Text(app.t("market.short", app.money(x.totalCents), String(x.deliveryDays), String(format: "%.1f", x.rating)))
                        .font(.subheadline).monospacedDigit().foregroundStyle(Color.ink)
                    Text(app.t.pick(x.label, x.labelEl)).font(.footnote).foregroundStyle(Color.mutedInk)
                }
            } icon: {
                Image(systemName: "bag.fill").foregroundStyle(Color.verdigrisDeep)
            }
            if let note = done[x.id] {
                Label(note, systemImage: "shippingbox.fill")
                    .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                    .accessibilityIdentifier("ordered.\(x.id)")
            } else if case .decided(let a)? = loan[x.id], let d = a.decision, d.decision != "declined" {
                Text(app.t("mloan.preapproved", app.money(d.amountCents), String(format: "%.1f", d.apr), String(d.termMonths)))
                    .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                Button(app.t("market.payLoan")) { Task { await payWithLoan(x, a) } }
                    .buttonStyle(PrimaryButtonStyle())
                    .accessibilityIdentifier("payLoan.\(x.id)")
            } else if case .waiting? = loan[x.id] {
                Label(app.t("mloan.waiting"), systemImage: "clock").font(.subheadline).foregroundStyle(Color.warnText)
            } else if case .unavailable? = loan[x.id] {
                Text(app.t("mloan.unavailable")).font(.footnote).foregroundStyle(Color.mutedInk)
            } else {
                let cash = x.cashOk != false
                if cash {
                    Button { buying = x } label: {
                        if busy == x.id { ProgressView().tint(.white) } else { Text(app.t("market.buyFor", app.money(x.totalCents))) }
                    }
                    .buttonStyle(PrimaryButtonStyle())
                    .disabled(busy != nil)
                    .accessibilityIdentifier("buy.\(x.id)")
                } else {
                    Text(app.t("market.cashNo")).font(.subheadline).foregroundStyle(Color.ink)
                }
                Button(app.t("market.spread")) { Task { await quote(x) } }
                    .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                    .disabled(busy != nil)
                    .accessibilityIdentifier("spread.\(x.id)")
            }
        }
        .pyxisCard()
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("listing.\(x.id)")
    }

    @ViewBuilder
    private func quoteSheet(_ x: MarketListing) -> some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    if case .quote(let q)? = loan[x.id] {
                        Text(app.t("mloan.options")).font(.headline)
                        ForEach(q.options) { o in
                            VStack(alignment: .leading, spacing: 2) {
                                Text(app.t.pick(o.productEn, o.productEl)).font(.body.weight(.semibold))
                                Text(app.t("mloan.option", String(o.termMonths), app.money(o.monthlyCents), String(format: "%.1f", o.apr)))
                                    .font(.subheadline).monospacedDigit().foregroundStyle(Color.mutedInk)
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .pyxisCard(fill: o.id == q.recommendedOptionId ? .accentSoft : .white)
                        }
                        Text(app.t("mloan.consentTitle")).font(.subheadline.weight(.semibold))
                        ForEach(app.lang == .el ? q.shared.el : q.shared.en, id: \.self) { s in
                            Label(s, systemImage: "checkmark.shield").font(.subheadline)
                        }
                        if q.risk.submittable {
                            Button(app.t("mloan.send")) { Task { await apply(x, q) } }
                                .buttonStyle(PrimaryButtonStyle())
                                .accessibilityIdentifier("loanSend")
                        } else {
                            Text(app.t("mloan.notSubmittable", q.risk.grade)).foregroundStyle(Color.shortfall)
                        }
                    }
                }
                .padding(Metrics.gutter)
            }
            .navigationTitle(app.t.pick(x.title, x.titleEl))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(app.t("opps.cancel")) { quoteFor = nil; loan[x.id] = nil } } }
        }
    }

    private func load() async {
        let q = query.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? query
        data = try? await app.api.get("/marketplace/search?q=\(q)&workspace=personal", as: MarketplaceSearch.self)
    }

    private struct OrderIn: Encodable { let listingId: String; let payWith: String; let applicationId: String? }
    private struct QuoteIn: Encodable { let workspace: String; let purpose: String; let amountCents: Int; let merchant: String; let offerId: String }
    private struct ApplyIn: Encodable { let workspace: String; let quoteId: Int; let optionId: String; let consent: Bool; let lang: String }

    private func order(_ x: MarketListing, payWith: String, applicationId: String? = nil) async {
        busy = x.id
        error = nil
        do {
            let o = try await app.api.post("/marketplace/orders", OrderIn(listingId: x.id, payWith: payWith, applicationId: applicationId),
                                           as: MarketOrder.self)
            done[x.id] = app.t("market.ordered", o.ref, x.merchant, app.date(o.deliveryBy, .long))
            app.dataChanged()
        } catch let e as APIError {
            error = e.message(app.lang)
        } catch {
            self.error = error.localizedDescription
        }
        busy = nil
    }

    private func quote(_ x: MarketListing) async {
        loan[x.id] = .quoting
        do {
            let q = try await app.api.post("/loans/quote", QuoteIn(workspace: "personal", purpose: x.title, amountCents: x.totalCents,
                                                                    merchant: x.merchant, offerId: x.id), as: LoanQuoteOut.self)
            loan[x.id] = .quote(q)
            quoteFor = x
        } catch let e as APIError where e.status == 404 {
            loan[x.id] = .unavailable
        } catch {
            loan[x.id] = nil
            self.error = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
        }
    }

    private func apply(_ x: MarketListing, _ q: LoanQuoteOut) async {
        do {
            var a = try await app.api.post("/loans/applications", ApplyIn(workspace: "personal", quoteId: q.id, optionId: q.recommendedOptionId,
                                                                           consent: true, lang: app.lang.rawValue), as: LoanApplicationOut.self)
            quoteFor = nil
            loan[x.id] = .waiting(a)
            for _ in 0..<20 where a.status == "submitted" || a.status == "in_review" {
                try? await Task.sleep(for: .seconds(1.5))
                a = try await app.api.get("/loans/applications/\(a.id)", as: LoanApplicationOut.self)
            }
            loan[x.id] = .decided(a)
        } catch {
            self.error = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
        }
    }

    private func payWithLoan(_ x: MarketListing, _ a: LoanApplicationOut) async {
        if a.canAccept { _ = try? await app.api.post("/loans/applications/\(a.id)/accept", as: JSONValue.self) }
        await order(x, payWith: "loan", applicationId: a.ref)
    }
}
