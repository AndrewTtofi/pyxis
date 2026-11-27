// Weekly brief: the note Pyxis sends every week, with a week picker and Share (GET /brief, /brief/email.txt).
// Mirrors web/components/brief/*. CC BY-SA 4.0.
import SwiftUI

private struct BriefData: Sendable {
    var brief: Brief
    var text: String
}

struct BriefView: View {
    @Environment(AppModel.self) private var app
    @State private var week: Int?

    var body: some View {
        Page(title: app.t("brief.title"), subtitle: app.t("brief.subtitle")) {
            let q = "lang=\(app.lang.rawValue)" + (week.map { "&week=\($0)" } ?? "")
            Loaded({ api in
                async let b: Brief = api.get("/brief?\(q)")
                async let t: String = api.text("/brief/email.txt?\(q)")
                return try await BriefData(brief: b, text: t)
            }) { data, _ in
                content(data)
            }
            .id(q)
        }
    }

    private func content(_ data: BriefData) -> some View {
        let b = data.brief
        return VStack(alignment: .leading, spacing: 16) {
            if b.weeks.count > 1 {
                HStack {
                    Text(app.t("brief.weeks")).font(.subheadline).foregroundStyle(Color.mutedInk)
                    Spacer(minLength: 8)
                    Picker(app.t("brief.weeks"), selection: Binding(get: { week ?? b.week.offset }, set: { week = $0 })) {
                        ForEach(b.weeks) { w in Text(w.label).tag(w.offset) }
                    }
                    .pickerStyle(.menu)
                    .accessibilityIdentifier("briefWeek")
                }
            }
            HStack {
                Text(b.week.sent ? app.t("brief.sentOn", app.date(b.week.sendDate, .dayMonth)) : b.week.range)
                    .font(.footnote).foregroundStyle(Color.mutedInk)
                Spacer()
                ShareLink(item: data.text, subject: Text(b.subject), message: Text(b.subject)) {
                    Label(app.t("ios.share"), systemImage: "square.and.arrow.up")
                }
                .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                .accessibilityIdentifier("shareBrief")
            }
            if b.week.sent {
                Text(app.t("brief.sentNote")).font(.footnote).foregroundStyle(Color.mutedInk)
            }

            VStack(alignment: .leading, spacing: 14) {
                VStack(alignment: .leading, spacing: 4) {
                    Text("\(app.t("brief.from")): \(app.t("brief.fromName"))").font(.footnote).foregroundStyle(Color.mutedInk)
                    Text(b.subject).font(.headline).foregroundStyle(Color.ink).accessibilityIdentifier("briefSubject")
                }
                Divider()
                Text(b.greeting).font(.body).foregroundStyle(Color.ink)
                ForEach(Array(b.intro.enumerated()), id: \.offset) { _, p in
                    Text(p).font(.body).foregroundStyle(Color.ink).fixedSize(horizontal: false, vertical: true)
                }
                ForEach(b.sections) { s in section(s) }
                VStack(alignment: .leading, spacing: 2) {
                    ForEach(Array(b.signoff.enumerated()), id: \.offset) { _, l in Text(l).font(.body).foregroundStyle(Color.ink) }
                }
                Text(b.footer).font(.footnote).foregroundStyle(Color.mutedInk)
            }
            .pyxisCard()

            if let d = b.delivery {
                VStack(alignment: .leading, spacing: 6) {
                    Text(app.t("brief.delivery.title")).font(.headline).foregroundStyle(Color.ink)
                    Text(d.enabled ? (d.summary ?? "") : app.t("brief.delivery.off")).font(.subheadline).foregroundStyle(Color.ink)
                    Text(app.t("brief.delivery.demo")).font(.footnote).foregroundStyle(Color.mutedInk)
                }
                .pyxisCard()
            }
        }
    }

    private func section(_ s: Brief.Section) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(s.title).font(.headline).foregroundStyle(Color.ink).accessibilityAddTraits(.isHeader)
            ShowMoreList(items: s.items.indices.map { $0 }, id: \.self, name: "brief.\(s.id)", spacing: 8) { i in
                let it = s.items[i]
                VStack(alignment: .leading, spacing: 2) {
                    HStack(alignment: .firstTextBaseline) {
                        Text(it.text).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                        Spacer(minLength: 8)
                        if let a = it.amount {
                            Text(a).font(.subheadline.weight(.semibold)).monospacedDigit()
                                .foregroundStyle(it.tone == "in" ? Color.verdigrisDeep : Color.ink)
                        }
                    }
                    if let w = it.when { Text(w).font(.footnote).foregroundStyle(Color.mutedInk) }
                    if let d = it.detail { Text(d).font(.footnote).foregroundStyle(Color.mutedInk) }
                }
                .accessibilityElement(children: .combine)
            }
            if let n = s.note { Text(n).font(.footnote).foregroundStyle(Color.mutedInk) }
        }
    }
}
