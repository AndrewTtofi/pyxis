// Smart Nicosia summary (GET /city/overview) and Reports with "Download PDF" (GET /reports, /reports/pdf). CC BY-SA 4.0.
import Charts
import SwiftUI

struct CityView: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Page(title: app.t("nav.city"), subtitle: app.t("city.subtitle")) {
            Loaded({ [lang = app.lang] in try await $0.get("/city/overview?lang=\(lang.rawValue)", as: CityOverview.self) }) { c, _ in
                VStack(alignment: .leading, spacing: 16) {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(app.t("city.effect")).font(.subheadline).foregroundStyle(Color.mutedInk)
                        Text(app.money(c.totalEffectCents, sign: true))
                            .font(.largeTitle.weight(.bold)).monospacedDigit()
                            .foregroundStyle(c.totalEffectCents >= 0 ? Color.verdigrisDeep : Color.shortfall)
                        Text("\(c.shop.street) · \(c.shop.area)").font(.footnote).foregroundStyle(Color.mutedInk)
                    }
                    .pyxisCard()
                    .accessibilityElement(children: .combine)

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

                    SectionHeader(title: app.t("city.events"))
                    ShowMoreList(c.events, name: "cityEvents") { e in
                        HStack(alignment: .top, spacing: 12) {
                            Image(systemName: icon(e.kind)).foregroundStyle(Color.verdigrisDeep).frame(width: 24).accessibilityHidden(true)
                            VStack(alignment: .leading, spacing: 3) {
                                Text(e.name).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                                Text("\(app.date(e.start)) – \(app.date(e.end))").font(.footnote).foregroundStyle(Color.mutedInk)
                            }
                            Spacer(minLength: 8)
                            if let eff = e.effectCents {
                                Text(app.money(eff, sign: true)).font(.subheadline.weight(.semibold)).monospacedDigit()
                                    .foregroundStyle(eff >= 0 ? Color.verdigrisDeep : Color.shortfall)
                            } else {
                                Text(app.t("city.notice")).font(.caption).foregroundStyle(Color.mutedInk)
                            }
                        }
                        .pyxisCard(padding: 12)
                        .accessibilityElement(children: .combine)
                    }

                    SectionHeader(title: app.t("city.suggestions"))
                    ShowMoreList(c.suggestions, name: "citySuggestions") { s in
                        VStack(alignment: .leading, spacing: 6) {
                            Pill(text: s.partner == "jinius" ? "Jinius" : app.t("financing.eyebrow"))
                            Text(s.title).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                            Text(s.body).font(.footnote).foregroundStyle(Color.mutedInk)
                            if let href = s.href, let cta = s.cta {
                                Button(cta) { app.navigate(href: href) }
                                    .font(.subheadline.weight(.semibold))
                                    .frame(minHeight: Metrics.minTap)
                            }
                        }
                        .pyxisCard()
                    }

                    Label(c.sourceNote, systemImage: "info.circle")
                        .font(.footnote)
                        .foregroundStyle(Color.mutedInk)
                }
            }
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

struct ReportsView: View {
    @Environment(AppModel.self) private var app
    @State private var pdfURL: URL?
    @State private var downloading = false
    @State private var pdfError: String?

