// Page tabs and the Home greeting, shared by the long screens (Home, Cash flow, Jinius, Smart Nicosia).
// Tabs keep a page to about one screen: one section at a time, like the web's PageTabs
// (web/components/ui/page-tabs.tsx). Big buttons (44 pt and up) that wrap into rows when the labels don't
// fit (Greek, large text) instead of a squeezed segmented control. CC BY-SA 4.0.
import SwiftUI

struct TabItem: Identifiable, Equatable {
    let id: String
    let title: String
    /// A small count next to the label (decisions waiting, new opportunities); hidden when nil or 0.
    var count: Int?
}

struct PageTabs: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dynamicTypeSize) private var typeSize
    /// Read by VoiceOver for the whole group ("Smart Nicosia sections").
    let label: String
    let items: [TabItem]
    @Binding var selection: String
    /// Accessibility identifier prefix: "\(name).\(item.id)".
    var name = "tab"

    var body: some View {
        Group {
            if typeSize.isAccessibilitySize {
                // At the largest text sizes stacked buttons would fill the screen: one menu shows the open tab.
                menu
            } else if items.count <= 3 {
                // Three tabs always share one row; a long label wraps onto a second line.
                HStack(alignment: .top, spacing: 6) { ForEach(items) { button($0) } }
                    .fixedSize(horizontal: false, vertical: true)
            } else {
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: 6) { ForEach(items) { button($0) } }
                    rows(items.count <= 4 ? 2 : 3)
                    rows(2)
                    VStack(spacing: 8) { ForEach(items) { button($0) } }
                }
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityLabel(label)
        .accessibilityIdentifier("\(name).tabs")
    }

    private var menu: some View {
        let current = items.first { $0.id == selection } ?? items.first
        return Menu {
            Picker(label, selection: $selection) {
                ForEach(items) { item in
                    Text(caption(item)).tag(item.id)
                }
            }
        } label: {
            HStack(spacing: 8) {
                Text(current.map(caption) ?? "")
                    .font(.body.weight(.semibold))
                    .multilineTextAlignment(.leading)
                    .fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 4)
                Image(systemName: "chevron.up.chevron.down").accessibilityHidden(true)
            }
            .foregroundStyle(Color.white)
            .padding(.horizontal, 12)
            .padding(.vertical, 8)
            .frame(maxWidth: .infinity, minHeight: Metrics.minTap)
            .background(Color.ink, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
        }
        .accessibilityLabel(label)
        .accessibilityValue(current.map(caption) ?? "")
        .accessibilityIdentifier("\(name).menu")
    }

    private func caption(_ item: TabItem) -> String {
        if let n = item.count, n > 0 { return "\(item.title) (\(Fmt.number(Double(n), app.lang)))" }
        return item.title
    }

    private func rows(_ perRow: Int) -> some View {
        let chunks = stride(from: 0, to: items.count, by: perRow).map { Array(items[$0..<min($0 + perRow, items.count)]) }
        return VStack(spacing: 6) {
            ForEach(Array(chunks.enumerated()), id: \.offset) { _, row in
                HStack(spacing: 6) {
                    ForEach(row) { button($0) }
                    // Keep the last row's buttons the same width as the others.
                    ForEach(0..<(perRow - row.count), id: \.self) { _ in Color.clear.frame(maxWidth: .infinity, maxHeight: 1) }
                }
            }
        }
    }

    private func title(_ item: TabItem) -> some View {
        Text(item.title)
            .font(.subheadline.weight(.semibold))
            .multilineTextAlignment(.center)
            .fixedSize(horizontal: false, vertical: true)
    }

    @ViewBuilder
    private func badge(_ item: TabItem, _ selected: Bool) -> some View {
        if let n = item.count, n > 0 {
            Text(Fmt.number(Double(n), app.lang))
                .font(.caption.weight(.bold))
                .monospacedDigit()
                .padding(.horizontal, 6)
                .padding(.vertical, 1)
                .background(selected ? Color.white : Color.verdigrisDeep, in: Capsule())
                .foregroundStyle(selected ? Color.ink : Color.white)
        }
    }

    private func button(_ item: TabItem) -> some View {
        let selected = item.id == selection
        return Button {
            withAnimation(.easeInOut(duration: 0.2)) { selection = item.id }
        } label: {
            // Label and count side by side; the count under the label when a word would otherwise break.
            ViewThatFits(in: .horizontal) {
                HStack(spacing: 6) { title(item); badge(item, selected) }
                VStack(spacing: 4) { title(item); badge(item, selected) }
            }
            .foregroundStyle(selected ? Color.white : Color.ink)
            .padding(.horizontal, 6)
            .padding(.vertical, 8)
            .frame(maxWidth: .infinity, minHeight: Metrics.minTap)
            .frame(maxHeight: .infinity)
            .background(selected ? Color.ink : Color.white, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).strokeBorder(selected ? Color.ink : Color.hairline))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(item.title)
        .accessibilityValue(item.count.map { $0 > 0 ? app.t("tabs.count", String($0)) : "" } ?? "")
        .accessibilityAddTraits(selected ? [.isSelected] : [])
        .accessibilityIdentifier("\(name).\(item.id)")
    }
}

