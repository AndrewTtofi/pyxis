// Alerts: the bell on the overview (unread badge) and the list it opens (GET /alerts). Each alert links to
// the screen that deals with it. Seen ids are kept on the device, like the web's localStorage. CC BY-SA 4.0.
import SwiftUI

/// The bell in the overview's navigation bar.
struct AlertsBell: View {
    @Environment(AppModel.self) private var app
    @State private var alerts: [AlertItem] = []

    private var unread: Int { alerts.filter { !app.seenAlerts.contains($0.id) }.count }

    var body: some View {
        NavigationLink(value: Route.alerts) {
            Image(systemName: unread > 0 ? "bell.badge.fill" : "bell")
                .symbolRenderingMode(.palette)
                .foregroundStyle(unread > 0 ? Color.copperLight : .white, .white)
                .frame(minWidth: Metrics.minTap, minHeight: Metrics.minTap)
                .overlay(alignment: .topTrailing) {
                    if unread > 0 {
                        Text(verbatim: "\(unread)")
                            .font(.caption2.weight(.bold))
                            .foregroundStyle(.white)
                            .padding(.horizontal, 5)
                            .background(Color.shortfall, in: Capsule())
                            .offset(x: -2, y: 4)
                            .accessibilityHidden(true)
                    }
                }
        }
        .accessibilityLabel(unread > 0 ? app.t("alerts.buttonUnread", String(unread)) : app.t("alerts.button"))
        .accessibilityIdentifier("alertsBell")
        .task(id: "\(app.dataVersion)") {
            if let r = try? await app.api.get("/alerts", as: AlertsResponse.self) { alerts = r.alerts }
        }
    }
}

struct AlertsView: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Page(title: app.t("alerts.title")) {
            Loaded({ try await $0.get("/alerts", as: AlertsResponse.self) }) { r, _ in
                VStack(alignment: .leading, spacing: 12) {
                    if r.alerts.isEmpty {
                        VStack(alignment: .leading, spacing: 6) {
                            Text(app.t("alerts.empty")).font(.headline).foregroundStyle(Color.ink)
                            Text(app.t("alerts.emptyHint")).font(.subheadline).foregroundStyle(Color.mutedInk)
                        }
                        .pyxisCard()
                    } else {
                        ShowMoreList(r.alerts, name: "alerts", spacing: 10) { a in row(a) }
                    }
                }
                .onAppear { app.markAlertsSeen(r.alerts.map(\.id)) }
            }
        }
    }

    private func row(_ a: AlertItem) -> some View {
        let isNew = !app.seenAlertsAtOpen.contains(a.id)
        return VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 6) {
                severityPill(a.severity)
                Pill(text: app.t("alerts.kind.\(a.kind)"), fill: .limestoneDeep, foreground: .mutedInk)
                if isNew { Pill(text: app.t("alerts.new"), fill: .copperSoft, foreground: .copper) }
                Spacer()
            }
            Text(app.t.pick(a.title, a.titleEl)).font(.headline).foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
            Text(app.t.pick(a.body, a.bodyEl)).font(.subheadline).foregroundStyle(Color.mutedInk)
                .fixedSize(horizontal: false, vertical: true)
            Button {
                app.navigate(href: a.href)
            } label: {
                Label(app.t.pick(a.linkLabel, a.linkLabelEl), systemImage: "arrow.right")
                    .labelStyle(TrailingIconLabel())
            }
            .font(.subheadline.weight(.semibold))
            .frame(minHeight: Metrics.minTap)
            .accessibilityIdentifier("alertLink")
        }
        .pyxisCard(stroke: a.severity == "critical" ? .shortfall.opacity(0.5) : .hairline)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("alert.\(a.kind)")
    }

    @ViewBuilder private func severityPill(_ s: String) -> some View {
        switch s {
        case "critical": Pill(text: app.t("alerts.severity.critical"), fill: .shortfallSoft, foreground: .shortfall)
        case "warning": Pill(text: app.t("alerts.severity.warning"), fill: .carobSoft, foreground: .carobDeep)
        default: Pill(text: app.t("alerts.severity.info"))
        }
    }
}

struct TrailingIconLabel: LabelStyle {
    func makeBody(configuration: Configuration) -> some View {
        HStack(spacing: 6) { configuration.title; configuration.icon }
    }
}
