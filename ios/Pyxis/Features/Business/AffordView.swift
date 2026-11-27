// Can I afford it? A purchase checked against the live 90-day forecast (POST /afford/check).
// Mirrors web/components/afford/*. CC BY-SA 4.0.
import Charts
import SwiftUI

struct AffordView: View {
    @Environment(AppModel.self) private var app
    @State private var label = ""
    @State private var amount = ""
    @State private var instalments = 1
    @State private var on = Date()
    @State private var range: ClosedRange<Date>?
    @State private var checking = false
    @State private var error: String?
    @State private var answer: AffordAnswer?

    var body: some View {
        Page(title: app.t("afford.title"), subtitle: app.t("afford.subtitle")) {
            form
            if let error { StatusNote(text: error, error: true) }
            if let answer { result(answer) }
        }
        .task {
            // The forecast window: today … today + 89 days, as the API checks it.
            if range == nil, let cf = try? await app.api.get("/cashflow", as: Cashflow.self),
               let start = Fmt.day(cf.summary.today), let end = Fmt.day(cf.summary.horizonEnd) {
                range = start...max(start, end)
                if Fmt.iso(on) == cf.summary.today || on < start || on > end {
                    on = Calendar(identifier: .gregorian).date(byAdding: .day, value: 45, to: start).map { min($0, end) } ?? start
                }
            }
        }
    }

