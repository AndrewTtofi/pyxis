// Swift Charts versions of the web's forecast chart and 12-month growth path. CC BY-SA 4.0.
import Charts
import SwiftUI

/// Y axis labels in euros with the locale's currency format.
private func euroAxis(_ lang: Lang) -> some AxisContent {
    AxisMarks(position: .leading, values: .automatic(desiredCount: 5)) { value in
        AxisGridLine().foregroundStyle(Color.hairline)
        AxisValueLabel {
            if let v = value.as(Double.self) {
                Text(compactMoney(v, lang)).font(.caption2).foregroundStyle(Color.mutedInk)
            }
        }
    }
}

/// "€12k" / "12 χιλ. €" style axis labels.
func compactMoney(_ euros: Double, _ lang: Lang) -> String {
    let f = NumberFormatter()
    f.locale = lang.locale
    f.numberStyle = .currency
    f.currencyCode = "EUR"
    f.maximumFractionDigits = 0
    if abs(euros) >= 1000 {
        let k = Fmt.number(euros / 1000, lang, fraction: abs(euros) >= 10000 ? 0 : 1)
        return lang == .el ? "\(k) χιλ. €" : "€\(k)k".replacingOccurrences(of: "€-", with: "−€")
    }
    return f.string(from: NSNumber(value: euros)) ?? "\(euros)"
}


/// Month labels in the app's language (Swift Charts' own date formats follow the device locale).
func monthAxis(_ lang: Lang, every count: Int = 1, grid: Bool = true) -> some AxisContent {
    AxisMarks(values: .stride(by: .month, count: count)) { value in
        if grid { AxisGridLine().foregroundStyle(Color.hairline.opacity(0.6)) }
        AxisValueLabel {
            if let d = value.as(Date.self) {
                Text(Fmt.date(d, lang, .monthShort)).font(.caption2).foregroundStyle(Color.mutedInk)
            }
        }
    }
}

// MARK: 90-day forecast

struct ForecastChart: View {
    @Environment(AppModel.self) private var app
    let forecast: Forecast

    private struct Row: Identifiable {
        let date: Date
        let iso: String
        let balance: Double
        let baseline: Double
        var id: String { iso }
    }

