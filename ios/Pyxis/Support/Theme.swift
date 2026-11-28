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
    static let copperDeep = Color(hex: 0x8C4A1E)
    /// The mark only (logo F1): the coin on sea-ink, and the coin's rim on light.
    static let copperBright = Color(hex: 0xC0692D)
    static let copperShade = Color(hex: 0x763B16)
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

/// Draws an absolute SVG path (M, L, C, Q, Z) from a `width` x 64 brand viewBox (64 x 64 for the marks,
/// 93.08 x 64 for the wordmark), scaled to fit and centred in `rect`.
nonisolated func brandSVGPath(_ d: String, in rect: CGRect, width: CGFloat = 64) -> Path {
    let s = min(rect.width / width, rect.height / 64)
    let ox = rect.midX - width / 2 * s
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

/// Logo F1 · Copper compass (chosen 28 Nov 2026): a copper coin that is a compass, its needle on bearing 016.5°
/// (β→γ Pyxidis). Paths from docs/brand/logo-v3/brief.md §7, the same as web/components/brand/logo-v3.tsx.
/// The rim's inner circle is wound against the outer one, so the default non-zero fill cuts it out.
nonisolated enum BrandPaths {
    static let coin = "M32 3 C48.02 3 61 15.98 61 32 C61 48.02 48.02 61 32 61 C15.98 61 3 48.02 3 32 C3 15.98 15.98 3 32 3Z"
    static let rim = "M32 5 C46.91 5 59 17.09 59 32 C59 46.91 46.91 59 32 59 C17.09 59 5 46.91 5 32 C5 17.09 17.09 5 32 5Z M32 5.9 C17.59 5.9 5.9 17.59 5.9 32 C5.9 46.41 17.59 58.1 32 58.1 C46.41 58.1 58.1 46.41 58.1 32 C58.1 17.59 46.41 5.9 32 5.9Z"
    static let north = "M38.82 8.99 L40.63 34.56 L23.37 29.44Z"
    static let south = "M25.18 55.01 L23.37 29.44 L40.63 34.56Z"
    static let pivot = "M32 30 C33.1 30 34 30.9 34 32 C34 33.1 33.1 34 32 34 C30.9 34 30 33.1 30 32 C30 30.9 30.9 30 32 30Z"
    /// "Pyxis", outlined (Commissioner 600, FLAR 100; SIL OFL 1.1), in its own 93.08 x 64 box, baseline 45.5.
    static let wordWidth: CGFloat = 93.08
    static let word = "M2.63 45.5 Q2.85 43.29 2.94 41.24 Q3.04 39.18 3.04 36.66 L3.04 27.52 Q3.04 24.95 2.94 22.84 Q2.85 20.73 2.63 18.5 Q4.54 18.5 7.27 18.42 Q10 18.34 13.43 18.34 Q16.64 18.34 18.79 19.19 Q20.93 20.05 22.01 21.9 Q23.09 23.75 23.09 26.75 Q23.09 29.35 22.14 31.36 Q21.2 33.38 19.08 34.53 Q16.95 35.68 13.38 35.68 Q12.46 35.68 11.38 35.66 Q10.31 35.64 9.3 35.62 Q8.29 35.6 7.57 35.6 L7.57 31.4 L12.22 31.4 Q14.14 31.4 15.34 30.93 Q16.55 30.45 17.13 29.44 Q17.7 28.43 17.7 26.81 Q17.7 25.49 17.28 24.69 Q16.86 23.88 16.18 23.47 Q15.51 23.05 14.69 22.89 Q13.87 22.74 13.07 22.74 L5.7 22.74 L8.67 19.32 Q8.43 21.55 8.34 23.66 Q8.26 25.77 8.26 28.34 L8.26 36.66 Q8.26 39.18 8.34 41.24 Q8.43 43.29 8.67 45.5 Z M27.74 52.92 Q28.81 51.01 29.69 49.04 Q30.56 47.07 31.33 45.17 L31.12 46.14 Q30.59 44.2 29.91 42.22 Q29.23 40.24 28.53 38.35 L27.31 34.93 Q26.6 32.91 25.79 30.78 Q24.98 28.65 24.08 26.64 L29.74 26.49 Q30.24 28.67 30.8 30.76 Q31.36 32.84 31.98 35.02 L33.52 40.44 L33.94 40.44 L35.63 35.02 Q36.3 32.9 36.89 30.82 Q37.49 28.75 37.96 26.64 L43.55 26.64 Q42.88 28.17 42.29 29.59 Q41.71 31 41.04 32.7 Q40.36 34.4 39.45 36.77 L37.38 42.07 Q35.98 45.67 35.05 48.2 Q34.11 50.73 33.49 52.77 Z M44.62 45.5 Q45.54 44.2 46.2 43.24 Q46.85 42.27 47.4 41.41 Q47.94 40.55 48.54 39.57 L51.16 35.23 L51.18 36.36 L48.57 32.3 Q47.96 31.35 47.39 30.51 Q46.82 29.67 46.16 28.75 Q45.5 27.82 44.6 26.64 L50.54 26.49 Q51.09 27.68 51.6 28.68 Q52.11 29.68 52.73 30.8 L54.31 33.58 L54.68 33.58 L56.23 30.81 Q56.83 29.7 57.3 28.76 Q57.78 27.81 58.29 26.64 L64.22 26.64 Q63.3 27.87 62.67 28.76 Q62.03 29.64 61.49 30.44 Q60.94 31.23 60.3 32.2 L57.6 36.28 L57.35 35.2 L60.37 39.63 Q61.31 41.01 62.27 42.31 Q63.22 43.62 64.69 45.5 L58.41 45.5 Q57.89 44.42 57.39 43.5 Q56.9 42.58 56.25 41.48 L54.48 38.43 L54.14 38.43 L52.55 41.33 Q51.93 42.48 51.47 43.4 Q51.01 44.33 50.52 45.5 Z M67.69 45.5 Q67.88 43.45 67.98 41.53 Q68.07 39.62 68.07 37.28 L68.07 35.39 Q68.07 33.58 68.02 32.11 Q67.97 30.64 67.87 29.32 Q67.77 28 67.64 26.64 L73.32 26.5 Q73.18 27.87 73.08 29.21 Q72.99 30.56 72.94 32.05 Q72.88 33.54 72.88 35.39 L72.88 37.28 Q72.88 39.62 72.98 41.53 Q73.07 43.45 73.28 45.5 Z M84.19 45.97 Q82.69 45.97 81.43 45.74 Q80.17 45.52 79.15 45.23 Q78.13 44.94 77.35 44.74 L77.67 40.31 Q78.71 40.82 79.8 41.21 Q80.9 41.6 81.95 41.83 Q83 42.06 83.86 42.06 Q84.67 42.02 85.36 41.88 Q86.04 41.73 86.45 41.32 Q86.87 40.9 86.87 40.05 Q86.87 39.46 86.46 39.08 Q86.06 38.7 85.13 38.38 Q84.2 38.06 82.6 37.64 Q80.98 37.22 79.82 36.57 Q78.66 35.93 78.04 34.87 Q77.41 33.8 77.41 32.11 Q77.41 29.28 79.23 27.72 Q81.05 26.16 84.06 26.16 Q85.16 26.16 86.4 26.37 Q87.64 26.58 88.76 26.85 Q89.88 27.13 90.62 27.35 L90.31 31.74 Q89.15 31.17 88.11 30.81 Q87.07 30.45 86.27 30.28 Q85.46 30.1 84.98 30.1 Q84.36 30.14 83.75 30.32 Q83.15 30.5 82.75 30.9 Q82.35 31.29 82.35 31.97 Q82.35 32.52 82.62 32.92 Q82.88 33.32 83.63 33.67 Q84.38 34.02 85.82 34.41 Q87.8 34.97 89.12 35.58 Q90.44 36.19 91.1 37.18 Q91.76 38.17 91.76 39.88 Q91.76 41.69 90.98 43.06 Q90.2 44.43 88.53 45.2 Q86.86 45.97 84.19 45.97Z"
    /// The dot of the i: a small copper needle on the same bearing.
    static let wordNeedle = "M71.64 16.73 L73.05 21.52 L69.26 24.77 L67.85 19.98Z"
}

/// One brand path as a `Shape` (`width` is the path's viewBox width; the height is always 64).
nonisolated struct BrandShape: Shape {
    let d: String
    var width: CGFloat = 64
    func path(in rect: CGRect) -> Path { brandSVGPath(d, in: rect, width: width) }
}

/// Which surface the mark sits on: `.dark` on sea-ink (the nav bar, the launch screen), `.light` on white or limestone.
enum BrandTone { case light, dark }

/// The Pyxis mark (F1, "Copper compass"): a copper coin with a white north and sea-ink south needle. On sea-ink
/// the coin is copper-bright (3.8:1 on ink); rim and pivot only from 28 pt.
struct IngotMark: View {
    var tone: BrandTone = .dark
    var body: some View {
        GeometryReader { g in
            let detail = min(g.size.width, g.size.height) >= 28
            let coin: Color = tone == .dark ? .copperBright : .copper
            ZStack {
                BrandShape(d: BrandPaths.coin).fill(coin)
                if detail { BrandShape(d: BrandPaths.rim).fill(tone == .dark ? Color.copperDeep : Color.copperShade) }
                BrandShape(d: BrandPaths.north).fill(Color.white)
                BrandShape(d: BrandPaths.south).fill(Color.ink)
                if detail { BrandShape(d: BrandPaths.pivot).fill(coin) }
            }
            .frame(width: g.size.width, height: g.size.height)
        }
        .accessibilityHidden(true)
    }
}

/// The outlined wordmark; give it the mark's height and the two line up (cap height 0.42 of the mark).
struct PyxisWordmarkText: View {
    var tone: BrandTone = .dark
    var height: CGFloat
    var body: some View {
        ZStack {
            BrandShape(d: BrandPaths.word, width: BrandPaths.wordWidth).fill(tone == .dark ? Color.white : Color.ink)
            BrandShape(d: BrandPaths.wordNeedle, width: BrandPaths.wordWidth).fill(tone == .dark ? Color.copperLight : Color.copper)
        }
        .frame(width: height * BrandPaths.wordWidth / 64, height: height)
        .accessibilityHidden(true)
    }
}

/// Mark + wordmark for the navigation bar (the brief's horizontal lockup: gap 13/64 of the mark).
struct PyxisWordmark: View {
    var tone: BrandTone = .dark
    var size: CGFloat = 28
    var body: some View {
        HStack(spacing: size * 13 / 64) {
            IngotMark(tone: tone).frame(width: size, height: size)
            PyxisWordmarkText(tone: tone, height: size)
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