// MARK: Home greeting (web/components/home/briefing.tsx)

enum Greeting {
    /// "Good evening, Maria." by the hour; no name (an imported statement) gives "Good evening."
    static func text(_ app: AppModel, name: String) -> String {
        let h = Calendar.current.component(.hour, from: .now)
        let part = h < 12 ? "morning" : h < 18 ? "afternoon" : "evening"
        return name.isEmpty ? app.t("home.greeting.\(part)Anon") : app.t("home.greeting.\(part)", name)
    }

    /// The first name, as the reader writes it: the demo owner is "Μαρία" in Greek; other names stay as typed.
    static func localName(_ app: AppModel, _ full: String?) -> String {
        let first = (full ?? "").trimmingCharacters(in: .whitespaces).split(separator: " ").first.map(String.init) ?? ""
        let demo = Strings(.en)("home.personName").split(separator: " ").first.map(String.init) ?? ""
        if !first.isEmpty, first == demo {
            return app.t("home.personName").split(separator: " ").first.map(String.init) ?? first
        }
        return first
    }

    /// "Friday, 27 November" for the API's today (the demo pins it), in the reader's language.
    static func longDay(_ iso: String?, _ lang: Lang) -> String {
        let d = iso.flatMap(Fmt.day) ?? .now
        let f = DateFormatter()
        f.locale = lang.locale
        f.calendar = Calendar(identifier: .gregorian)
        f.setLocalizedDateFormatFromTemplate("EEEEdMMMM")
        let text = f.string(from: d)
        return text.prefix(1).uppercased() + text.dropFirst()
    }
}

/// Date, "Good morning, Maria." and the role line ("Here's your day."), as the web Home opens.
struct GreetingHeader: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dynamicTypeSize) private var typeSize
    let day: String
    let greeting: String
    let role: String

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            if !typeSize.isAccessibilitySize {
                Text(day)
                    .font(.subheadline.weight(.medium))
                    .foregroundStyle(Color.mutedInk)
                    .accessibilityIdentifier("homeDay")
            }
            Text(line)
                .font(.title2.weight(.bold))
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isHeader)
                .accessibilityIdentifier("homeGreeting")
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .combine)
    }

    private var line: AttributedString {
        var a = AttributedString(greeting)
        a.foregroundColor = .ink
        // At the accessibility text sizes the greeting stays short so the day's decision is close.
        if typeSize.isAccessibilitySize { return a }
        var b = AttributedString(" " + role)
        b.foregroundColor = .mutedInk
        return a + b
    }
}

/// "Jinius (mock until the API is shared)": on every Jinius surface, as on the web.
struct MockBadge: View {
    @Environment(AppModel.self) private var app
    var key = "jinius.mock"
    var body: some View {
        Label(app.t(key), systemImage: "info.circle")
            .font(.footnote.weight(.medium))
            .foregroundStyle(Color.ink)
            .padding(.horizontal, 10)
            .padding(.vertical, 4)
            .background(Color.limestoneDeep, in: Capsule())
            .accessibilityIdentifier("mockBadge")
    }
}
