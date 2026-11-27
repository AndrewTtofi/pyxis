// "Your next best moves": Bank of Cyprus, Jinius and JCC steps ranked by what they are worth to the customer
// now (GET /actions/next, api/app/actions/engine.py). One tap asks for confirmation (with the amount), then
// calls the existing endpoint, which runs the funds check and writes the audit log. Mirrors
// web/components/actions/next-moves.tsx. CC BY-SA 4.0.
import SwiftUI

nonisolated struct NextActions: Decodable, Sendable {
    let workspace: String
    let today: String
    let actions: [NextAction]
    let total: Int
}

nonisolated struct NextAction: Decodable, Sendable, Identifiable, Equatable {
    let id: String
    let partner: String
    let kind: String
    let title: String
    let why: String
    let cta: String
    let done: String
    let benefitCents: Int
    let benefitKind: String
    let benefitLabel: String
    let dueDate: String?
    let score: Double
    let method: String?
    let path: String?
    let body: JSONValue?
    let href: String?
    let amountCents: Int?

    /// Shown elsewhere on the overview: the agents' plan, the bridge offer card and the plan run.
    var isPlan: Bool { id.hasPrefix("proposal:") || id.hasPrefix("plan:") }
}

struct NextMovesSection: View {
    @Environment(AppModel.self) private var app
    let workspace: String
    var exclude: (NextAction) -> Bool = { _ in false }
    var shown = 3
    /// The overview's single slot: no header, no "show more".
    var compact = false
    var showHeader = true

    @State private var data: NextActions?
    @State private var expanded = false
    @State private var confirming: NextAction?
    @State private var busy: String?
    @State private var done: [String: String] = [:]
    @State private var error: String?
    @State private var hidden: [String] = NextMovesSection.hiddenToday()

    private var actions: [NextAction] { (data?.actions ?? []).filter { !exclude($0) && !hidden.contains($0.id) } }

    private static let notNowKey = "pyxis.moves.notNow"

    /// Moves put aside with "Not now" on this device, for today only.
    static func hiddenToday() -> [String] {
        let d = UserDefaults.standard.dictionary(forKey: notNowKey) ?? [:]
        guard d["day"] as? String == Self.today() else { return [] }
        return d["ids"] as? [String] ?? []
    }

    private static func today() -> String {
        let f = DateFormatter()
        f.dateFormat = "yyyy-MM-dd"
        return f.string(from: .now)
    }

    private func notNow(_ a: NextAction) {
        withAnimation(.easeInOut(duration: 0.2)) { hidden.append(a.id) }
        UserDefaults.standard.set(["day": Self.today(), "ids": hidden], forKey: Self.notNowKey)
    }

    private func icon(_ a: NextAction) -> String {
        switch a.kind {
        case "plan": "checklist"
        case "free_fix": a.partner == "jcc" ? "bell.badge" : "calendar.badge.clock"
        case "bridge": "building.columns"
        case "growth_loan": "chart.line.uptrend.xyaxis"
        case "batch": "square.stack.3d.up"
        case "payroll": "person.3"
        case "utility": "bolt"
        case "einvoice": "doc.text.fill"
        case "invite": "person.badge.plus"
        case "shop": "storefront"
        case "tender": "tag"
        case "idle_cash": "banknote"
        case "round_up": "dollarsign.circle"
        case "standing_order": "arrow.triangle.2.circlepath"
        case "bill": "doc.plaintext"
        default: "chart.pie"
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if showHeader && !compact { SectionHeader(title: app.t("moves.title"), subtitle: app.t("moves.subtitle")) }
            if data == nil {
                LoadingCard(text: app.t("moves.loading"), height: 120)
            } else if actions.isEmpty {
                Label(app.t(compact ? "overview.allDone" : "moves.none"), systemImage: "checkmark.circle.fill")
                    .font(.body)
                    .foregroundStyle(Color.ink)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .pyxisCard()
            } else {
                let visible = expanded ? actions : Array(actions.prefix(shown))
                ForEach(visible) { a in card(a) }
                if actions.count > shown && !compact {
                    Button(expanded ? app.t("moves.less") : app.t("moves.more", String(actions.count - shown))) {
                        withAnimation(.easeInOut(duration: 0.2)) { expanded.toggle() }
                    }
                    .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                    .accessibilityIdentifier("moves.more")
                }
            }
            if let error {
                StatusNote(text: app.t("moves.failed", error), error: true)
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("nextMoves.\(workspace)")
        .task(id: "\(app.dataVersion)-\(app.lang.rawValue)-\(workspace)") { await load() }
        .confirmDecision(item: $confirming, yesID: "confirmMove", message: confirmText) { a in
            Task { await run(a) }
        }
    }

    @ViewBuilder
    private func card(_ a: NextAction) -> some View {
        let source = DecisionSource(partner: a.partner)
        let who = app.t("moves.partner.\(a.partner)") + (a.dueDate.map { " · " + app.t("moves.due", app.date($0)) } ?? "")
        let finished = done[a.id]
        DecisionCard(
            source: source,
            sourceLabel: who,
            title: a.title,
            benefit: a.benefitLabel,
            primary: finished == nil ? a.cta : nil,
            primaryIcon: icon(a),
            primaryID: "moveCTA.\(a.id)",
            primaryHint: a.href == nil ? app.t("decision.hint") : app.t("a11y.opens", a.cta),
            busy: busy == a.id,
            disabled: busy != nil,
            notNowID: "moveNotNow.\(a.id)",
            emphasis: compact,
            onPrimary: { if let href = a.href { app.navigate(href: href) } else { confirming = a } },
            onNotNow: { notNow(a) },
            extra: {
                if let finished {
                    Label(finished, systemImage: "checkmark.circle.fill")
                        .font(.body.weight(.semibold))
                        .foregroundStyle(Color.verdigrisDeep)
                        .accessibilityIdentifier("moveDone.\(a.id)")
                }
            },
            details: {
                DetailsDisclosure(title: app.t("moves.why"), identifier: "moveWhy.\(a.id)") {
                    Text(a.why)
                        .font(.body)
                        .foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
        )
        .accessibilityIdentifier("move.\(a.id)")
    }

    private func confirmText(_ a: NextAction) -> String {
        var s = a.title
        if let amount = a.amountCents { s += "\n" + app.t("moves.amount", app.money(amount)) }
        return s + "\n\n" + app.t("moves.confirmNote")
    }

    private func load() async {
        do {
            data = try await app.api.get("/actions/next?workspace=\(workspace)&lang=\(app.lang.rawValue)&limit=20",
                                         as: NextActions.self)
        } catch {
            if data == nil { data = NextActions(workspace: workspace, today: "", actions: [], total: 0) }
        }
    }

    private func run(_ a: NextAction) async {
        guard let path = a.path else { return }
        busy = a.id
        error = nil
        do {
            _ = try await app.api.call(method: a.method ?? "POST", path: path, body: a.body)
            done[a.id] = a.done
            busy = nil
            try? await Task.sleep(for: .milliseconds(900))
            app.dataChanged()  // every screen refreshes; this move leaves the list
        } catch let e as APIError {
            error = e.message(app.lang)
            busy = nil
        } catch {
            self.error = error.localizedDescription
            busy = nil
        }
    }
}
