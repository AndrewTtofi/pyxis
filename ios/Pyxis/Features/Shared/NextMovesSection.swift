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

    private func tint(_ a: NextAction) -> Color {
        switch a.partner {
        case "jinius": .carobDeep
        case "boc": .verdigrisDeep
        default: .ink
        }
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
            SectionHeader(title: app.t("moves.title"), subtitle: app.t("moves.subtitle"))
            if data == nil {
                LoadingCard(text: app.t("moves.loading"), height: 120)
            } else if actions.isEmpty {
                Text(app.t("moves.none"))
                    .font(.subheadline)
                    .foregroundStyle(Color.mutedInk)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .pyxisCard()
            } else {
                VStack(spacing: 0) {
                    let visible = expanded ? actions : Array(actions.prefix(shown))
                    ForEach(Array(visible.enumerated()), id: \.element.id) { i, a in
                        if i > 0 { Divider().padding(.leading, 14) }
                        row(a, rank: i + 1)
                    }
                    if actions.count > shown {
                        Divider()
                        Button(expanded ? app.t("moves.less") : app.t("moves.more", String(actions.count - shown))) {
                            withAnimation(.easeInOut(duration: 0.2)) { expanded.toggle() }
                        }
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(Color.verdigrisDeep)
                        .frame(maxWidth: .infinity, minHeight: Metrics.minTap, alignment: .leading)
                        .padding(.horizontal, 14)
                        .accessibilityIdentifier("moves.more")
                    }
                }
                .background(Color.white, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
            }
            if let error {
                Text(app.t("moves.failed", error)).font(.footnote).foregroundStyle(Color.shortfall)
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("nextMoves.\(workspace)")
        .task(id: "\(app.dataVersion)-\(app.lang.rawValue)-\(workspace)") { await load() }
        .alert(app.t("moves.confirmTitle"), isPresented: Binding(get: { confirming != nil }, set: { if !$0 { confirming = nil } })) {
            Button(app.t("moves.yes")) { if let a = confirming { Task { await run(a) } } }
                .accessibilityIdentifier("confirmMove")
            Button(app.t("moves.cancel"), role: .cancel) {}
        } message: {
            if let a = confirming {
                Text(confirmText(a))
            }
        }
    }

    @ViewBuilder
    private func row(_ a: NextAction, rank: Int) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                Image(systemName: icon(a))
                    .font(.title3.weight(.semibold))
                    .foregroundStyle(tint(a))
                    .frame(width: 44, height: 44)
                    .background(tint(a).opacity(0.12), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 4) {
                    HStack(spacing: 8) {
                        Text(app.t("moves.partner.\(a.partner)"))
                            .font(.subheadline.weight(.semibold))
                            .foregroundStyle(tint(a))
                        if let due = a.dueDate {
                            Text(app.t("moves.due", app.date(due))).font(.subheadline).foregroundStyle(Color.mutedInk)
                        }
                    }
                    Text(a.title)
                        .font(.body.weight(.semibold))
                        .foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                    if !a.benefitLabel.isEmpty {
                        Text(a.benefitLabel)
                            .font(.body.weight(.semibold))
                            .monospacedDigit()
                            .foregroundStyle(Color.verdigrisDeep)
                    }
                    DisclosureGroup(app.t("moves.why")) {
                        Text(a.why)
                            .font(.subheadline)
                            .foregroundStyle(Color.ink)
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .padding(.top, 4)
                    }
                    .font(.subheadline)
                    .tint(Color.mutedInk)
                }
            }
            .accessibilityElement(children: .contain)
            if let note = done[a.id] {
                Label(note, systemImage: "checkmark")
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(Color.verdigrisDeep)
                    .accessibilityIdentifier("moveDone.\(a.id)")
            } else {
                HStack(spacing: 10) {
                    Button {
                        if let href = a.href { app.navigate(href: href) } else { confirming = a }
                    } label: {
                        if busy == a.id { ProgressView().tint(.white) } else { Text(a.cta) }
                    }
                    .buttonStyle(PrimaryButtonStyle(fill: a.href == nil ? .verdigrisDeep : .ink))
                    .disabled(busy != nil)
                    .accessibilityIdentifier("moveCTA.\(a.id)")
                    Button(app.t("moves.notNow")) { notNow(a) }
                        .buttonStyle(SecondaryButtonStyle(tint: .mutedInk))
                        .disabled(busy != nil)
                        .accessibilityLabel(app.t("moves.notNowLabel", a.title))
                        .accessibilityIdentifier("moveNotNow.\(a.id)")
                }
                .padding(.leading, 54)
            }
        }
        .padding(14)
        .accessibilityElement(children: .contain)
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
