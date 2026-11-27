// The bridge offer, "Now grow" and the win-win (web/components/financing-offer.tsx, growth/now-grow.tsx,
// growth/win-win-strip.tsx). CC BY-SA 4.0.
import SwiftUI

// MARK: Bridge financing offer

struct FinancingOfferCard: View {
    @Environment(AppModel.self) private var app
    let offer: Proposal
    let busy: Bool
    let onApply: () async -> Void
    @State private var confirming = false

    var body: some View {
        let p = offer.payload
        let approved = offer.status == "executed"
        VStack(alignment: .leading, spacing: 10) {
            Text(app.t("financing.eyebrow"))
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(Color.sea)
            Text(approved
                 ? app.t("financing.approved",
                         app.money(offer.result.int("amount_cents") ?? p.int("amount_cents") ?? 0),
                         app.date(offer.result.string("payout_date") ?? p.string("payout_date") ?? "", .long))
                 : app.t.pick(offer.title, offer.titleEl))
                .font(.title2.weight(.bold))
                .foregroundStyle(.white)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isHeader)
                .accessibilityIdentifier("offerTitle")
            if !approved {
                Text(app.t.pick(offer.rationale, offer.rationaleEl))
                    .font(.body)
                    .foregroundStyle(.white.opacity(0.85))
            }
            Text(approved
                 ? app.t("financing.ref", offer.result.string("application_ref") ?? "")
                 : app.t("financing.terms",
                         p.string("term_months") ?? "",
                         Fmt.number((p.double("apr") ?? 0) * 100, app.lang, fraction: 1),
                         app.money(p.int("monthly_cents") ?? 0)))
                .font(.subheadline)
                .foregroundStyle(.white.opacity(0.78))
            Text(app.t("financing.demoNote"))
                .font(.caption)
                .foregroundStyle(.white.opacity(0.7))
            if !approved {
                Button {
                    confirming = true
                } label: {
                    HStack {
                        if busy { ProgressView().tint(.ink) }
                        Text(busy ? app.t("financing.applying") : app.t("financing.apply"))
                    }
                    .frame(maxWidth: .infinity)
                }
                .buttonStyle(PrimaryButtonStyle(fill: .white, text: .ink))
                .disabled(busy)
                .padding(.top, 4)
                .accessibilityIdentifier("applyBridge")
            }
        }
        .padding(20)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.ink, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
        .alert(app.t("financing.confirmTitle"), isPresented: $confirming) {
            Button(app.t("financing.confirmApply")) { Task { await onApply() } }
            Button(app.t("growth.card.cancel"), role: .cancel) {}
        } message: {
            Text(app.t("financing.confirmBody",
                       app.money(p.int("amount_cents") ?? 0),
                       app.date(p.string("payout_date") ?? "", .dayMonth),
                       p.string("term_months") ?? "",
                       app.money(p.int("monthly_cents") ?? 0)))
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
    @State private var confirming = false
    @State private var failed = false

    var body: some View {
        let s = path.summary
        let loan = path.loan
        VStack(alignment: .leading, spacing: 12) {
            Text(app.t("growth.card.eyebrow").uppercased(with: app.lang.locale))
                .font(.footnote.weight(.semibold))
                .tracking(0.6)
                .foregroundStyle(Color.verdigrisDeep)
            Text(app.t("growth.card.title"))
                .font(.title2.weight(.bold))
                .foregroundStyle(Color.ink)
                .accessibilityAddTraits(.isHeader)
            Text(app.t("growth.card.lead")).foregroundStyle(Color.mutedInk)
            VStack(alignment: .leading, spacing: 6) {
                ForEach(["oven", "marketplace", "suppliers"].filter { path.levers.contains($0) }, id: \.self) { id in
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        Text(verbatim: "+").fontWeight(.bold).foregroundStyle(Color.verdigrisDeep).accessibilityHidden(true)
                        Text(id == "oven"
                             ? app.t("growth.card.oven", app.money(loan.amountCents), String(loan.termMonths), app.money(loan.monthlyCents))
                             : app.t("growth.card.\(id)"))
                            .foregroundStyle(Color.ink)
                    }
                }
            }
            stats(s)
            if let a = path.application {
                VStack(alignment: .leading, spacing: 4) {
                    Label(app.t("growth.card.sent"), systemImage: "checkmark.circle.fill")
                        .font(.headline)
                        .foregroundStyle(Color.verdigrisDeep)
                        .accessibilityIdentifier("growthSent")
                    Text(app.t("growth.card.sentBody")).font(.subheadline).foregroundStyle(Color.ink)
                    Text(app.t("growth.card.ref", a.ref)).font(.subheadline).foregroundStyle(Color.mutedInk)
                    Button(app.t("growth.card.seeChart"), action: onSeeChart)
                        .font(.subheadline.weight(.semibold))
                        .frame(minHeight: Metrics.minTap)
                }
            } else if confirming {
                VStack(alignment: .leading, spacing: 12) {
                    Text(app.t("growth.card.confirm")).font(.subheadline).foregroundStyle(Color.ink)
                    HStack(spacing: 10) {
                        Button {
                            Task {
                                failed = false
                                let ok = await onApply()
                                failed = !ok
                                if ok { confirming = false }
                            }
                        } label: {
                            HStack {
                                if sending { ProgressView().tint(.white) }
                                Text(sending ? app.t("growth.card.sending") : app.t("growth.card.send"))
                            }
                        }
                        .buttonStyle(PrimaryButtonStyle())
                        .disabled(sending)
                        .accessibilityIdentifier("sendGrowth")
                        Button(app.t("growth.card.cancel")) { confirming = false }
                            .buttonStyle(SecondaryButtonStyle())
                            .disabled(sending)
                    }
                    if failed {
                        Text(app.t("growth.card.error")).font(.subheadline).foregroundStyle(Color.shortfall)
                    }
                }
                .padding(14)
                .background(Color.limestone, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            } else {
                Button(app.t("growth.card.apply")) { confirming = true }
                    .buttonStyle(PrimaryButtonStyle())
                    .frame(maxWidth: .infinity)
                    .accessibilityIdentifier("applyGrowth")
            }
            Text(app.t("growth.card.indicative")).font(.caption).foregroundStyle(Color.mutedInk)
        }
        .pyxisCard(padding: 20, stroke: .verdigris, lineWidth: 2)
        .animation(.default, value: confirming)
    }

    private func stats(_ s: GrowthTrajectory.Summary) -> some View {
        var items: [(String, String)] = [("+\(app.money(s.netYearCents))", app.t("growth.card.net"))]
        if let m = s.paybackMonths { items.append((app.t("growth.card.paybackValue", String(m)), app.t("growth.card.payback"))) }
        if let c = s.coverage { items.append(("\(Fmt.number(c, app.lang, fraction: 1))×", app.t("growth.card.cover"))) }
        return VStack(spacing: 1) {
            ForEach(items, id: \.1) { value, label in
                HStack(alignment: .firstTextBaseline) {
                    Text(value)
                        .font(.title2.weight(.bold))
                        .monospacedDigit()
                        .foregroundStyle(Color.verdigrisDeep)
                    Text(label).font(.subheadline).foregroundStyle(Color.ink)
                    Spacer(minLength: 0)
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 10)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Color.accentSoft)
                .accessibilityElement(children: .combine)
            }
        }
        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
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
