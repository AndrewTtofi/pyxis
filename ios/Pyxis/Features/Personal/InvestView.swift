// Invest: profile, suggested mix, projection chart, products (GET/PUT /personal/invest). CC BY-SA 4.0.
import Charts
import SwiftUI

struct InvestView: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Page(title: app.t("p.invest.title"), subtitle: app.t("p.invest.subtitle")) {
            Loaded({ try await $0.get("/personal/invest", as: PersonalInvest.self) }) { inv, reload in
                InvestContent(inv: inv, reload: reload)
            }
        }
    }
}

private struct InvestContent: View {
    @Environment(AppModel.self) private var app
    let inv: PersonalInvest
    let reload: () async -> Void
    @State private var risk = "balanced"
    @State private var years = 10.0
    @State private var monthly = 200.0
    @State private var saving = false
    @State private var ordering: PersonalInvest.Product?
    @State private var orderEuros = ""
    @State private var error: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            VStack(alignment: .leading, spacing: 4) {
                Text(app.t("p.invest.investable")).font(.subheadline).foregroundStyle(Color.mutedInk)
                Text(app.money(inv.investableCents)).font(.largeTitle.weight(.bold)).monospacedDigit().foregroundStyle(Color.ink)
                Text(app.t("p.invest.investableBody")).font(.footnote).foregroundStyle(Color.mutedInk)
            }
            .pyxisCard()
            .accessibilityElement(children: .combine)

