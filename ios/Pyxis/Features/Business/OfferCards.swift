// The bridge offer, "Now grow" and the win-win (web/components/financing-offer.tsx, growth/now-grow.tsx,
// growth/win-win-strip.tsx). CC BY-SA 4.0.
import SwiftUI

// MARK: Bridge financing offer

struct FinancingOfferCard: View {
    @Environment(AppModel.self) private var app
    let offer: Proposal
    let busy: Bool
    let onApply: () async -> Void
    var onNotNow: () -> Void = {}
    @State private var confirming = false

    var body: some View {
        let p = offer.payload
        let approved = offer.status == "executed"
        let amount = app.money(offer.result.int("amount_cents") ?? p.int("amount_cents") ?? 0)
        DecisionCard(
            source: .boc,
            title: approved
                ? app.t("financing.approved", amount, app.date(offer.result.string("payout_date") ?? p.string("payout_date") ?? "", .long))
                : app.t.pick(offer.title, offer.titleEl),
            benefit: approved ? nil : app.t("financing.termsPlain", p.string("term_months") ?? "", app.money(p.int("monthly_cents") ?? 0)),
            status: approved ? (app.t("plan.status.executed"), .good) : nil,
            primary: approved ? nil : app.t("financing.apply"),
            primaryID: "applyBridge",
            primaryHint: app.t("decision.hint"),
            busy: busy,
            notNowID: "bridgeNotNow",
            emphasis: !approved,
            titleID: "offerTitle",
            onPrimary: { confirming = true },
            onNotNow: onNotNow
        ) {
            DetailsDisclosure(identifier: "bridgeDetails") {
                VStack(alignment: .leading, spacing: 8) {
                    if approved {
                        Text(app.t("financing.ref", offer.result.string("application_ref") ?? "")).font(.body).foregroundStyle(Color.ink)
                    } else {
                        Text(app.t.pick(offer.rationale, offer.rationaleEl)).font(.body).foregroundStyle(Color.ink)
                            .fixedSize(horizontal: false, vertical: true)
                        Text(app.t("financing.terms", p.string("term_months") ?? "",
                                   Fmt.number((p.double("apr") ?? 0) * 100, app.lang, fraction: 1),
                                   app.money(p.int("monthly_cents") ?? 0)))
                            .font(.body).foregroundStyle(Color.ink)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    Text(app.t("financing.demoNote")).font(.footnote).foregroundStyle(Color.mutedInk)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
        }
        .confirmDecision(isPresented: $confirming,
                         message: app.t("financing.confirmBody",
                                        app.money(p.int("amount_cents") ?? 0),
                                        app.date(p.string("payout_date") ?? "", .dayMonth),
                                        p.string("term_months") ?? "",
                                        app.money(p.int("monthly_cents") ?? 0)),
                         yesID: "confirmBridge") {
            Task { await onApply() }
        }
    }
}

// MARK: Now grow

struct NowGrowCard: View {
    @Environment(AppModel.self) private var app
    let path: GrowthTrajectory
    let sending: Bool
    let onApply: () async -> Bool
    let onSeeChart: () -> Void
    var onNotNow: () -> Void = {}
    @State private var confirming = false
    @State private var failed = false

    var body: some View {
        let s = path.summary
        let loan = path.loan
        let sent = path.application
        DecisionCard(
            source: .boc,
            title: sent == nil ? app.t("growth.card.title") : app.t("growth.card.sent"),
            benefit: sent == nil ? "+\(app.money(s.netYearCents)) \(app.t("growth.card.net"))" : nil,
            status: sent == nil ? nil : (app.t("plan.status.executed"), .good),
            primary: sent == nil ? app.t("growth.card.apply") : nil,
            primaryID: "applyGrowth",
            primaryHint: app.t("decision.hint"),
            busy: sending,
            notNowID: "growthNotNow",
            emphasis: sent == nil,
            onPrimary: { confirming = true },
            onNotNow: onNotNow
        ) {
            VStack(alignment: .leading, spacing: 8) {
                if let a = sent {
                    Label(app.t("growth.card.sent"), systemImage: "checkmark.circle.fill")
                        .font(.headline)
                        .foregroundStyle(Color.verdigrisDeep)
                        .accessibilityIdentifier("growthSent")
                    Text(app.t("growth.card.sentBody")).font(.body).foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                    Text(app.t("growth.card.ref", a.ref)).font(.subheadline).foregroundStyle(Color.mutedInk)
                    Button(app.t("growth.card.seeChart"), action: onSeeChart)
                        .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                } else {
                    Text(app.t("growth.card.lead")).font(.body).foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                    if let m = s.paybackMonths {
                        Label("\(app.t("growth.card.payback")): \(app.t("growth.card.paybackValue", String(m)))", systemImage: "clock.arrow.circlepath")
                            .font(.body).foregroundStyle(Color.ink)
                    }
                }
                if failed {
                    StatusNote(text: app.t("growth.card.error"), error: true)
                }
                DetailsDisclosure(identifier: "growthDetails") {
                    VStack(alignment: .leading, spacing: 8) {
                        ForEach(["oven", "marketplace", "suppliers"].filter { path.levers.contains($0) }, id: \.self) { id in
                            Label {
                                Text(id == "oven"
                                     ? app.t("growth.card.oven", app.money(loan.amountCents), String(loan.termMonths), app.money(loan.monthlyCents))
                                     : app.t("growth.card.\(id)"))
                                    .fixedSize(horizontal: false, vertical: true)
                            } icon: {
                                Image(systemName: "plus.circle.fill").foregroundStyle(Color.verdigrisDeep)
                            }
                            .font(.body).foregroundStyle(Color.ink)
                        }
                        if let c = s.coverage {
                            Text(app.t("growth.card.coverDetail", Fmt.number(c, app.lang, fraction: 1)))
                                .font(.body).foregroundStyle(Color.ink)
                        }
                        Text(app.t("growth.card.indicative")).font(.footnote).foregroundStyle(Color.mutedInk)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
        }
        .confirmDecision(isPresented: $confirming, message: app.t("growth.card.confirm"), yesID: "sendGrowth") {
            Task {
                failed = false
                failed = !(await onApply())
            }
        }
    }
}

// MARK: Win-win

struct WinWinStrip: View {
    @Environment(AppModel.self) private var app
    let path: GrowthTrajectory

    var body: some View {
        let cols = columns()
        if !cols.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                Divider()
                Text(app.t("growth.ww.title"))
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(Color.verdigrisDeep)
                    .accessibilityAddTraits(.isHeader)
                ForEach(cols, id: \.0) { title, items in
                    VStack(alignment: .leading, spacing: 6) {
                        Text(title).font(.headline).foregroundStyle(Color.ink)
                        ForEach(items, id: \.self) { line in
                            HStack(alignment: .firstTextBaseline, spacing: 8) {
                                Image(systemName: "checkmark").font(.caption.weight(.bold)).foregroundStyle(Color.verdigrisDeep)
                                    .accessibilityHidden(true)
                                Text(line).font(.subheadline).foregroundStyle(Color.ink)
                            }
                        }
                    }
                    .padding(12)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color.accentSoft, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                    .accessibilityElement(children: .combine)
                }
            }
            .accessibilityIdentifier("winWin")
        }
    }

    private func columns() -> [(String, [String])] {
        let all = path.winWin.business + path.winWin.bank
        func item(_ id: String) -> GrowthTrajectory.WinWinItem? { all.first { $0.id == id } }
        let cover = path.summary.coverage

        var you: [String] = []
        if path.summary.netYearCents > 0 { you.append(app.t("growth.ww.net", app.money(path.summary.netYearCents))) }
        if item("bridge") != nil { you.append(app.t("growth.ww.noShortfall")) }
        if let oven = item("oven") { you.append(app.t("growth.ww.oven", app.money(oven.valueCents))) }

        var bank: [String] = []
        if let lending = item("lending") {
            bank.append(cover != nil
                        ? app.t("growth.ww.lending", app.money(lending.valueCents), Fmt.number(cover!, app.lang, fraction: 1))
                        : app.t("growth.ww.lendingNoCover", app.money(lending.valueCents)))
        }
        if let i = item("interest") { bank.append(app.t("growth.ww.interest", app.money(i.valueCents))) }
        if let d = item("deposits") { bank.append(app.t("growth.ww.deposits", app.money(d.valueCents))) }

        var jinius: [String] = []
        if let m = item("marketplace") {
            jinius = [app.t("growth.ww.merchant"), app.t("growth.ww.marketplace", app.money(m.valueCents))]
        }
        return [(app.t("growth.ww.you"), you), (app.t("growth.ww.bank"), bank), (app.t("growth.ww.jinius"), jinius)]
            .filter { !$0.1.isEmpty }
    }
}