    private var form: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(app.t("afford.form.title")).font(.headline).foregroundStyle(Color.ink)
            TextField(app.t("afford.form.whatPlaceholder"), text: $label)
                .textFieldStyle(.roundedBorder)
                .accessibilityLabel(app.t("afford.form.what"))
                .accessibilityIdentifier("affordLabel")
            TextField(app.t("afford.form.amount"), text: $amount)
                .keyboardType(.decimalPad)
                .textFieldStyle(.roundedBorder)
                .accessibilityLabel(app.t("afford.form.amount"))
                .accessibilityIdentifier("affordAmount")
            Picker(app.t("afford.form.how"), selection: Binding(get: { instalments > 1 }, set: { instalments = $0 ? 3 : 1 })) {
                Text(app.t("afford.form.once")).tag(false)
                Text(app.t("afford.form.monthly")).tag(true)
            }
            .pickerStyle(.segmented)
            if instalments > 1 {
                Stepper("\(app.t("afford.form.count")): \(instalments)", value: $instalments, in: 2...12)
            }
            if let range {
                DatePicker(app.t(instalments > 1 ? "afford.form.firstDate" : "afford.form.date"), selection: $on, in: range,
                           displayedComponents: .date)
            }
            Button {
                Task { await check() }
            } label: {
                HStack {
                    if checking { ProgressView().tint(.white) }
                    Text(checking ? app.t("afford.form.checking") : app.t("afford.form.submit"))
                }
                .frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(checking)
            .accessibilityIdentifier("affordCheck")
        }
        .pyxisCard()
    }

    private func check() async {
        error = nil
        UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil)
        let name = label.trimmingCharacters(in: .whitespaces)
        guard !name.isEmpty else { error = app.t("afford.form.badLabel"); return }
        guard let cents = Fmt.parseEuros(amount) else { error = app.t("afford.form.badAmount"); return }
        await run(AffordRequest(label: name, amountCents: cents, startDate: Fmt.iso(on), instalments: instalments))
    }

    private func run(_ body: AffordRequest) async {
        checking = true
        defer { checking = false }
        do {
            answer = try await app.api.post("/afford/check", body)
        } catch {
            self.error = error.localizedDescription
        }
    }

    // MARK: Answer

    private func result(_ a: AffordAnswer) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            VStack(alignment: .leading, spacing: 8) {
                let headline = app.lang == .el ? a.headlineEl : a.headlineEn
                if !headline.hasPrefix(app.t("afford.verdict.\(a.verdict)")) { verdictPill(a.verdict) }
                Text(headline)
                    .font(.title3.weight(.bold)).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("affordHeadline")
                Text(app.lang == .el ? a.detailEl : a.detailEn).font(.subheadline).foregroundStyle(Color.mutedInk)
                ForEach(Array((app.lang == .el ? a.reasonsEl : a.reasonsEn).enumerated()), id: \.offset) { _, r in
                    Label(r, systemImage: "circle.fill").labelStyle(BulletLabel()).font(.subheadline).foregroundStyle(Color.ink)
                }
                if a.verdict != "yes" {
                    // Smart loans: the Bank of Cyprus options and pre-approval for this purchase.
                    Button(app.t("loans.entry.options")) {
                        app.openLoans(personal: false, LoanRequest(purpose: a.label, amountCents: a.amountCents))
                    }
                    .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                    .accessibilityIdentifier("affordLoanOptions")
                }
            }
            .pyxisCard()

            VStack(spacing: 8) {
                KeyValueRow(label: app.t("afford.stat.now"), value: "\(app.money(a.currentLowest.cents)) · \(app.date(a.currentLowest.date))",
                            valueColor: a.currentLowest.cents < 0 ? .shortfall : .ink)
                KeyValueRow(label: app.t("afford.stat.with"), value: "\(app.money(a.withLowest.cents)) · \(app.date(a.withLowest.date))",
                            valueColor: a.withLowest.cents < 0 ? .shortfall : .ink)
                KeyValueRow(label: app.t("afford.stat.floor"), value: app.money(a.floorCents))
            }
            .pyxisCard()

            VStack(alignment: .leading, spacing: 8) {
                Text(app.t("afford.chart.title")).font(.headline).foregroundStyle(Color.ink)
                Chart {
                    ForEach(a.points) { p in
                        if let d = Fmt.day(p.date) {
                            LineMark(x: .value("Date", d), y: .value(app.t("afford.chart.current"), Double(p.currentCents) / 100),
                                     series: .value("s", app.t("afford.chart.current")))
                                .foregroundStyle(Color.baselineGrey)
                            LineMark(x: .value("Date", d), y: .value(app.t("afford.chart.with"), Double(p.withCents) / 100),
                                     series: .value("s", app.t("afford.chart.with")))
                                .foregroundStyle(Color.verdigrisDeep)
                        }
                    }
                    RuleMark(y: .value(app.t("afford.chart.floor"), Double(a.floorCents) / 100))
                        .foregroundStyle(Color.carob)
                        .lineStyle(StrokeStyle(lineWidth: 1, dash: [4, 3]))
                }
                .chartYAxis {
                    AxisMarks(position: .leading) { v in
                        AxisGridLine().foregroundStyle(Color.hairline)
                        AxisValueLabel { if let e = v.as(Double.self) { Text(compactMoney(e, app.lang)).font(.caption2) } }
                    }
                }
                .chartXAxis { monthAxis(app.lang) }
                .frame(height: 200)
                .accessibilityLabel(app.t("afford.chart.label"))
                HStack(spacing: 14) {
                    legend(.baselineGrey, app.t("afford.chart.current"))
                    legend(.verdigrisDeep, app.t("afford.chart.with"))
                    legend(.carob, app.t("afford.chart.floor"))
                }
                .font(.caption)
            }
            .pyxisCard()

            if !a.alternatives.isEmpty {
                VStack(alignment: .leading, spacing: 8) {
                    Text(app.t("afford.alt.title")).font(.headline).foregroundStyle(Color.ink)
                    ForEach(Array(a.alternatives.enumerated()), id: \.offset) { _, alt in
                        HStack(alignment: .center) {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(altText(alt)).font(.subheadline).foregroundStyle(Color.ink)
                                Text(app.t("afford.alt.lowest", app.money(alt.worstCents))).font(.footnote).foregroundStyle(Color.mutedInk)
                            }
                            Spacer(minLength: 8)
                            if alt.kind != "financing" {
                                Button(app.t("afford.alt.check")) {
                                    Task {
                                        await run(AffordRequest(label: a.label, amountCents: alt.amountCents,
                                                                startDate: alt.startDate, instalments: alt.instalments))
                                    }
                                }
                                .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                                .accessibilityLabel(app.t("afford.alt.checkLabel", altText(alt)))
                            }
                        }
                        .pyxisCard(padding: 12)
                    }
                }
            }
        }
    }

    private func altText(_ alt: AffordAnswer.Alternative) -> String {
        switch alt.kind {
        case "split": return app.t("afford.alt.split", String(alt.instalments), app.money(alt.instalmentCents), app.date(alt.startDate))
        case "later": return app.t("afford.alt.later", app.date(alt.startDate))
        case "smaller": return app.t("afford.alt.smaller", app.money(alt.amountCents), app.date(alt.startDate))
        default: return app.t("afford.alt.financing", app.money(alt.amountCents), app.date(alt.startDate))
        }
    }

    private func legend(_ c: Color, _ text: String) -> some View {
        HStack(spacing: 4) {
            Capsule().fill(c).frame(width: 14, height: 3)
            Text(text).foregroundStyle(Color.mutedInk)
        }
    }

    @ViewBuilder private func verdictPill(_ v: String) -> some View {
        switch v {
        case "yes": Pill(text: app.t("afford.verdict.yes"))
        case "tight": Pill(text: app.t("afford.verdict.tight"), fill: .carobSoft, foreground: .carobDeep)
        default: Pill(text: app.t("afford.verdict.no"), fill: .shortfallSoft, foreground: .shortfall)
        }
    }
}

struct BulletLabel: LabelStyle {
    func makeBody(configuration: Configuration) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            configuration.icon.font(.caption2).imageScale(.small).foregroundStyle(Color.mutedInk).accessibilityHidden(true)
            configuration.title
        }
    }
}