            profile
            mix
            projection
            products
            if !inv.holdings.isEmpty { holdings }
            Text(app.t.pick(inv.disclaimer, inv.disclaimerEl)).font(.footnote).foregroundStyle(Color.mutedInk)
        }
        .onAppear {
            risk = inv.profile.risk
            years = Double(inv.profile.horizonYears)
            monthly = Double(inv.profile.monthlyCents) / 100
        }
        .alert(app.t("p.invest.confirmTitle"), isPresented: Binding(get: { ordering != nil }, set: { if !$0 { ordering = nil } })) {
            TextField(app.t("p.invest.amount"), text: $orderEuros).keyboardType(.numberPad)
            Button(app.t("p.invest.buy")) { if let p = ordering { order(p) } }
            Button(app.t("growth.card.cancel"), role: .cancel) {}
        } message: {
            if let p = ordering {
                Text(app.t("p.invest.confirmBody", app.t.pick(p.name, p.nameEl), app.money(p.minCents)))
            }
        }
    }

    private var profile: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(app.t("p.invest.profile")).font(.headline).foregroundStyle(Color.ink)
            Picker(app.t("p.invest.profile"), selection: $risk) {
                ForEach(["cautious", "balanced", "growth"], id: \.self) { Text(app.t("p.invest.risk.\($0)")).tag($0) }
            }
            .pickerStyle(.segmented)
            Text(app.t("p.invest.riskBody.\(risk)")).font(.footnote).foregroundStyle(Color.mutedInk)
            VStack(alignment: .leading) {
                Text("\(app.t("p.invest.horizon")): \(app.t("p.invest.horizonValue", String(Int(years))))")
                    .font(.subheadline).foregroundStyle(Color.ink)
                Slider(value: $years, in: 1...40, step: 1)
                    .accessibilityLabel(app.t("p.invest.horizon"))
                    .accessibilityValue(app.t("p.invest.horizonValue", String(Int(years))))
            }
            VStack(alignment: .leading) {
                Text("\(app.t("p.invest.monthly")): \(app.money(Int(monthly) * 100))").font(.subheadline).foregroundStyle(Color.ink)
                Slider(value: $monthly, in: 0...2000, step: 25)
                    .accessibilityLabel(app.t("p.invest.monthly"))
                    .accessibilityValue(app.money(Int(monthly) * 100))
            }
            Button {
                Task { await saveProfile() }
            } label: {
                HStack { if saving { ProgressView().tint(.white) }; Text(app.t("p.invest.save")) }.frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(saving)
            if let error { Text(error).font(.subheadline).foregroundStyle(Color.shortfall) }
        }
        .pyxisCard()
    }

    private var mix: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(app.t("p.invest.mix")).font(.headline).foregroundStyle(Color.ink)
            Chart(inv.allocation) { s in
                SectorMark(angle: .value("Share", s.pct), innerRadius: .ratio(0.6), angularInset: 1.5)
                    .foregroundStyle(by: .value("Asset", app.t.pick(s.label, s.labelEl)))
                    .accessibilityLabel(app.t.pick(s.label, s.labelEl))
                    .accessibilityValue("\(Fmt.number(s.pct, app.lang))%")
            }
            .chartForegroundStyleScale(range: [Color.sea, Color.verdigris, Color.ink, Color.copperLight])
            .frame(height: 180)
            .accessibilityLabel(app.t("p.invest.mix"))
            Text(app.t("p.invest.expected", Fmt.number(inv.expectedReturnPct, app.lang, fraction: 1)))
                .font(.footnote).foregroundStyle(Color.mutedInk)
        }
        .pyxisCard()
    }

    private var projection: some View {
        let last = inv.projection.last
        return VStack(alignment: .leading, spacing: 10) {
            Text(app.t("p.invest.projection", app.money(inv.profile.monthlyCents))).font(.headline).foregroundStyle(Color.ink)
            Chart {
                ForEach(inv.projection) { p in
                    AreaMark(x: .value("Year", p.year), y: .value("Amount", Double(p.investedCents) / 100))
                        .foregroundStyle(Color.verdigris.opacity(0.18))
                        .accessibilityHidden(true)
                    LineMark(x: .value("Year", p.year), y: .value("Amount", Double(p.investedCents) / 100),
                             series: .value("Series", app.t("p.invest.series.invested")))
                        .foregroundStyle(Color.verdigris)
                        .lineStyle(StrokeStyle(lineWidth: 3))
                        .accessibilityLabel(app.t("p.invest.yearN", String(p.year)))
                        .accessibilityValue("\(app.t("p.invest.series.invested")) \(app.money(p.investedCents)), \(app.t("p.invest.series.cash")) \(app.money(p.cashCents))")
                    LineMark(x: .value("Year", p.year), y: .value("Amount", Double(p.cashCents) / 100),
                             series: .value("Series", app.t("p.invest.series.cash")))
                        .foregroundStyle(Color.baselineGrey)
                        .lineStyle(StrokeStyle(lineWidth: 2, dash: [5, 4]))
                        .accessibilityHidden(true)
                }
            }
            .chartYAxis {
                AxisMarks(position: .leading) { v in
                    AxisGridLine().foregroundStyle(Color.hairline)
                    AxisValueLabel { if let d = v.as(Double.self) { Text(compactMoney(d, app.lang)).font(.caption2) } }
                }
            }
            .frame(height: 200)
            .accessibilityLabel(app.t("p.invest.projection", app.money(inv.profile.monthlyCents)))
            Legend(items: [
                .init(label: app.t("p.invest.series.invested"), color: .verdigris, style: .line),
                .init(label: app.t("p.invest.series.cash"), color: .baselineGrey, style: .dashed),
            ])
            if let last {
                Text(app.t("p.invest.projectionBody", String(last.year), app.money(last.investedCents), app.money(last.cashCents)))
                    .font(.footnote).foregroundStyle(Color.mutedInk)
            }
        }
        .pyxisCard()
    }

    private var products: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: app.t("p.invest.products"), subtitle: app.t("p.invest.productsBody"))
            ShowMoreList(inv.products.sorted { $0.fits && !$1.fits }, name: "products") { p in
                VStack(alignment: .leading, spacing: 6) {
                    HStack(alignment: .firstTextBaseline) {
                        Text(app.t.pick(p.name, p.nameEl)).font(.headline).foregroundStyle(Color.ink)
                        Spacer()
                        if p.fits { Pill(text: app.t("p.invest.fits")) }
                    }
                    Text(p.provider).font(.caption).foregroundStyle(Color.mutedInk)
                    Text(app.t.pick(p.description, p.descriptionEl)).font(.subheadline).foregroundStyle(Color.mutedInk)
                    Text("\(app.t("p.invest.return", Fmt.number(p.expectedReturnPct, app.lang, fraction: 1))) · \(app.t("p.invest.minimum", app.money(p.minCents))) · \(app.t("p.invest.liquidity", app.t.pick(p.liquidity, p.liquidityEl)))")
                        .font(.footnote).foregroundStyle(Color.ink)
                    Button(app.t("p.invest.buy")) {
                        orderEuros = String(p.minCents / 100)
                        ordering = p
                    }
                    .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                }
                .pyxisCard()
            }
        }
    }

    private var holdings: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(app.t("p.invest.holdings")).font(.headline).foregroundStyle(Color.ink)
            ForEach(inv.holdings) { h in
                let name = inv.products.first { $0.id == h.productId }.map { app.t.pick($0.name, $0.nameEl) } ?? h.productId
                KeyValueRow(label: "\(name) · \(app.t("p.invest.since", app.date(h.since)))", value: app.money(h.amountCents))
            }
        }
        .pyxisCard()
    }

    private func saveProfile() async {
        saving = true
        error = nil
        defer { saving = false }
        do {
            let _: PersonalInvest = try await app.api.put("/personal/invest/profile",
                PersonalInvest.Profile(risk: risk, horizonYears: Int(years), monthlyCents: Int(monthly) * 100))
            app.dataChanged()
        } catch {
            self.error = error.localizedDescription
        }
    }

    private func order(_ p: PersonalInvest.Product) {
        Task {
            error = nil
            do {
                let _: PersonalInvest = try await app.api.post("/personal/invest/orders",
                    InvestOrder(productId: p.id, amountCents: (Int(orderEuros) ?? 0) * 100))
                app.dataChanged()
            } catch {
                self.error = error.localizedDescription
            }
        }
    }
}