    var body: some View {
        let s = forecast.summary
        let rows = forecast.points.compactMap { p -> Row? in
            guard let d = Fmt.day(p.date) else { return nil }
            return Row(date: d, iso: p.date, balance: Double(p.balanceCents) / 100, baseline: Double(p.baselineCents) / 100)
        }
        let planHelped = s.baselineGapCents > s.gapCents
        let lowest = rows.min { $0.balance < $1.balance }
        let buffer = Double(s.bufferCents ?? 0) / 100
        let bands = Self.cityBands(forecast.signals ?? [], first: forecast.points.first?.date, last: forecast.points.last?.date)

        VStack(alignment: .leading, spacing: 10) {
            Chart {
                // Smart Nicosia events already in the forecast: a faint band over their dates (verdigris busier,
                // carob quieter), behind everything else, like the web's ReferenceArea.
                ForEach(bands) { b in
                    if let x1 = Fmt.day(b.x1), let x2 = Fmt.day(b.x2) {
                        RectangleMark(xStart: .value("Start", x1), xEnd: .value("End", x2))
                            .foregroundStyle(b.uplift >= 0 ? Color.verdigrisDeep.opacity(0.08) : Color.carob.opacity(0.14))
                            .accessibilityLabel(app.t.pick(b.name, b.nameEl))
                            .accessibilityValue(app.t("cityLife.chart.tooltip", app.t.pick(b.name, b.nameEl), CityForecastNote.pct(b.uplift))
                                + ", \(app.date(b.start))–\(app.date(b.end))")
                    }
                }
                ForEach(rows) { r in
                    AreaMark(x: .value("Date", r.date), yStart: .value("Zero", 0), yEnd: .value("Below zero", min(r.balance, 0)))
                        .foregroundStyle(Color.shortfall.opacity(0.28))
                        .interpolationMethod(.monotone)
                        .accessibilityHidden(true)
                    if planHelped {
                        LineMark(x: .value("Date", r.date), y: .value("Balance", r.baseline), series: .value("Series", "baseline"))
                            .foregroundStyle(Color.baselineGrey)
                            .lineStyle(StrokeStyle(lineWidth: 2, dash: [5, 4]))
                            .interpolationMethod(.monotone)
                            .accessibilityHidden(true)
                    }
                    LineMark(x: .value("Date", r.date), y: .value("Balance", r.balance), series: .value("Series", "balance"))
                        .foregroundStyle(Color.ink)
                        .lineStyle(StrokeStyle(lineWidth: 2.5, lineCap: .round))
                        .interpolationMethod(.monotone)
                        .accessibilityLabel(app.date(r.iso, .dayMonth))
                        .accessibilityValue(app.money(Int(r.balance * 100)))
                }
                RuleMark(y: .value("Zero", 0))
                    .foregroundStyle(Color.ink.opacity(0.35))
                    .lineStyle(StrokeStyle(lineWidth: 1))
                    .accessibilityHidden(true)
                if buffer > 0 {
                    RuleMark(y: .value("Buffer", buffer))
                        .foregroundStyle(Color.carob)
                        .lineStyle(StrokeStyle(lineWidth: 1.5, dash: [6, 4]))
                        .accessibilityHidden(true)
                }
                if let lowest, lowest.balance < 0 {
                    PointMark(x: .value("Date", lowest.date), y: .value("Balance", lowest.balance))
                        .foregroundStyle(Color.shortfall)
                        .symbolSize(70)
                        .annotation(position: .bottom, alignment: .center, spacing: 4) {
                            Text(app.money(Int(lowest.balance * 100)))
                                .font(.caption.weight(.bold))
                                .foregroundStyle(Color.shortfall)
                                .padding(.horizontal, 6).padding(.vertical, 2)
                                .background(Color.white.opacity(0.9), in: Capsule())
                        }
                        .accessibilityLabel(app.t("forecast.lowest"))
                        .accessibilityValue(app.t("forecast.lowestLabel", app.money(Int(lowest.balance * 100)), app.date(lowest.iso, .dayMonth)))
                }
            }
            .chartYAxis { euroAxis(app.lang) }
            .chartXAxis { monthAxis(app.lang) }
            .chartYScale(domain: .automatic(includesZero: true))
            .frame(height: 260)
            .accessibilityLabel(app.t("forecast.chartLabel"))
            .accessibilityIdentifier("forecastChart")

            Legend(items: legendItems(planHelped: planHelped, short: s.lowestBalanceCents < 0, buffer: s.bufferCents ?? 0,
                                      city: !bands.isEmpty))
                .frame(maxWidth: .infinity, alignment: .leading)
                .fixedSize(horizontal: false, vertical: true)
            CityForecastNote(signals: forecast.signals ?? [])
        }
    }

    struct CityBand: Identifiable {
        let id: String
        let name: String
        let nameEl: String
        let start: String
        let end: String
        let uplift: Double
        /// Clamped to the chart's first and last day.
        let x1: String
        let x2: String
    }

    /// City events that overlap the chart, clamped to its first and last day (ISO dates compare as strings).
    static func cityBands(_ signals: [CitySignal], first: String?, last: String?) -> [CityBand] {
        guard let first, let last else { return [] }
        return signals.filter { $0.end >= first && $0.start <= last }.map {
            CityBand(id: $0.id, name: $0.name, nameEl: $0.nameEl, start: $0.start, end: $0.end, uplift: $0.uplift,
                     x1: max($0.start, first), x2: min($0.end, last))
        }
    }

