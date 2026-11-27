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
    var showHeader = true

    @State private var data: OpportunitiesResponse?
    @State private var consenting: Opportunity?
    @State private var taking: Opportunity?
    @State private var busy: String?
    @State private var error: String?

    private var live: [Opportunity] {
        (data?.items ?? []).filter { !["dismissed", "expired", "declined"].contains($0.status) }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if showHeader { SectionHeader(title: app.t("opps.title"), subtitle: app.t("opps.subtitle")) }
            if data == nil {
                LoadingCard(text: app.t("opps.loading"), height: 120)
            } else if live.isEmpty {
                Text(app.t("opps.none")).font(.body).foregroundStyle(Color.ink)
                    .frame(maxWidth: .infinity, alignment: .leading).pyxisCard()
            } else {
                ShowMoreList(live, step: shown, name: "opps") { o in card(o) }
            }
            if let error {
                StatusNote(text: app.t("opps.failed", error), error: true)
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
        .confirmDecision(item: $consenting, yesID: "confirmOpportunity", message: consentText) { o in
            Task { await act(o, "accept") }
        }
        .background {
            Color.clear.confirmDecision(item: $taking, yesID: "confirmTake",
                                        message: { app.t.pick($0.title, $0.titleEl) }) { o in
                Task { await act(o, "confirm") }
            }
        }
    }

    private func tone(_ status: String) -> StatusTone {
        switch status {
        case "approved", "won": .good
        case "submitted", "in_review": .waiting
        case "declined", "expired": .bad
        default: .info
        }
    }

    @ViewBuilder
    private func card(_ o: Opportunity) -> some View {
        let primary: String? = switch o.status {
        case "open": app.t("opps.send")
        case "approved": app.t("opps.take")
        default: nil
        }
        DecisionCard(
            source: .jinius,
            title: app.t.pick(o.title, o.titleEl),
            benefit: app.t("opps.ask", o.buyer.name, app.money(o.valueCents), app.money(o.marginCents)),
            status: (app.t("opps.status.\(o.status)"), tone(o.status)),
            primary: primary,
            primaryIcon: o.status == "open" ? "paperplane.fill" : "checkmark",
            primaryID: o.status == "open" ? "opportunitySend.\(o.id)" : "opportunityTake.\(o.id)",
            primaryHint: app.t("decision.hint"),
            busy: busy == o.id,
            disabled: busy != nil,
            notNowID: "opportunityDismiss.\(o.id)",
            onPrimary: { if o.status == "open" { consenting = o } else { taking = o } },
            onNotNow: o.status == "open" ? { Task { await act(o, "dismiss") } } : nil,
            extra: {
                if !o.capacity.ok {
                    line("exclamationmark.triangle.fill", app.t("opps.noTime"), tint: .warnText)
                } else if o.financing.needed {
                    line("exclamationmark.triangle.fill", app.t("opps.needsLoan", app.money(o.financing.amountCents)), tint: .warnText)
                } else {
                    line("checkmark.seal.fill", app.t("opps.fits"))
                }
                if let a = o.assessment, o.status != "won" {
                    Text(app.t("opps.answer.\(a.decision)") + (a.reason.isEmpty ? "" : " " + a.reason))
                        .font(.body).foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(10)
                        .background(a.decision == "approved" ? Color.accentSoft : Color.limestoneDeep,
                                    in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                        .accessibilityIdentifier("opportunityAnswer.\(o.id)")
                }
                status(o)
            },
            details: {
                if let cost = o.cash.firstCostDate, let paid = o.cash.firstPaymentDate {
                    DetailsDisclosure(identifier: "opportunityDetails.\(o.id)") {
                        line("calendar", app.t("opps.when", app.date(cost, .long), app.date(paid, .long)))
                    }
                }
            }
        )
        .accessibilityIdentifier("opportunity.\(o.id)")
    }

    @ViewBuilder
    private func status(_ o: Opportunity) -> some View {
        switch o.status {
        case "submitted", "in_review":
            Label(app.t("opps.checking"), systemImage: "clock")
                .font(.body).foregroundStyle(Color.warnText)
                .accessibilityIdentifier("opportunityWaiting.\(o.id)")
        case "won":
            Label(app.t("opps.won", app.money(o.won?.cash.lowestWithCents ?? o.cash.lowestWithCents)), systemImage: "checkmark.circle.fill")
                .font(.body.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                .fixedSize(horizontal: false, vertical: true)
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
