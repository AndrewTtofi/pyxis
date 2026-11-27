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

/// The ingot outline: a Bronze Age oxhide copper ingot (same path as web/components/brand/logo.tsx).
nonisolated struct IngotShape: Shape {
    func path(in rect: CGRect) -> Path {
        // SVG viewBox 0 0 64 64: M7 14 Q32 23 57 14 Q50 32 57 50 Q32 41 7 50 Q14 32 7 14Z
        let s = min(rect.width, rect.height) / 64
        let ox = rect.midX - 32 * s
        let oy = rect.midY - 32 * s
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: ox + x * s, y: oy + y * s) }
        var path = Path()
        path.move(to: p(7, 14))
        path.addQuadCurve(to: p(57, 14), control: p(32, 23))
        path.addQuadCurve(to: p(57, 50), control: p(50, 32))
        path.addQuadCurve(to: p(7, 50), control: p(32, 41))
        path.addQuadCurve(to: p(7, 14), control: p(14, 32))
        path.closeSubpath()
        return path
    }
}

/// β, α, γ Pyxidis as three four-point stars in a rising line, cut out of the ingot (docs/brand/logo-d-constellation.svg).
nonisolated struct PyxisStarsShape: Shape {
    // Each star: centre, outer radius (vertical/horizontal tips) and inner offset, in the 64 x 64 SVG space.
    private static let stars: [[(CGFloat, CGFloat)]] = [
        [(19.50, 33.30), (20.82, 37.18), (24.70, 38.50), (20.82, 39.82), (19.50, 43.70), (18.18, 39.82), (14.30, 38.50), (18.18, 37.18)],
        [(32.00, 23.60), (33.88, 29.12), (39.40, 31.00), (33.88, 32.88), (32.00, 38.40), (30.12, 32.88), (24.60, 31.00), (30.12, 29.12)],
        [(44.50, 18.50), (45.77, 22.23), (49.50, 23.50), (45.77, 24.77), (44.50, 28.50), (43.23, 24.77), (39.50, 23.50), (43.23, 22.23)],
    ]

    func path(in rect: CGRect) -> Path {
        let s = min(rect.width, rect.height) / 64
        let ox = rect.midX - 32 * s
        let oy = rect.midY - 32 * s
        var path = Path()
        for star in Self.stars {
            path.move(to: CGPoint(x: ox + star[0].0 * s, y: oy + star[0].1 * s))
            for pt in star.dropFirst() { path.addLine(to: CGPoint(x: ox + pt.0 * s, y: oy + pt.1 * s)) }
            path.closeSubpath()
        }
        return path
    }
}

/// The Pyxis mark (D1, "Ingot + needle"): the copper ingot with three stars cut out. Under 28 pt the stars
/// would be specks, so it draws the plain ingot.
struct IngotMark: View {
    var color: Color = .copperLight
    var body: some View {
        GeometryReader { g in
            let side = min(g.size.width, g.size.height)
            ZStack {
                IngotShape().fill(color)
                IngotShape().stroke(color, style: StrokeStyle(lineWidth: max(1.5, side * 5 / 64), lineJoin: .round))
                if side >= 28 {
                    PyxisStarsShape().fill(Color.black).blendMode(.destinationOut)
                }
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
