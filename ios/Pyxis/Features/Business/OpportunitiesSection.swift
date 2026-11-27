// Jinius sales opportunities on the business overview (GET /opportunities, api/app/opportunities). In plain
// words: who wants what, what you'd keep, whether you can do it; one main button. Nothing goes to Jinius until
// the owner consents (a confirmation listing what is shared), and the forecast changes only when the owner takes
// an order Jinius approved. Mirrors web/components/opportunities/*. CC BY-SA 4.0.
import SwiftUI

nonisolated struct OpportunitiesResponse: Decodable, Sendable {
    let items: [Opportunity]
    let open: Int
    let waiting: Int
}

nonisolated struct Opportunity: Decodable, Sendable, Identifiable {
    nonisolated struct Buyer: Decodable, Sendable { let name: String; let type: String; let city: String }
    nonisolated struct Cash: Decodable, Sendable {
        let upFrontCents: Int
        let firstCostDate: String?
        let firstPaymentDate: String?
        let lowestWithCents: Int
        let lowestWithoutCents: Int
    }
    nonisolated struct Capacity: Decodable, Sendable { let ok: Bool; let hoursNeededWeek: Int; let spareHoursWeek: Int }
    nonisolated struct Financing: Decodable, Sendable { let needed: Bool; let amountCents: Int }
    nonisolated struct Shared: Decodable, Sendable { let key: String; let label: String; let labelEl: String }
    nonisolated struct Assessment: Decodable, Sendable { let decision: String; let reason: String; let by: String }
    nonisolated struct Risk: Decodable, Sendable { let grade: String }
    nonisolated struct Won: Decodable, Sendable { let cash: Cash }

    let id: String
    let title: String
    let titleEl: String
    let buyer: Buyer
    let valueCents: Int
    let marginCents: Int
    let status: String
    let capacity: Capacity
    let cash: Cash
    let financing: Financing
    let risk: Risk
    let shared: [Shared]
    let notShared: String
    let notSharedEl: String
    let partnerRef: String?
    let assessment: Assessment?
    let won: Won?

    var waiting: Bool { status == "submitted" || status == "in_review" }
}

struct OpportunitiesSection: View {
    @Environment(AppModel.self) private var app
    var shown = 3

    @State private var data: OpportunitiesResponse?
    @State private var consenting: Opportunity?
    @State private var busy: String?
    @State private var error: String?

