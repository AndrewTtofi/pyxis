// Smart Nicosia inside the business (GET /city/prep, web/components/city/city-prep.tsx): the Home's "Nicosia" tab
// (one line on the next city event and what to do about it, then the stock / staff / delivery tips), the
// stock tips on Inventory, the extra shift on Staff, and the note under the forecast chart naming the next city
// events (from the forecast's own `signals`). Read only: nothing here changes the forecast. CC BY-SA 4.0.
import SwiftUI

/// Loads /city/prep once per data change and language; nil while loading or when the API has nothing.
private struct CityPrepLoader<Content: View>: View {
    @Environment(AppModel.self) private var app
    @ViewBuilder let content: (CityPrep?) -> Content
    @State private var prep: CityPrep?

    var body: some View {
        // A content view that is empty (nothing loaded yet) never appears, so its task would never run: keep a
        // one-point placeholder until the first answer.
        VStack(spacing: 0) {
            if prep == nil { Color.clear.frame(height: 1).accessibilityHidden(true) }
            content(prep)
        }
            .task(id: "\(app.dataVersion)-\(app.lang.rawValue)") {
                prep = (try? await app.api.get("/city/prep?lang=\(app.lang.rawValue)", as: CityPrep.self)) ?? prep
            }
    }
}

/// Business Home: the city line, then the tips (2, then "Show more").
struct CityHomeTab: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        CityPrepLoader { prep in
            VStack(alignment: .leading, spacing: 14) {
                if let prep {
                    if let line = prep.headline {
                        CityHomeLine(line: line)
                    }
                    CityPrepTipsCard(tips: prep.tips, title: app.t("cityLife.prep.allTitle"), shown: 2, name: "homeCityTips")
                    if prep.headline == nil && prep.tips.isEmpty {
                        Text(app.t("cityLife.p.none")).font(.subheadline).foregroundStyle(Color.mutedInk).pyxisCard()
                    }
                } else {
                    LoadingCard(text: app.t("p.loading"), height: 120)
                }
            }
        }
    }
}

/// "Nicosia: Christmas market in Eleftheria Square, 4–24 December. Expect about 18% more customers: …" → Smart Nicosia.
struct CityHomeLine: View {
    @Environment(AppModel.self) private var app
    let line: String

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Label {
                Text(line).font(.body).foregroundStyle(Color.ink).fixedSize(horizontal: false, vertical: true)
            } icon: {
                Image(systemName: "mappin.and.ellipse").foregroundStyle(Color.verdigrisDeep)
            }
            .accessibilityIdentifier("homeCityLine")
            NavigationLink(value: Route.city) {
                Label(app.t("cityLife.home.link"), systemImage: "arrow.right")
                    .labelStyle(TrailingIconLabel())
                    .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                    .frame(maxWidth: .infinity, minHeight: Metrics.minTap, alignment: .leading)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityIdentifier("homeCityLink")
        }
        .pyxisCard(padding: 14, fill: Color.accentSoft.opacity(0.7), stroke: .hairline)
        .accessibilityElement(children: .contain)
    }
}

/// Inventory / Staff: the city tips of the given kinds, soonest first, with "Why: Smart Nicosia".
struct CityPrepTips: View {
    let kinds: [String]
    let title: String
    var shown = 3
    var name = "cityTips"

    var body: some View {
        CityPrepLoader { prep in
            if let prep {
                CityPrepTipsCard(tips: prep.tips.filter { kinds.contains($0.kind) }, title: title, shown: shown, name: name)
            }
        }
    }
}

struct CityPrepTipsCard: View {
    @Environment(AppModel.self) private var app
    let tips: [CityPrep.Tip]
    let title: String
    var shown = 3
    var name = "cityTips"

    var body: some View {
        if !tips.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                Label(title, systemImage: "mappin.and.ellipse")
                    .font(.headline).foregroundStyle(Color.ink)
                    .labelStyle(TintedIconLabel())
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityAddTraits(.isHeader)
                Text(app.t("cityLife.prep.subtitle")).font(.footnote).foregroundStyle(Color.mutedInk)
                    .fixedSize(horizontal: false, vertical: true)
                ShowMoreList(tips, step: shown, name: name, spacing: 10) { tip in
                    HStack(alignment: .top, spacing: 12) {
                        Image(systemName: Self.icon(tip.kind))
                            .font(.subheadline).foregroundStyle(Color.ink)
                            .frame(width: 32, height: 32)
                            .background(Color.limestoneDeep, in: RoundedRectangle(cornerRadius: 8, style: .continuous))
                            .accessibilityHidden(true)
                        Text(tip.text).font(.body).foregroundStyle(Color.ink)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel("\(app.t("cityLife.prep.kind.\(tip.kind)")): \(tip.text)")
                }
                NavigationLink(value: Route.city) {
                    Text(app.t("cityLife.prep.why"))
                        .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                        .frame(maxWidth: .infinity, minHeight: Metrics.minTap, alignment: .leading)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityIdentifier("\(name).why")
            }
            .pyxisCard()
            .accessibilityElement(children: .contain)
            .accessibilityIdentifier(name)
        }
    }

    static func icon(_ kind: String) -> String {
        switch kind {
        case "staff": "person.2"
        case "delivery": "truck.box"
        default: "shippingbox"
        }
    }
}

/// Under the forecast chart: the next city events that move the forecast (the rest on Smart Nicosia).
struct CityForecastNote: View {
    @Environment(AppModel.self) private var app
    let signals: [CitySignal]
    var shown = 2

    var body: some View {
        let sorted = signals.sorted { $0.start < $1.start }
        let items = Array(sorted.prefix(shown))
        let more = sorted.count - items.count
        if !items.isEmpty {
            VStack(alignment: .leading, spacing: 4) {
                Label(app.t("cityLife.chart.note"), systemImage: "mappin.and.ellipse")
                    .font(.footnote).foregroundStyle(Color.mutedInk)
                    .labelStyle(TintedIconLabel())
                ForEach(items) { s in
                    Text(app.t("cityLife.chart.item", app.t.pick(s.name, s.nameEl), Self.pct(s.uplift),
                               "\(app.date(s.start))–\(app.date(s.end))"))
                        .font(.footnote.weight(.medium))
                        .foregroundStyle(s.uplift >= 0 ? Color.verdigrisDeep : Color.carobDeep)
                        .fixedSize(horizontal: false, vertical: true)
                }
                NavigationLink(value: Route.city) {
                    Text(more > 0 ? app.t("cityLife.chart.more", String(more)) : app.t("cityLife.chart.link"))
                        .font(.footnote.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                        .frame(minHeight: Metrics.minTap, alignment: .leading)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityIdentifier("forecastCityLink")
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .accessibilityElement(children: .contain)
            .accessibilityIdentifier("forecastCityNote")
        }
    }

    /// "+18%" / "−7%".
    static func pct(_ uplift: Double) -> String {
        "\(uplift > 0 ? "+" : "−")\(Int((abs(uplift) * 100).rounded()))%"
    }
}
