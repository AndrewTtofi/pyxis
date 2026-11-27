// Money and date formatting. Money is integer cents in EUR everywhere; format only at the edge.
// Mirrors web/lib/format.ts (locales en-CY / el-CY): €8,897 / 8.897 €. CC BY-SA 4.0.
import Foundation

nonisolated enum Lang: String, CaseIterable, Codable, Sendable {
    case en, el

    var localeIdentifier: String { self == .el ? "el-CY" : "en-CY" }
    var locale: Locale { Locale(identifier: localeIdentifier) }
    /// Speech recognition / synthesis voice.
    var speechIdentifier: String { self == .el ? "el-GR" : "en-GB" }

    static var device: Lang {
        let first = Locale.preferredLanguages.first?.lowercased() ?? "en"
        return first.hasPrefix("el") ? .el : .en
    }
}

nonisolated enum Fmt {
    /// `cents` → "€8,897" (en) / "8.897 €" (el). `sign` shows "+" for positive amounts; `precise` keeps cents.
    static func money(_ cents: Int, _ lang: Lang, sign: Bool = false, precise: Bool = false) -> String {
        let f = NumberFormatter()
        f.numberStyle = .currency
        f.currencyCode = "EUR"
        f.locale = lang.locale
        f.minimumFractionDigits = precise ? 2 : 0
        f.maximumFractionDigits = precise ? 2 : 0
        f.roundingMode = .halfUp
        let value = Decimal(cents) / 100
        var text = f.string(from: value as NSDecimalNumber) ?? "€\(cents / 100)"
        if sign, cents > 0 {
            text = "+" + text
        }
        return text
    }

    /// Plain number with the locale's grouping ("1,234" / "1.234").
    static func number(_ value: Double, _ lang: Lang, fraction: Int = 0) -> String {
        let f = NumberFormatter()
        f.numberStyle = .decimal
        f.locale = lang.locale
        f.minimumFractionDigits = 0
        f.maximumFractionDigits = fraction
        return f.string(from: NSNumber(value: value)) ?? String(value)
    }

    /// Parses "2027-02-12" (or a full ISO timestamp) as a calendar day at noon, local time.
    static func day(_ iso: String) -> Date? {
        let s = String(iso.prefix(10))
        let parts = s.split(separator: "-").compactMap { Int($0) }
        guard parts.count == 3 else { return nil }
        var c = DateComponents()
        c.year = parts[0]; c.month = parts[1]; c.day = parts[2]; c.hour = 12
        return Calendar(identifier: .gregorian).date(from: c)
    }

    enum DateStyle { case short, long, dayMonth, month, monthYear, monthShort }

    /// short: "12 Feb" · long: "12 February 2027" · dayMonth: "12 February" / "12 Φεβρουαρίου" · month: "February".
    static func date(_ iso: String, _ lang: Lang, _ style: DateStyle = .short) -> String {
        guard let d = day(iso) else { return iso }
        return date(d, lang, style)
    }

    static func date(_ d: Date, _ lang: Lang, _ style: DateStyle = .short) -> String {
        let f = DateFormatter()
        f.locale = lang.locale
        f.calendar = Calendar(identifier: .gregorian)
        switch style {
        case .short: f.setLocalizedDateFormatFromTemplate("dMMM")
        case .long: f.setLocalizedDateFormatFromTemplate("dMMMMy")
        case .dayMonth: f.setLocalizedDateFormatFromTemplate("dMMMM")
        case .month: f.dateFormat = "LLLL"
        case .monthYear: f.setLocalizedDateFormatFromTemplate("MMMMy")
        case .monthShort: f.dateFormat = "LLL"
        }
        let text = f.string(from: d)
        // Standalone month names come lower-case in Greek; capitalise them like the web does.
        if style == .month || style == .monthShort || style == .monthYear {
            return text.prefix(1).uppercased() + text.dropFirst()
        }
        return text
    }

    /// "2026-11" → "November 2026".
    static func monthLabel(_ ym: String, _ lang: Lang, short: Bool = false) -> String {
        date(ym + "-15", lang, short ? .monthShort : .monthYear)
    }
}
