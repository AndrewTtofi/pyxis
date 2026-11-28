// One decision per card, the same everywhere: who suggests it, what it is, what it's worth, one main button
// and "Not now", the rest behind "Details". Every action that changes something asks "Do this now?" with
// "Yes, do it" / "Go back". Status is always an SF Symbol + colour + a word (never colour alone).
// CC BY-SA 4.0.
import SwiftUI

/// Who is behind a suggestion.
enum DecisionSource: String {
    case pyxis, boc, jinius, jcc

    init(partner: String) { self = DecisionSource(rawValue: partner) ?? .pyxis }

    var icon: String {
        switch self {
        case .pyxis: "sparkles"
        case .boc: "building.columns"
        case .jinius: "storefront"
        case .jcc: "creditcard"
        }
    }

    var tint: Color {
        switch self {
        case .pyxis, .boc: .verdigrisDeep
        case .jinius: .carobDeep
        case .jcc: .ink
        }
    }
}

/// A status: symbol + colour + word.
enum StatusTone {
    case good, warn, bad, waiting, info

    var icon: String {
        switch self {
        case .good: "checkmark.circle.fill"
        case .warn: "exclamationmark.triangle.fill"
        case .bad: "xmark.octagon.fill"
        case .waiting: "clock.fill"
        case .info: "info.circle.fill"
        }
    }

    var fill: Color {
        switch self {
        case .good: .accentSoft
        case .warn: .carobSoft
        case .bad: .shortfallSoft
        case .waiting: .limestoneDeep
        case .info: .limestoneDeep
        }
    }

    var text: Color {
        switch self {
        case .good: .verdigrisDeep
        case .warn: .warnText
        case .bad: .shortfall
        case .waiting, .info: .ink
        }
    }
}

/// A status pill: icon + word, readable by VoiceOver as "Status: …".
struct StatusPill: View {
    @Environment(AppModel.self) private var app
    let text: String
    var tone: StatusTone = .info

    var body: some View {
        Label {
            Text(text).fixedSize(horizontal: false, vertical: true)
        } icon: {
            Image(systemName: tone.icon).accessibilityHidden(true)
        }
        .font(.footnote.weight(.semibold))
        .foregroundStyle(tone.text)
        .padding(.horizontal, 10)
        .padding(.vertical, 5)
        .background(tone.fill, in: Capsule())
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(app.t("a11y.status", text))
    }
}

/// "Details" with a full-height (44 pt) tap target.
struct DetailsDisclosure<Content: View>: View {
    @Environment(AppModel.self) private var app
    var title: String?
    var identifier: String?
    /// Opened from outside (e.g. a link to `/cashflow#whatifs` opens "Test a scenario").
    var isOpen: Binding<Bool>?
    @ViewBuilder let content: () -> Content
    @State private var open = false

    var body: some View {
        DisclosureGroup(isExpanded: isOpen ?? $open) {
            content()
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.top, 4)
        } label: {
            Text(title ?? app.t("decision.details"))
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(Color.verdigrisDeep)
                .frame(maxWidth: .infinity, minHeight: Metrics.minTap, alignment: .leading)
                .contentShape(Rectangle())
                // On the label only: on the whole group it would replace the identifiers of the buttons inside.
                .accessibilityIdentifier(identifier ?? "details")
        }
        .tint(.verdigrisDeep)
    }
}

/// Two buttons side by side, stacked when they don't fit (large text, Greek).
struct ButtonPair<Primary: View, Secondary: View>: View {
    @ViewBuilder let primary: () -> Primary
    @ViewBuilder let secondary: () -> Secondary

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 10) { primary(); secondary() }
            VStack(alignment: .leading, spacing: 10) {
                primary().frame(maxWidth: .infinity)
                secondary().frame(maxWidth: .infinity)
            }
        }
    }
}

