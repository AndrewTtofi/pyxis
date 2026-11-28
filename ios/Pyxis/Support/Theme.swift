// Pyxis palette and shared styles, mirrored from web/app/globals.css. CC BY-SA 4.0.
import SwiftUI

extension Color {
    init(hex: UInt32, opacity: Double = 1) {
        self.init(
            .sRGB,
            red: Double((hex >> 16) & 0xFF) / 255,
            green: Double((hex >> 8) & 0xFF) / 255,
            blue: Double(hex & 0xFF) / 255,
            opacity: opacity
        )
    }

    /// A colour that switches to a darker shade when the user turns on Increase Contrast.
    init(hex: UInt32, highContrast: UInt32) {
        func ui(_ h: UInt32) -> UIColor {
            UIColor(red: CGFloat((h >> 16) & 0xFF) / 255, green: CGFloat((h >> 8) & 0xFF) / 255,
                    blue: CGFloat(h & 0xFF) / 255, alpha: 1)
        }
        self.init(uiColor: Self.contrastAware(ui(hex), ui(highContrast)))
    }

    /// SwiftUI resolves colours on its render thread, so the provider must not be main-actor isolated.
    nonisolated private static func contrastAware(_ normal: UIColor, _ high: UIColor) -> UIColor {
        UIColor { @Sendable traits in traits.accessibilityContrast == .high ? high : normal }
    }

    static let ink = Color(hex: 0x0B2A30)
    static let inkRaised = Color(hex: 0x163C43)
    static let limestone = Color(hex: 0xF2F4F3)
    static let limestoneDeep = Color(hex: 0xE4EAE8)
    static let verdigris = Color(hex: 0x2B8A7E, highContrast: 0x1B6A60)
    static let verdigrisDeep = Color(hex: 0x1B6A60)
    static let sea = Color(hex: 0x86D8C7)
    static let copper = Color(hex: 0xA95A26)
    static let copperLight = Color(hex: 0xE39B67)
    static let copperSoft = Color(hex: 0xF7E9DF)
    static let shortfall = Color(hex: 0xC93A3A)
    static let shortfallSoft = Color(hex: 0xFBE9E9)
    static let carob = Color(hex: 0xC98A1B)
    static let carobSoft = Color(hex: 0xFBF1DE)
    static let carobDeep = Color(hex: 0x7A520C)
    /// Secondary text; darker under Increase Contrast.
    static let mutedInk = Color(hex: 0x4B6166, highContrast: 0x2E4044)
    /// Card borders; much darker under Increase Contrast so cards keep their edges.
    static let hairline = Color(hex: 0xD5DEDC, highContrast: 0x7D8E8B)
    static let accentSoft = Color(hex: 0xE3F0EC)
    static let warnText = Color(hex: 0x8A5A00)
    static let baselineGrey = Color(hex: 0x7D93A8)
}

enum Metrics {
    /// The web's --radius (0.875rem).
    static let radius: CGFloat = 14
    static let radiusLarge: CGFloat = 20
    static let gutter: CGFloat = 16
    static let minTap: CGFloat = 44
}

struct CardBackground: ViewModifier {
    var padding: CGFloat = 16
    var fill: Color = .white
    var stroke: Color = .hairline
    var lineWidth: CGFloat = 1

    func body(content: Content) -> some View {
        content
            .padding(padding)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(fill, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
            .overlay(
                RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous)
                    .strokeBorder(stroke, lineWidth: lineWidth)
            )
    }
}

extension View {
    func pyxisCard(padding: CGFloat = 16, fill: Color = .white, stroke: Color = .hairline, lineWidth: CGFloat = 1) -> some View {
        modifier(CardBackground(padding: padding, fill: fill, stroke: stroke, lineWidth: lineWidth))
    }

    /// Ink navigation bar with light text, the app's chrome on every screen.
    func inkNavigationBar() -> some View {
        self
            .toolbarBackground(Color.ink, for: .navigationBar)
            .toolbarBackground(.visible, for: .navigationBar)
            .toolbarColorScheme(.dark, for: .navigationBar)
    }

    func screenBackground() -> some View {
        background(Color.limestone.ignoresSafeArea())
    }
}

/// Primary filled button (verdigris-deep, white text, 44pt+ high).
struct PrimaryButtonStyle: ButtonStyle {
    var fill: Color = .verdigrisDeep
    var text: Color = .white
    @Environment(\.isEnabled) private var isEnabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.body.weight(.semibold))
            .multilineTextAlignment(.center)
            .foregroundStyle(text)
            .padding(.horizontal, 18)
            .padding(.vertical, 12)
            .frame(minHeight: Metrics.minTap)
            .background(fill.opacity(isEnabled ? (configuration.isPressed ? 0.85 : 1) : 0.5),
                        in: RoundedRectangle(cornerRadius: 11, style: .continuous))
            .contentShape(Rectangle())
    }
}

/// Secondary outline button.
struct SecondaryButtonStyle: ButtonStyle {
    var tint: Color = .ink
    @Environment(\.isEnabled) private var isEnabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.body.weight(.medium))
            .multilineTextAlignment(.center)
            .foregroundStyle(tint.opacity(isEnabled ? 1 : 0.5))
            .padding(.horizontal, 16)
            .padding(.vertical, 11)
            .frame(minHeight: Metrics.minTap)
            .background(configuration.isPressed ? Color.limestoneDeep : Color.white,
                        in: RoundedRectangle(cornerRadius: 11, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 11, style: .continuous).strokeBorder(Color.hairline))
            .contentShape(Rectangle())
    }
}

