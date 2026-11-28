// Reports with "Download PDF" (GET /reports, /reports/pdf). CC BY-SA 4.0.
import Charts
import SwiftUI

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
