// Small shared pieces for the personal-side features: "Pyxis suggests" lines, the salary-account
// package (icon + words), and a guided plan's steps (done / next / later). CC BY-SA 4.0.
import SwiftUI

struct PyxisSuggestsRow: View {
    @Environment(AppModel.self) private var app
    let text: String
    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: "sparkles").foregroundStyle(Color.verdigrisDeep).accessibilityHidden(true)
            (Text(app.t("suggests.label") + ": ").bold() + Text(text))
                .font(.body).foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .pyxisCard(padding: 14, fill: .accentSoft, stroke: .sea)
    }
}

struct PackageListView: View {
    @Environment(AppModel.self) private var app
    let pkg: SalaryPackage
    private func icon(_ key: String) -> String {
        switch key {
        case "fee": "eurosign.circle"
        case "fast": "bolt.fill"
        default: "gift.fill"
        }
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            ForEach(pkg.items) { i in
                Label {
                    Text(app.t.pick(i.en, i.el)).font(.body).foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                } icon: {
                    Image(systemName: icon(i.icon)).foregroundStyle(Color.verdigrisDeep)
                }
            }
            Text(app.t.pick(pkg.labelEn, pkg.labelEl)).font(.caption).foregroundStyle(Color.mutedInk)
        }
    }
}

struct GuideStepsView: View {
    @Environment(AppModel.self) private var app
    let title: String
    let steps: [GuideStep]
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.headline).foregroundStyle(Color.ink).accessibilityAddTraits(.isHeader)
            ForEach(Array(steps.enumerated()), id: \.element.id) { n, s in
                HStack(alignment: .top, spacing: 10) {
                    Image(systemName: s.status == "done" ? "checkmark.circle.fill" : s.status == "next" ? "circle.inset.filled" : "circle.dashed")
                        .foregroundStyle(s.status == "todo" ? Color.mutedInk : Color.verdigrisDeep)
                        .accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text("\(n + 1). \(app.t.pick(s.titleEn, s.titleEl))")
                            .font(.subheadline.weight(.semibold))
                            .foregroundStyle(s.status == "todo" ? Color.mutedInk : Color.ink)
                        Text("\(app.t("goals.who.\(s.who)")) · \(app.t.pick(s.howEn, s.howEl))")
                            .font(.footnote).foregroundStyle(Color.mutedInk)
                    }
                    .fixedSize(horizontal: false, vertical: true)
                }
                .accessibilityElement(children: .combine)
                .accessibilityValue(app.t("goals.step.\(s.status)"))
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .pyxisCard()
    }
}