/// Draws an absolute SVG path (M, L, C, Q, Z) from the 64 x 64 brand viewBox into `rect`.
nonisolated func brandSVGPath(_ d: String, in rect: CGRect) -> Path {
    let s = min(rect.width, rect.height) / 64
    let ox = rect.midX - 32 * s
    let oy = rect.midY - 32 * s
    var tokens: [String] = []
    var current = ""
    for ch in d {
        if ch.isLetter {
            if !current.isEmpty { tokens.append(current); current = "" }
            tokens.append(String(ch))
        } else if ch == " " || ch == "," {
            if !current.isEmpty { tokens.append(current); current = "" }
        } else {
            current.append(ch)
        }
    }
    if !current.isEmpty { tokens.append(current) }
    var path = Path()
    var i = 0
    var cmd = "M"
    func num() -> CGFloat { defer { i += 1 }; return CGFloat(Double(tokens[i]) ?? 0) }
    func pt() -> CGPoint { let x = num(); let y = num(); return CGPoint(x: ox + x * s, y: oy + y * s) }
    while i < tokens.count {
        if let c = tokens[i].first, c.isLetter { cmd = String(c); i += 1; if cmd == "Z" { path.closeSubpath(); continue } }
        switch cmd {
        case "M": path.move(to: pt()); cmd = "L"
        case "L": path.addLine(to: pt())
        case "C": let c1 = pt(); let c2 = pt(); path.addCurve(to: pt(), control1: c1, control2: c2)
        case "Q": let c1 = pt(); path.addQuadCurve(to: pt(), control: c1)
        default: i += 1
        }
    }
    return path
}

/// The ingot outline of mark E2: the real Uluburun oxhide copper ingot (Cypriot copper, c. 1300 BC) at its
/// true proportions (same path as web/components/brand/logo.tsx; sources in docs/brand/logo-sources.md).
nonisolated struct IngotShape: Shape {
    static let d = "M32 20.38 C44.6 20.38 54.4 18.98 57.9 16.74 Q60.14 15.9 59.58 18.28 C54.4 21.36 52.44 26.4 52.44 32 C52.44 37.6 54.4 42.64 59.58 45.72 Q60.14 48.1 57.9 47.26 C54.4 45.02 44.6 43.62 32 43.62 C19.4 43.62 9.6 45.02 6.1 47.26 Q3.86 48.1 4.42 45.72 C9.6 42.64 11.56 37.6 11.56 32 C11.56 26.4 9.6 21.36 4.42 18.28 Q3.86 15.9 6.1 16.74 C9.6 18.98 19.4 20.38 32 20.38Z"
    func path(in rect: CGRect) -> Path { brandSVGPath(Self.d, in: rect) }
}

/// The compass rose of the Catalan Atlas (1375), cut through the ingot. `diagonals` adds the fine points
/// (only at 28 pt and up).
nonisolated struct CompassRoseShape: Shape {
    var diagonals = true
    static let rose = "M32 22 L33.8 30.2 L40.4 32 L33.8 33.8 L32 40 L30.2 33.8 L23.6 32 L30.2 30.2Z"
    static let diag = "M32 32 L32 29.88 L36.53 27.47 L34.12 32Z M32 32 L34.12 32 L36.53 36.53 L32 34.12Z M32 32 L32 34.12 L27.47 36.53 L29.88 32Z M32 32 L29.88 32 L27.47 27.47 L32 29.88Z"
    func path(in rect: CGRect) -> Path { brandSVGPath(diagonals ? "\(Self.rose) \(Self.diag)" : Self.rose, in: rect) }
}

/// The Pyxis mark (E2, "Ingot compass"): the copper ingot with a compass rose cut out of it.
struct IngotMark: View {
    var color: Color = .copperLight
    var body: some View {
        GeometryReader { g in
            let side = min(g.size.width, g.size.height)
            ZStack {
                IngotShape().fill(color)
                IngotShape().stroke(color, style: StrokeStyle(lineWidth: max(1, side * 2.4 / 64), lineJoin: .round))
                CompassRoseShape(diagonals: side >= 28).fill(Color.black).blendMode(.destinationOut)
            }
            .compositingGroup()
            .frame(width: g.size.width, height: g.size.height)
        }
        .accessibilityHidden(true)
    }
}

/// Mark + wordmark for the navigation bar.
struct PyxisWordmark: View {
    var body: some View {
        HStack(spacing: 8) {
            IngotMark().frame(width: 24, height: 24)
            Text(verbatim: "Pyxis")
                .font(.title3.weight(.semibold))
                .foregroundStyle(.white)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: "Pyxis"))
        .accessibilityAddTraits(.isHeader)
    }
}

/// Section header used across screens.
struct SectionHeader: View {
    let title: String
    var subtitle: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title)
                .font(.title2.weight(.bold))
                .foregroundStyle(Color.ink)
                .accessibilityAddTraits(.isHeader)
            if let subtitle {
                Text(subtitle)
                    .font(.subheadline)
                    .foregroundStyle(Color.mutedInk)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// A small pill label (for a status, prefer `StatusPill`: icon + colour + word).
struct Pill: View {
    let text: String
    var fill: Color = .accentSoft
    var foreground: Color = .verdigrisDeep

    var body: some View {
        Text(text)
            .font(.footnote.weight(.semibold))
            .foregroundStyle(foreground)
            .padding(.horizontal, 8)
            .padding(.vertical, 3)
            .background(fill, in: Capsule())
    }
}
