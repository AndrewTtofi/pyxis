// No long scrolling pages: card lists show 5 and then "Show more", tables page through 10 rows at a time
// (the web's list.* rules, web/components/ui). CC BY-SA 4.0.
import SwiftUI

/// The first `step` items, then "Show N more" / "Show fewer".
struct ShowMoreList<Item, ID: Hashable, Row: View>: View {
    @Environment(AppModel.self) private var app
    let items: [Item]
    let id: KeyPath<Item, ID>
    var step = 5
    /// Accessibility identifier for the button (UI tests).
    var name = "list"
    var spacing: CGFloat = 12
    @ViewBuilder let row: (Item) -> Row
    @State private var limit: Int?

    var body: some View {
        let shown = min(items.count, limit ?? step)
        VStack(alignment: .leading, spacing: spacing) {
            ForEach(items.prefix(shown), id: id) { row($0) }
            if items.count > step {
                HStack(spacing: 12) {
                    if shown < items.count {
                        Button(app.t("list.showMore", String(min(step, items.count - shown)))) {
                            withAnimation { limit = shown + step }
                        }
                        .accessibilityIdentifier("\(name).showMore")
                    } else {
                        Button(app.t("list.showLess")) { withAnimation { limit = step } }
                            .accessibilityIdentifier("\(name).showLess")
                    }
                    Spacer(minLength: 8)
                    Text(app.t("list.showing", String(shown), String(items.count)))
                        .font(.footnote)
                        .foregroundStyle(Color.mutedInk)
                        .monospacedDigit()
                }
                .buttonStyle(SecondaryButtonStyle())
            }
        }
    }
}

extension ShowMoreList where Item: Identifiable, ID == Item.ID {
    init(_ items: [Item], step: Int = 5, name: String = "list", spacing: CGFloat = 12,
         @ViewBuilder row: @escaping (Item) -> Row) {
        self.init(items: items, id: \.id, step: step, name: name, spacing: spacing, row: row)
    }
}

/// A table split into pages: rows of one page, then "1–10 of 78" with previous / next.
struct PagedList<Item, ID: Hashable, Row: View>: View {
    @Environment(AppModel.self) private var app
    let items: [Item]
    let id: KeyPath<Item, ID>
    var pageSize = 10
    var name = "pager"
    @ViewBuilder let row: (Item) -> Row
    @State private var page = 0

    var body: some View {
        let pages = max(1, Int((Double(items.count) / Double(pageSize)).rounded(.up)))
        let current = min(page, pages - 1)
        let from = current * pageSize
        let to = min(items.count, from + pageSize)
        VStack(spacing: 0) {
            ForEach(from..<to, id: \.self) { i in
                if i > from { Divider().padding(.leading, 14) }
                row(items[i])
            }
            if items.count > pageSize {
                Divider()
                HStack(spacing: 8) {
                    Button { withAnimation { page = current - 1 } } label: {
                        Image(systemName: "chevron.left").frame(width: Metrics.minTap, height: Metrics.minTap)
                    }
                    .disabled(current == 0)
                    .accessibilityLabel(app.t("list.prev"))
                    .accessibilityIdentifier("\(name).prev")
                    Spacer()
                    Text(app.t("list.range", String(from + 1), String(to), String(items.count)))
                        .font(.footnote.weight(.medium))
                        .monospacedDigit()
                        .foregroundStyle(Color.mutedInk)
                        .accessibilityIdentifier("\(name).range")
                    Spacer()
                    Button { withAnimation { page = current + 1 } } label: {
                        Image(systemName: "chevron.right").frame(width: Metrics.minTap, height: Metrics.minTap)
                    }
                    .disabled(current >= pages - 1)
                    .accessibilityLabel(app.t("list.next"))
                    .accessibilityIdentifier("\(name).next")
                }
                .font(.body.weight(.semibold))
                .foregroundStyle(Color.verdigrisDeep)
                .padding(.horizontal, 6)
            }
        }
        .background(Color.white, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
        .onChange(of: items.count) { page = 0 }
    }
}

extension PagedList where Item: Identifiable, ID == Item.ID {
    init(_ items: [Item], pageSize: Int = 10, name: String = "pager", @ViewBuilder row: @escaping (Item) -> Row) {
        self.init(items: items, id: \.id, pageSize: pageSize, name: name, row: row)
    }
}

nonisolated extension Fmt {
    /// "27 Nov, 16:33" from an API timestamp ("2026-11-27T16:33:30.210130Z").
    static func dateTime(_ iso: String, _ lang: Lang) -> String {
        let p = ISO8601DateFormatter()
        p.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        let plain = ISO8601DateFormatter()
        guard let d = p.date(from: iso) ?? plain.date(from: iso) ?? plain.date(from: iso + "Z") else { return iso }
        let f = DateFormatter()
        f.locale = lang.locale
        f.timeZone = TimeZone(identifier: "Asia/Nicosia")
        f.setLocalizedDateFormatFromTemplate("dMMMHHmm")
        return f.string(from: d)
    }
}

/// A screen-wide status line after an action (added / removed / failed).
struct StatusNote: View {
    let text: String
    var error = false
    var body: some View {
        Label(text, systemImage: error ? "exclamationmark.triangle.fill" : "checkmark.circle.fill")
            .font(.subheadline)
            .foregroundStyle(error ? Color.shortfall : Color.verdigrisDeep)
            .frame(maxWidth: .infinity, alignment: .leading)
            .accessibilityIdentifier(error ? "statusError" : "statusOK")
    }
}

nonisolated extension Fmt {
    /// A calendar day as the API wants it: "2027-01-15".
    static func iso(_ d: Date) -> String {
        let c = Calendar(identifier: .gregorian).dateComponents([.year, .month, .day], from: d)
        return String(format: "%04d-%02d-%02d", c.year ?? 2026, c.month ?? 1, c.day ?? 1)
    }

    /// "6500", "6.500,00", "6,500.50", "€ 120" → cents; nil when it isn't a positive amount.
    static func parseEuros(_ text: String) -> Int? {
        var s = text.filter { "0123456789.,".contains($0) }
        guard !s.isEmpty else { return nil }
        let lastSep = s.lastIndex { $0 == "." || $0 == "," }
        if let i = lastSep {
            let decimals = s.distance(from: s.index(after: i), to: s.endIndex)
            let seps = s.filter { $0 == "." || $0 == "," }.count
            if decimals <= 2 && !(seps == 1 && decimals == 0) && !(decimals == 3) {
                // The last separator is the decimal point; the others group thousands.
                let whole = s[..<i].filter(\.isNumber)
                let frac = s[s.index(after: i)...]
                s = whole + "." + frac
            } else {
                s = s.filter(\.isNumber)
            }
        }
        guard let v = Decimal(string: s, locale: Locale(identifier: "en_US_POSIX")), v > 0 else { return nil }
        var cents = v * 100
        var rounded = Decimal()
        NSDecimalRound(&rounded, &cents, 0, .plain)
        let n = NSDecimalNumber(decimal: rounded).intValue
        return n > 0 ? n : nil
    }
}