    private var live: [Opportunity] {
        (data?.items ?? []).filter { !["dismissed", "expired", "declined"].contains($0.status) }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: app.t("opps.title"), subtitle: app.t("opps.subtitle"))
            if data == nil {
                LoadingCard(text: app.t("opps.loading"), height: 120)
            } else if live.isEmpty {
                Text(app.t("opps.none")).font(.subheadline).foregroundStyle(Color.mutedInk)
                    .frame(maxWidth: .infinity, alignment: .leading).pyxisCard()
            } else {
                ForEach(live.prefix(shown)) { o in card(o) }
            }
            if let error {
                Text(app.t("opps.failed", error)).font(.footnote).foregroundStyle(Color.shortfall)
            }
            Text(app.t("opps.mock")).font(.footnote).foregroundStyle(Color.mutedInk)
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("opportunities")
        .task(id: "\(app.dataVersion)-\(app.lang.rawValue)") { await load() }
        .task(id: data?.waiting ?? 0) {
            // While Jinius is checking, look again every few seconds so its answer shows by itself.
            guard (data?.waiting ?? 0) > 0 else { return }
            while !Task.isCancelled, (data?.waiting ?? 0) > 0 {
                try? await Task.sleep(for: .seconds(2.5))
                await load()
            }
        }
        .alert(app.t("opps.consentTitle"), isPresented: Binding(get: { consenting != nil }, set: { if !$0 { consenting = nil } })) {
            Button(app.t("opps.consentYes")) { if let o = consenting { Task { await act(o, "accept") } } }
                .accessibilityIdentifier("confirmOpportunity")
            Button(app.t("opps.cancel"), role: .cancel) {}
        } message: {
            if let o = consenting { Text(consentText(o)) }
        }
    }

    @ViewBuilder
    private func card(_ o: Opportunity) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline) {
                Text(app.t.pick(o.title, o.titleEl)).font(.headline).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 8)
                Pill(text: app.t("opps.status.\(o.status)"))
            }
            line("person.2.fill", app.t("opps.ask", o.buyer.name, app.money(o.valueCents), app.money(o.marginCents)))
            if !o.capacity.ok {
                line("exclamationmark.triangle.fill", app.t("opps.noTime"), tint: .warnText)
            } else if o.financing.needed {
                line("exclamationmark.triangle.fill", app.t("opps.needsLoan", app.money(o.financing.amountCents)), tint: .warnText)
            } else {
                line("checkmark.seal.fill", app.t("opps.fits"))
            }
            if let cost = o.cash.firstCostDate, let paid = o.cash.firstPaymentDate {
                line("calendar", app.t("opps.when", app.date(cost, .long), app.date(paid, .long)))
            }
            if let a = o.assessment, o.status != "won" {
                Text(app.t("opps.answer.\(a.decision)") + (a.reason.isEmpty ? "" : " " + a.reason))
                    .font(.subheadline).foregroundStyle(Color.ink)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(10)
                    .background(a.decision == "approved" ? Color.accentSoft : Color.limestoneDeep,
                                in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                    .accessibilityIdentifier("opportunityAnswer.\(o.id)")
            }
            actions(o)
        }
        .pyxisCard()
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("opportunity.\(o.id)")
    }

    @ViewBuilder
    private func actions(_ o: Opportunity) -> some View {
        switch o.status {
        case "open":
            HStack(spacing: 10) {
                Button { consenting = o } label: {
                    if busy == o.id { ProgressView().tint(.white) } else { Label(app.t("opps.send"), systemImage: "paperplane.fill") }
                }
                .buttonStyle(PrimaryButtonStyle())
                .disabled(busy != nil)
                .accessibilityIdentifier("opportunitySend.\(o.id)")
                Button(app.t("opps.notNow")) { Task { await act(o, "dismiss") } }
                    .buttonStyle(SecondaryButtonStyle(tint: .mutedInk))
                    .disabled(busy != nil)
                    .accessibilityIdentifier("opportunityDismiss.\(o.id)")
            }
        case "submitted", "in_review":
            Label(app.t("opps.checking"), systemImage: "clock")
                .font(.subheadline).foregroundStyle(Color.warnText)
                .accessibilityIdentifier("opportunityWaiting.\(o.id)")
        case "approved":
            Button { Task { await act(o, "confirm") } } label: {
                if busy == o.id { ProgressView().tint(.white) } else { Label(app.t("opps.take"), systemImage: "checkmark") }
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(busy != nil)
            .accessibilityIdentifier("opportunityTake.\(o.id)")
        case "won":
            Label(app.t("opps.won", app.money(o.won?.cash.lowestWithCents ?? o.cash.lowestWithCents)), systemImage: "checkmark.circle.fill")
                .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                .accessibilityIdentifier("opportunityWon.\(o.id)")
        default:
            EmptyView()
        }
    }

    private func line(_ icon: String, _ text: String, tint: Color = .verdigrisDeep) -> some View {
        Label {
            Text(text).font(.body).foregroundStyle(Color.ink).fixedSize(horizontal: false, vertical: true)
        } icon: {
            Image(systemName: icon).foregroundStyle(tint)
        }
    }

    private func consentText(_ o: Opportunity) -> String {
        let items = o.shared.map { "• " + app.t.pick($0.label, $0.labelEl) }.joined(separator: "\n")
        return app.t("opps.consentBody") + "\n" + items + "\n\n" + app.t.pick(o.notShared, o.notSharedEl)
    }

    private func load() async {
        do {
            data = try await app.api.get("/opportunities", as: OpportunitiesResponse.self)
        } catch {
            if data == nil { data = OpportunitiesResponse(items: [], open: 0, waiting: 0) }
        }
    }

    private struct Consent: Encodable { let consent: Bool }

    private func act(_ o: Opportunity, _ what: String) async {
        busy = o.id
        error = nil
        do {
            let path = "/opportunities/\(o.id)/\(what)"
            if what == "accept" {
                _ = try await app.api.post(path, Consent(consent: true), as: JSONValue.self)
            } else {
                _ = try await app.api.post(path, as: JSONValue.self)
            }
            busy = nil
            if what == "confirm" { app.dataChanged() } else { await load() }
        } catch let e as APIError {
            error = e.message(app.lang)
            busy = nil
        } catch {
            self.error = error.localizedDescription
            busy = nil
        }
    }
}
