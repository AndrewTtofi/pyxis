// A small loader: fetch on appear and whenever data changes, show loading / error / content. CC BY-SA 4.0.
import SwiftUI

struct Loaded<T: Sendable, Content: View>: View {
    @Environment(AppModel.self) private var app
    let fetch: (APIClient) async throws -> T
    @ViewBuilder let content: (T, @escaping () async -> Void) -> Content
    @State private var value: T?
    @State private var error: String?

    init(_ fetch: @escaping (APIClient) async throws -> T,
         @ViewBuilder content: @escaping (T, @escaping () async -> Void) -> Content) {
        self.fetch = fetch
        self.content = content
    }

    var body: some View {
        Group {
            if let value {
                content(value, reload)
            } else if let error {
                LoadErrorView(message: error) { Task { await reload() } }
                    .padding(Metrics.gutter)
            } else {
                LoadingCard(text: app.t("p.loading"))
                    .padding(Metrics.gutter)
            }
        }
        .task(id: "\(app.dataVersion)-\(app.lang.rawValue)") { await reload() }
    }

    private func reload() async {
        do {
            value = try await fetch(app.api)
            error = nil
        } catch is CancellationError {
        } catch {
            if value == nil { self.error = error.localizedDescription }
        }
    }
}

/// Standard scrolling page with the ink bar and a large header.
struct Page<Content: View>: View {
    let title: String
    var subtitle: String?
    @ViewBuilder let content: () -> Content
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                // At the accessibility text sizes the intro sentence would fill the whole screen: the title stays,
                // the content comes straight after it.
                SectionHeader(title: title, subtitle: typeSize.isAccessibilitySize ? nil : subtitle)
                content()
            }
            .padding(Metrics.gutter)
            .padding(.bottom, 24)
        }
        .screenBackground()
        .navigationTitle(title)
        .navigationBarTitleDisplayMode(.inline)
        .inkNavigationBar()
    }
}

/// A label + value row.
struct KeyValueRow: View {
    let label: String
    let value: String
    var valueColor: Color = .ink
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        // Label and value side by side; one under the other at the accessibility text sizes.
        Group {
            if size.isAccessibilitySize {
                VStack(alignment: .leading, spacing: 2) {
                    Text(label).foregroundStyle(Color.mutedInk)
                    Text(value).fontWeight(.semibold).monospacedDigit().foregroundStyle(valueColor)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            } else {
                HStack(alignment: .firstTextBaseline) {
                    Text(label).foregroundStyle(Color.mutedInk)
                    Spacer(minLength: 12)
                    Text(value).fontWeight(.semibold).monospacedDigit().foregroundStyle(valueColor).multilineTextAlignment(.trailing)
                }
            }
        }
        .font(.subheadline)
        .accessibilityElement(children: .combine)
    }
}