    private func legendItems(planHelped: Bool, short: Bool, buffer: Int, city: Bool) -> [Legend.Item] {
        var items: [Legend.Item] = [.init(label: app.t("forecast.balance"), color: .ink, style: .line)]
        if city { items.append(.init(label: app.t("cityLife.chart.legend"), color: .verdigrisDeep.opacity(0.18), style: .block)) }
        if short { items.append(.init(label: app.t("forecast.shortfall"), color: .shortfall.opacity(0.4), style: .block)) }
        if buffer > 0 { items.append(.init(label: "\(app.t("alerts.buffer.legend")) (\(app.money(buffer)))", color: .carob, style: .dashed)) }
        if planHelped { items.append(.init(label: app.t("forecast.withoutPlan"), color: .baselineGrey, style: .dashed)) }
        return items
    }
}

// MARK: 12-month path

struct GrowthPathChart: View {
    @Environment(AppModel.self) private var app
    let path: GrowthTrajectory

    private struct Row: Identifiable {
        let date: Date
        let iso: String
        let series: String
        let euros: Double
        var id: String { iso + series }
    }

    var body: some View {
        let applied = path.application != nil
        let showPlan = path.planApplied || path.bridgeApplied
        let keys = showPlan ? ["asIs", "plan", "growth"] : ["asIs", "growth"]
        let rows: [Row] = path.points.flatMap { p -> [Row] in
            guard let d = Fmt.day(p.date) else { return [] }
            return keys.map { k in
                let c = k == "asIs" ? p.asIsCents : k == "plan" ? p.planCents : p.growthCents
                return Row(date: d, iso: p.date, series: k, euros: Double(c) / 100)
            }
        }
        let dip = path.points.min { $0.asIsCents < $1.asIsCents }
        let last = path.points.last

        VStack(alignment: .leading, spacing: 10) {
            Text(app.t("growth.path.title")).font(.headline).foregroundStyle(Color.ink)
            Chart {
                ForEach(rows) { r in
                    LineMark(x: .value("Date", r.date), y: .value("Balance", r.euros), series: .value("Series", r.series))
                        .foregroundStyle(color(r.series))
                        .lineStyle(StrokeStyle(lineWidth: r.series == "growth" ? 3 : 2,
                                               dash: r.series == "growth" && !applied ? [7, 5] : []))
                        .interpolationMethod(.monotone)
                        .accessibilityLabel("\(name(r.series, applied: applied)), \(app.date(r.iso, .dayMonth))")
                        .accessibilityValue(app.money(Int(r.euros * 100)))
                }
                RuleMark(y: .value("Zero", 0))
                    .foregroundStyle(Color.ink.opacity(0.35))
                    .accessibilityHidden(true)
                if let dip, dip.asIsCents < 0, let d = Fmt.day(dip.date) {
                    PointMark(x: .value("Date", d), y: .value("Balance", Double(dip.asIsCents) / 100))
                        .foregroundStyle(Color.shortfall)
                        .symbolSize(60)
                        .annotation(position: .bottom, spacing: 2) {
                            Text(app.money(dip.asIsCents)).font(.caption2.weight(.bold)).foregroundStyle(Color.shortfall)
                        }
                        .accessibilityHidden(true)
                }
                if let last, let d = Fmt.day(last.date) {
                    PointMark(x: .value("Date", d), y: .value("Balance", Double(last.growthCents) / 100))
                        .foregroundStyle(Color.verdigris)
                        .symbolSize(50)
                        .annotation(position: .topLeading, spacing: 4) {
                            Text(app.money(last.growthCents))
                                .font(.caption.weight(.bold))
                                .foregroundStyle(Color.verdigrisDeep)
                                .padding(.horizontal, 6).padding(.vertical, 2)
                                .background(Color.white.opacity(0.9), in: Capsule())
                        }
                        .accessibilityHidden(true)
                }
            }
            .chartYAxis { euroAxis(app.lang) }
            .chartXAxis { monthAxis(app.lang, every: 2) }
            .chartYScale(domain: .automatic(includesZero: true))
            .frame(height: 260)
            .accessibilityLabel(app.t("growth.path.chartLabel"))
            .accessibilityIdentifier("growthChart")

            Legend(items: keys.map { k in
                Legend.Item(label: name(k, applied: applied), color: color(k),
                            style: k == "growth" && !applied ? .dashed : .line)
            })
            Text(app.t("growth.path.note", app.date(path.horizonEnd, .dayMonth)))
                .font(.caption)
                .foregroundStyle(Color.mutedInk)
        }
    }

