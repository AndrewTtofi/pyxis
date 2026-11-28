// Suppliers & offers (business) and Better deals (personal): same-quality cheaper suppliers, with
// "Request a quote via Jinius" (POST /offers/savings/{id}/switch). CC BY-SA 4.0.
import SwiftUI

struct OffersView: View {
    @Environment(AppModel.self) private var app
    let workspace: String
    /// Personal: "Picked for you" (Jinius Marketplace picks from what the person already does) comes first,
    /// then "Ways to save", as on the web.
    @State private var tab = "picks"

    var body: some View {
        let business = workspace == "business"
        Page(title: app.t(business ? "nav.offers" : "nav.p.offers"),
             subtitle: app.t(business ? "offers.subtitle" : "offers.subtitlePersonal")) {
            if !business {
                PageTabs(label: app.t("offers.tabs.label"), items: [
                    TabItem(id: "picks", title: app.t("picks.tab")),
                    TabItem(id: "save", title: app.t("offers.tabs.save")),
                ], selection: $tab, name: "offersTab")
            }
            if !business && tab == "picks" {
                PicksForYou()
            } else {
                Loaded({ try await $0.get("/offers/savings?workspace=\(workspace)", as: OfferSavings.self) }) { data, reload in
                    OffersContent(data: data, business: business, reload: reload)
                }
            }
        }
        .onAppear { takeTab() }
        .onChange(of: app.tabRequest) { takeTab() }
    }

    private func takeTab() {
        if workspace == "personal", let t = app.tabRequest.removeValue(forKey: "offers") { tab = t }
    }
}

private struct OffersContent: View {
    @Environment(AppModel.self) private var app
    let data: OfferSavings
    let business: Bool
    let reload: () async -> Void
    @State private var confirming: SavingItem?
    @State private var busy: String?
    @State private var message: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            VStack(alignment: .leading, spacing: 6) {
                Text(app.money(data.totalYearCents))
                    .font(.largeTitle.weight(.bold))
                    .monospacedDigit()
                    .foregroundStyle(Color.verdigrisDeep)
                Text(app.t("offers.perYear")).font(.subheadline).foregroundStyle(Color.ink)
                if data.switchedYearCents > 0 {
                    Text(app.t("offers.requested", app.money(data.switchedYearCents)))
                        .font(.footnote).foregroundStyle(Color.mutedInk)
                }
            }
            .pyxisCard()
            .accessibilityElement(children: .combine)

            // Personal purchases: Jinius Marketplace offers first (cash or a Bank of Cyprus smart loan).
            if !business { MarketplaceSection() }

            if let message {
                Label(message, systemImage: "paperplane.fill")
                    .font(.subheadline)
                    .foregroundStyle(Color.verdigrisDeep)
                    .pyxisCard(fill: .accentSoft, stroke: .verdigris.opacity(0.4))
            }

            ShowMoreList(data.items, name: "offers", spacing: 14) { item in
                itemCard(item)
            }

            Label(app.t.pick(data.sourceNote, data.sourceNoteEl), systemImage: "info.circle")
                .font(.footnote)
                .foregroundStyle(Color.mutedInk)
        }
        .alert(app.t("offers.confirmTitle"), isPresented: Binding(get: { confirming != nil }, set: { if !$0 { confirming = nil } })) {
            Button(app.t("offers.send")) { if let i = confirming { request(i) } }
            Button(app.t("growth.card.cancel"), role: .cancel) {}
        } message: {
            if let i = confirming {
                Text(app.t("offers.confirmBody", i.candidate.supplier,
                           app.money(i.candidate.unitPriceCents, precise: true), app.t.pick(i.candidate.unit, i.candidate.unitEl)))
            }
        }
    }

    private func itemCard(_ i: SavingItem) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline) {
                Text(app.t.pick(i.title, i.titleEl)).font(.headline).foregroundStyle(Color.ink)
                Spacer(minLength: 8)
                Pill(text: "−\(Fmt.number(i.savingPct, app.lang, fraction: 1))%")
            }
            if let basis = i.basis {
                Text(app.t.pick(basis, i.basisEl)).font(.footnote).foregroundStyle(Color.mutedInk)
            }
            HStack(alignment: .top, spacing: 12) {
                priceColumn(app.t("offers.today"), i.current, muted: true)
                Image(systemName: "arrow.right").foregroundStyle(Color.mutedInk).padding(.top, 18).accessibilityHidden(true)
                priceColumn(app.t("offers.candidate"), i.candidate, muted: false)
            }
            Text(app.t("offers.saving", app.money(i.savingYearCents)))
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(Color.verdigrisDeep)
            if i.sameQuality {
                FlowLayout(spacing: 6, lineSpacing: 6) {
                    ForEach(Array((app.lang == .el ? i.reasonsEl : i.reasons).prefix(4)), id: \.self) { r in
                        Pill(text: r, fill: .limestone, foreground: .ink)
                    }
                }
            }
            switch i.status {
            case "switched":
                Label(app.t("offers.sent"), systemImage: "checkmark.circle.fill")
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(Color.verdigrisDeep)
            case "dismissed":
                Text(app.t("p.sugg.dismissed")).font(.subheadline).foregroundStyle(Color.mutedInk)
            default:
                HStack(spacing: 10) {
                    Button {
                        confirming = i
                    } label: {
                        HStack {
                            if busy == i.id { ProgressView().tint(.white) }
                            Text(app.t("offers.request"))
                        }
                    }
                    .buttonStyle(PrimaryButtonStyle())
                    .disabled(busy != nil)
                    Button(app.t("p.sugg.dismiss")) { dismiss(i) }
                        .buttonStyle(SecondaryButtonStyle())
                        .disabled(busy != nil)
                }
            }
        }
        .pyxisCard()
    }

    private func priceColumn(_ title: String, _ o: Offer, muted: Bool) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(title).font(.caption).foregroundStyle(Color.mutedInk)
            Text(o.supplier).font(.subheadline.weight(.semibold)).foregroundStyle(muted ? Color.mutedInk : Color.ink)
            Text("\(app.money(o.unitPriceCents, precise: true)) / \(app.t.pick(o.unit, o.unitEl))")
                .font(.subheadline).monospacedDigit()
                .foregroundStyle(muted ? Color.mutedInk : Color.verdigrisDeep)
            if o.marketplace == "jinius" {
                Text(verbatim: "Jinius Marketplace").font(.caption2).foregroundStyle(Color.mutedInk)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .combine)
    }

    private func request(_ i: SavingItem) {
        Task {
            busy = i.id
            do {
                let r: SavingItem = try await app.api.post("/offers/savings/\(i.id)/switch")
                message = r.message.map { app.t.pick($0, r.messageEl) }
            } catch {
                message = error.localizedDescription
            }
            busy = nil
            await reload()
        }
    }

    private func dismiss(_ i: SavingItem) {
        Task {
            busy = i.id
            let _: Ignored? = try? await app.api.post("/offers/savings/\(i.id)/dismiss")
            busy = nil
            await reload()
        }
    }
}