/// The decision card: source, title, benefit, optional status, one main button + "Not now", details.
struct DecisionCard<Extra: View, Details: View>: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dynamicTypeSize) private var typeSize
    private var stacked: Bool { typeSize.isAccessibilitySize }
    let source: DecisionSource
    var sourceLabel: String?
    let title: String
    var benefit: String?
    var status: (String, StatusTone)?
    var primary: String?
    var primaryIcon: String?
    var primaryID: String?
    var primaryHint: String?
    var busy = false
    var disabled = false
    var notNowID: String?
    var emphasis = false
    var titleID: String?
    var onPrimary: () -> Void = {}
    var onNotNow: (() -> Void)?
    @ViewBuilder var extra: () -> Extra
    @ViewBuilder var details: () -> Details

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Label(sourceLabel ?? app.t("decision.source.\(source.rawValue)"), systemImage: source.icon)
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(source.tint)
                Spacer(minLength: 4)
            }
            if let status { StatusPill(text: status.0, tone: status.1) }
            Text(title)
                .font(emphasis ? .title2.weight(.bold) : .title3.weight(.bold))
                .foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isHeader)
                .accessibilityIdentifier(titleID ?? "decisionTitle")
            if let benefit, !benefit.isEmpty {
                Text(benefit)
                    .font(.body.weight(.semibold))
                    .foregroundStyle(Color.verdigrisDeep)
                    .fixedSize(horizontal: false, vertical: true)
            }
            extra()
            if let primary {
                ButtonPair {
                    Button(action: onPrimary) {
                        HStack(spacing: 8) {
                            if busy { ProgressView().tint(.white) }
                            if let primaryIcon, !busy { Image(systemName: primaryIcon).accessibilityHidden(true) }
                            Text(busy ? app.t("plan.working") : primary)
                        }
                        .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(PrimaryButtonStyle())
                    .disabled(busy || disabled)
                    .accessibilityIdentifier(primaryID ?? "decisionPrimary")
                    .accessibilityHint(primaryHint ?? "")
                } secondary: {
                    if let onNotNow {
                        Button(action: onNotNow) { Text(app.t("decision.notNow")).frame(maxWidth: .infinity) }
                            .fixedSize(horizontal: !stacked, vertical: false)
                            .buttonStyle(SecondaryButtonStyle(tint: .ink))
                            .disabled(busy)
                            .accessibilityLabel(app.t("moves.notNowLabel", title))
                            .accessibilityIdentifier(notNowID ?? "decisionNotNow")
                    }
                }
            }
            details()
        }
        .pyxisCard(padding: 16, stroke: emphasis ? .verdigris : .hairline, lineWidth: emphasis ? 2 : 1)
        .accessibilityElement(children: .contain)
    }
}

extension DecisionCard where Extra == EmptyView {
    init(source: DecisionSource, sourceLabel: String? = nil, title: String, benefit: String? = nil,
         status: (String, StatusTone)? = nil, primary: String? = nil, primaryIcon: String? = nil,
         primaryID: String? = nil, primaryHint: String? = nil, busy: Bool = false, disabled: Bool = false,
         notNowID: String? = nil, emphasis: Bool = false, titleID: String? = nil,
         onPrimary: @escaping () -> Void = {}, onNotNow: (() -> Void)? = nil,
         @ViewBuilder details: @escaping () -> Details) {
        self.init(source: source, sourceLabel: sourceLabel, title: title, benefit: benefit, status: status,
                  primary: primary, primaryIcon: primaryIcon, primaryID: primaryID, primaryHint: primaryHint,
                  busy: busy, disabled: disabled, notNowID: notNowID, emphasis: emphasis, titleID: titleID,
                  onPrimary: onPrimary, onNotNow: onNotNow, extra: { EmptyView() }, details: details)
    }
}

extension View {
    /// "Do this now?" with the details, "Yes, do it" and "Go back" (the same dialog for every decision).
    func confirmDecision(isPresented: Binding<Bool>, message: String, yesID: String = "confirmYes",
                         yes: String? = nil, action: @escaping () -> Void) -> some View {
        modifier(ConfirmDecision(isPresented: isPresented, message: message, yesID: yesID, yes: yes, action: action))
    }

    /// The same dialog bound to an optional item (the decision being confirmed).
    func confirmDecision<T>(item: Binding<T?>, yesID: String = "confirmYes", message: @escaping (T) -> String,
                            action: @escaping (T) -> Void) -> some View {
        let shown = Binding<Bool>(get: { item.wrappedValue != nil }, set: { if !$0 { item.wrappedValue = nil } })
        let current = item.wrappedValue
        return modifier(ConfirmDecision(isPresented: shown, message: current.map(message) ?? "", yesID: yesID, yes: nil) {
            if let current { action(current) }
        })
    }
}

private struct ConfirmDecision: ViewModifier {
    @Environment(AppModel.self) private var app
    @Binding var isPresented: Bool
    let message: String
    let yesID: String
    let yes: String?
    let action: () -> Void

    func body(content: Content) -> some View {
        content.alert(app.t("decision.confirm.title"), isPresented: $isPresented) {
            Button(yes ?? app.t("decision.yes"), action: action)
                .accessibilityIdentifier(yesID)
            Button(app.t("decision.back"), role: .cancel) {}
                .accessibilityIdentifier("confirmBack")
        } message: {
            Text(message)
        }
    }
}
