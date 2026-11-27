// In-app language switch over the String Catalog (Localizable.xcstrings).
// The catalog compiles to en.lproj / el.lproj; we read the chosen language's bundle directly so the
// app can switch language without restarting. Placeholders are printf style (%@, %1$@). CC BY-SA 4.0.
import Foundation

nonisolated struct Strings: Sendable {
    let lang: Lang
    private let bundle: Bundle

    init(_ lang: Lang, base: Bundle = .main) {
        self.lang = lang
        if let path = base.path(forResource: lang.rawValue, ofType: "lproj"), let b = Bundle(path: path) {
            bundle = b
        } else {
            bundle = base
        }
    }

    func callAsFunction(_ key: String, _ args: CVarArg...) -> String {
        let raw = bundle.localizedString(forKey: key, value: nil, table: "Localizable")
        guard !args.isEmpty else { return raw }
        return String(format: raw, locale: lang.locale, arguments: args)
    }

    /// Picks the Greek twin of an API field when the app is in Greek.
    func pick(_ en: String, _ el: String?) -> String {
        if lang == .el, let el, !el.isEmpty { return el }
        return en
    }
}