    var body: some View {
        Page(title: app.t("nav.reports"), subtitle: app.t("reports.subtitle")) {
            Button {
                Task { await downloadPDF() }
            } label: {
                HStack {
                    if downloading { ProgressView().tint(.white) } else { Image(systemName: "arrow.down.doc") }
                    Text(downloading ? app.t("reports.preparing") : app.t("reports.pdf"))
                }
                .frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(downloading)
            .accessibilityIdentifier("downloadPDF")
            if let pdfError {
                Text(pdfError).font(.subheadline).foregroundStyle(Color.shortfall)
            }

            Loaded({ try await $0.get("/reports", as: Reports.self) }) { r, _ in
                VStack(alignment: .leading, spacing: 16) {
                    VStack(spacing: 10) {
                        KeyValueRow(label: app.t("reports.avgSales"), value: app.money(r.key.avgSalesCents))
                        KeyValueRow(label: app.t("reports.avgCosts"), value: app.money(r.key.avgRunningCostsCents))
                        KeyValueRow(label: app.t("reports.avgLeft"), value: app.money(r.key.avgLeftCents),
                                    valueColor: r.key.avgLeftCents >= 0 ? .verdigrisDeep : .shortfall)
                        KeyValueRow(label: app.t("reports.outstanding"), value: app.money(r.key.outstandingCents))
                        if let days = r.key.avgDaysToPay {
                            KeyValueRow(label: app.t("reports.daysToPay"), value: app.t("reports.days", Fmt.number(days, app.lang)))
                        }
                    }
                    .pyxisCard()

                    VStack(alignment: .leading, spacing: 8) {
                        Text(app.t("reports.months")).font(.headline).foregroundStyle(Color.ink)
                        Chart {
                            ForEach(r.months) { m in
                                BarMark(x: .value("Month", Fmt.monthLabel(m.month, app.lang, short: true)),
                                        y: .value("Amount", Double(m.inCents) / 100))
                                    .foregroundStyle(by: .value("Kind", app.t("reports.in")))
                                    .position(by: .value("Kind", app.t("reports.in")))
                                    .accessibilityLabel(Fmt.monthLabel(m.month, app.lang))
                                    .accessibilityValue("\(app.t("reports.in")) \(app.money(m.inCents))")
                                BarMark(x: .value("Month", Fmt.monthLabel(m.month, app.lang, short: true)),
                                        y: .value("Amount", Double(abs(m.outCents)) / 100))
                                    .foregroundStyle(by: .value("Kind", app.t("reports.out")))
                                    .position(by: .value("Kind", app.t("reports.out")))
                                    .accessibilityLabel(Fmt.monthLabel(m.month, app.lang))
                                    .accessibilityValue("\(app.t("reports.out")) \(app.money(abs(m.outCents)))")
                            }
                        }
                        .chartForegroundStyleScale([app.t("reports.in"): Color.verdigris, app.t("reports.out"): Color.ink])
                        .chartYAxis {
                            AxisMarks(position: .leading) { v in
                                AxisGridLine().foregroundStyle(Color.hairline)
                                AxisValueLabel { if let d = v.as(Double.self) { Text(compactMoney(d, app.lang)).font(.caption2) } }
                            }
                        }
                        .frame(height: 200)
                        .accessibilityLabel(app.t("reports.months"))
                    }
                    .pyxisCard()

                    VStack(alignment: .leading, spacing: 10) {
                        Text(app.t("reports.customers")).font(.headline).foregroundStyle(Color.ink)
                        ForEach(r.customers) { c in
                            KeyValueRow(label: c.name, value: app.money(c.invoicedCents))
                        }
                        Divider()
                        Text(app.t("reports.suppliers")).font(.headline).foregroundStyle(Color.ink)
                        ForEach(r.suppliers) { s in
                            KeyValueRow(label: s.name, value: app.money(s.spentCents))
                        }
                    }
                    .pyxisCard()
                }
            }
        }
        .sheet(item: Binding(get: { pdfURL.map(SharedFile.init) }, set: { if $0 == nil { pdfURL = nil } })) { file in
            ShareSheet(items: [file.url])
        }
    }

    private func downloadPDF() async {
        downloading = true
        pdfError = nil
        defer { downloading = false }
        do {
            let data = try await app.api.raw("GET", "/reports/pdf?lang=\(app.lang.rawValue)", accept: "application/pdf")
            let name = app.lang == .el ? "Pyxis-anafora.pdf" : "Pyxis-report.pdf"
            let url = FileManager.default.temporaryDirectory.appendingPathComponent(name)
            try data.write(to: url, options: .atomic)
            pdfURL = url
        } catch {
            pdfError = app.t("error.load", error.localizedDescription)
        }
    }
}

struct SharedFile: Identifiable {
    let url: URL
    var id: String { url.absoluteString }
}

/// UIActivityViewController for the PDF share sheet.
struct ShareSheet: UIViewControllerRepresentable {
    let items: [Any]
    func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(activityItems: items, applicationActivities: nil)
    }
    func updateUIViewController(_ vc: UIActivityViewController, context: Context) {}
}