    private func color(_ k: String) -> Color {
        switch k {
        case "asIs": .baselineGrey
        case "plan": .ink
        default: .verdigris
        }
    }

    private func name(_ k: String, applied: Bool) -> String {
        switch k {
        case "asIs": app.t("growth.path.asIs")
        case "plan": app.t("growth.path.plan")
        default: applied ? app.t("growth.path.growth") : "\(app.t("growth.path.growth")) (\(app.t("growth.path.ifApply")))"
        }
    }
}

// MARK: Legend

struct Legend: View {
    struct Item: Hashable {
        enum Style: Hashable { case line, dashed, block }
        let label: String
        let color: Color
        let style: Style
    }

    let items: [Item]

    var body: some View {
        // One row when it fits, else two columns, else one per line (a wrapping layout here could report one line
        // and draw two, overlapping what comes next).
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 14) { ForEach(items, id: \.self) { entry($0) } }
            Grid(alignment: .leading, horizontalSpacing: 14, verticalSpacing: 6) {
                ForEach(Array(stride(from: 0, to: items.count, by: 2)), id: \.self) { i in
                    GridRow {
                        entry(items[i])
                        if i + 1 < items.count { entry(items[i + 1]) }
                    }
                }
            }
            VStack(alignment: .leading, spacing: 6) { ForEach(items, id: \.self) { entry($0) } }
        }
        .accessibilityElement(children: .combine)
    }

    private func entry(_ item: Item) -> some View {
        HStack(spacing: 6) {
            swatch(item)
            Text(item.label).font(.caption).foregroundStyle(Color.mutedInk).fixedSize(horizontal: false, vertical: true)
        }
    }

    @ViewBuilder
    private func swatch(_ item: Item) -> some View {
        switch item.style {
        case .line:
            Capsule().fill(item.color).frame(width: 18, height: 3)
        case .dashed:
            Path { p in p.move(to: CGPoint(x: 0, y: 1.5)); p.addLine(to: CGPoint(x: 18, y: 1.5)) }
                .stroke(item.color, style: StrokeStyle(lineWidth: 2, dash: [4, 3]))
                .frame(width: 18, height: 3)
        case .block:
            RoundedRectangle(cornerRadius: 2).fill(item.color).frame(width: 18, height: 10)
        }
    }
}

/// Wraps children onto new lines (legends, chips).
nonisolated struct FlowLayout: Layout {
    var spacing: CGFloat = 8
    var lineSpacing: CGFloat = 8

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let width = proposal.width ?? .infinity
        var x: CGFloat = 0, y: CGFloat = 0, lineH: CGFloat = 0, maxX: CGFloat = 0
        for v in subviews {
            let s = v.sizeThatFits(ProposedViewSize(width: width, height: nil))
            if x > 0 && x + s.width > width { x = 0; y += lineH + lineSpacing; lineH = 0 }
            x += s.width + spacing
            maxX = max(maxX, x - spacing)
            lineH = max(lineH, s.height)
        }
        return CGSize(width: min(maxX, width), height: y + lineH)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var x = bounds.minX, y = bounds.minY, lineH: CGFloat = 0
        for v in subviews {
            let s = v.sizeThatFits(ProposedViewSize(width: bounds.width, height: nil))
            if x > bounds.minX && x + s.width > bounds.maxX { x = bounds.minX; y += lineH + lineSpacing; lineH = 0 }
            v.place(at: CGPoint(x: x, y: y), proposal: ProposedViewSize(width: min(s.width, bounds.width), height: s.height))
            x += s.width + spacing
            lineH = max(lineH, s.height)
        }
    }
}
