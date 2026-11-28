// "Money Pyxis found you" (GET /value, api/app/value.py, docs/value-api.md): what the owner said yes to, in euros
// a year, and what more is waiting. On business and personal Home, like web/components/value/found-card.tsx.
// Read only. CC BY-SA 4.0.
import SwiftUI

nonisolated struct ValueSummary: Decodable, Sendable {
    nonisolated struct Item: Decodable, Sendable, Identifiable {
        let source: String
        let ref: String
        let label: String
        let labelEl: String
        let yearlyCents: Int
        let kind: String  // saved | avoided | earned
        let basis: String  // exact | estimate | expected
        let at: String?
        let href: String
        var id: String { "\(source):\(ref)" }
    }

    nonisolated struct Next: Decodable, Sendable {
        let label: String
        let labelEl: String
        let href: String
    }

    let foundYearCents: Int
    let items: [Item]
    let waitingCents: Int
    let waitingCount: Int
    let next: Next?
    let soonerCents: Int
    let explain: String
    let explainEl: String
}

struct FoundCard: View {
    @Environment(AppModel.self) private var app
    let workspace: String  // business | personal
    @State private var data: ValueSummary?

    var body: some View {
        // A zero-height placeholder until loaded, so `.task` runs (an empty Group never appears).
        VStack(spacing: 0) {
            if let data { card(data) } else { Color.clear.frame(height: 0) }
        }
        .task(id: "\(app.dataVersion)-\(workspace)") {
            if let v: ValueSummary = try? await app.api.get("/value?workspace=\(workspace)") { data = v }
        }
    }

    private func card(_ d: ValueSummary) -> some View {
        let found = d.foundYearCents > 0
        return VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .top, spacing: 10) {
                Image(systemName: "eurosign.circle")
                    .font(.title3)
                    .foregroundStyle(Color.verdigrisDeep)
                    .accessibilityHidden(true)
                Text(found ? app.t("value.found", app.money(d.foundYearCents)) : app.t("value.empty"))
                    .font(.headline)
                    .foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                    .contentTransition(.numericText())
                    .accessibilityIdentifier("valueFound")
            }
            if d.waitingCount > 0, let next = d.next {
                Button {
                    app.navigate(href: next.href)
                } label: {
                    HStack(spacing: 4) {
                        Text(waitingText(d, found: found)).multilineTextAlignment(.leading)
                        Image(systemName: "arrow.right").accessibilityHidden(true)
                    }
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(Color.verdigrisDeep)
                    .frame(maxWidth: .infinity, minHeight: Metrics.minTap, alignment: .leading)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityIdentifier("valueWaiting")
            }
            if found {
                DetailsDisclosure(title: app.t("value.details"), identifier: "valueDetails") {
                    VStack(alignment: .leading, spacing: 8) {
                        ForEach(d.items) { row($0) }
                        if d.soonerCents > 0 {
                            Text(app.t("value.sooner", app.money(d.soonerCents)))
                                .font(.subheadline).foregroundStyle(Color.mutedInk)
                        }
                        Text(app.t.pick(d.explain, d.explainEl))
                            .font(.subheadline).foregroundStyle(Color.mutedInk)
                    }
                    .fixedSize(horizontal: false, vertical: true)
                }
            }
        }
        .pyxisCard(padding: 14, stroke: .verdigris)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("valueCard-\(workspace)")
    }

    private func waitingText(_ d: ValueSummary, found: Bool) -> String {
        let amount = app.money(d.waitingCents)
        let key = found
            ? (d.waitingCount == 1 ? "value.waitingOne" : "value.waiting")
            : (d.waitingCount == 1 ? "value.waitingFirstOne" : "value.waitingFirst")
        return d.waitingCount == 1 ? app.t(key, amount) : app.t(key, d.waitingCount, amount)
    }

    private func row(_ i: ValueSummary.Item) -> some View {
        let amount = i.source == "plan" ? app.money(i.yearlyCents) : app.t("value.perYear", app.money(i.yearlyCents))
        var tag = app.t("value.kind.\(i.kind)")
        if i.basis != "exact" { tag += ", " + app.t("value.basis.\(i.basis)") }
        return VStack(alignment: .leading, spacing: 2) {
            Text(app.t.pick(i.label, i.labelEl)).font(.subheadline).foregroundStyle(Color.ink)
            Text("\(amount) · \(tag)").font(.subheadline.weight(.semibold)).monospacedDigit().foregroundStyle(Color.mutedInk)
        }
        .accessibilityElement(children: .combine)
    }
}
