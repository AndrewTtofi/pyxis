// First run: "What do you want to manage?" + "Connect Bank of Cyprus" (web/components/connect-panel.tsx). CC BY-SA 4.0.
import AuthenticationServices
import SwiftUI

struct ConnectView: View {
    @Environment(AppModel.self) private var app
    @State private var picked: AccountType?
    @Environment(\.webAuthenticationSession) private var webAuth

    private var choice: AccountType { picked ?? app.accountType }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                VStack(alignment: .leading, spacing: 12) {
                    Text(app.t("connect.title"))
                        .font(.largeTitle.weight(.bold))
                        .foregroundStyle(Color.ink)
                        .accessibilityAddTraits(.isHeader)
                    Text(app.t("connect.body"))
                        .font(.body)
                        .foregroundStyle(Color.mutedInk)
                }

                VStack(alignment: .leading, spacing: 10) {
                    Text(app.t("connect.manage.title"))
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(Color.ink)
                    ForEach(AccountType.allCases, id: \.self) { type in
                        ChoiceRow(type: type, selected: choice == type) { picked = type }
                            .disabled(app.connecting)
                    }
                }

                VStack(spacing: 0) {
                    VStack(alignment: .leading, spacing: 12) {
                        Text(app.t("connect.bankRow")).font(.headline).foregroundStyle(Color.ink)
                        Text(app.t("connect.bankRowBody")).font(.subheadline).foregroundStyle(Color.mutedInk)
                        // The consent page lists several accounts; goal standing orders need the savings account.
                        Label(app.t("connect.tickAll"), systemImage: "checklist")
                            .font(.subheadline).foregroundStyle(Color.ink)
                            .fixedSize(horizontal: false, vertical: true)
                            .accessibilityIdentifier("connectTickAll")
                        Button {
                            Task { await app.connect(choice: choice, webAuth: webAuth) }
                        } label: {
                            HStack {
                                if app.connecting { ProgressView().tint(.white) }
                                Text(app.connecting ? app.t("connect.connecting") : app.t("connect.bank"))
                            }
                            .frame(maxWidth: .infinity)
                        }
                        .buttonStyle(PrimaryButtonStyle())
                        .disabled(app.connecting)
                        .accessibilityIdentifier("connectBank")
                    }
                    .padding(16)
                    Divider()
                    HStack(alignment: .top) {
                        VStack(alignment: .leading, spacing: 4) {
                            Text(app.t("connect.jinius")).font(.headline).foregroundStyle(Color.ink)
                            Text(jiniusNote).font(.subheadline).foregroundStyle(Color.mutedInk)
                        }
                        Spacer()
                        if app.integrations?.jinius != "missing" {
                            Image(systemName: "checkmark.circle.fill")
                                .foregroundStyle(Color.verdigrisDeep)
                                .accessibilityLabel(app.t("a11y.connected"))
                        }
                    }
                    .padding(16)
                }
                .background(Color.white, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))

                Text(app.t("connect.consentNote"))
                    .font(.footnote)
                    .foregroundStyle(Color.mutedInk)
                if let err = app.connectError {
                    Text(err)
                        .font(.subheadline)
                        .foregroundStyle(Color.shortfall)
                        .accessibilityAddTraits(.isStaticText)
                }
                if app.connection?.mockMode == true {
                    Label(app.t("mode.sandboxHint"), systemImage: "info.circle")
                        .font(.footnote)
                        .foregroundStyle(Color.mutedInk)
                }
            }
            .padding(Metrics.gutter)
            .padding(.top, 8)
        }
        .screenBackground()
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            PyxisToolbar()
            ToolbarItem(placement: .topBarTrailing) {
                NavigationLink {
                    SettingsView()
                } label: {
                    Image(systemName: "gearshape")
                        .foregroundStyle(.white)
                        .frame(minWidth: Metrics.minTap, minHeight: Metrics.minTap)
                }
                .accessibilityLabel(app.t("nav.settings"))
            }
        }
        .inkNavigationBar()
        .wrappedInStack()
    }

    private var jiniusNote: String {
        switch app.integrations?.jinius {
        case "live", "overlay", "api_key": app.t("connect.jiniusKey")
        case "missing": app.t("connect.jiniusMissing")
        default: app.t("connect.jiniusDemo")
        }
    }
}

private struct ChoiceRow: View {
    @Environment(AppModel.self) private var app
    let type: AccountType
    let selected: Bool
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(alignment: .top, spacing: 12) {
                Image(systemName: icon)
                    .font(.title3)
                    .foregroundStyle(selected ? Color.verdigrisDeep : Color.mutedInk)
                    .frame(width: 28)
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text(app.t("connect.manage.\(type.rawValue)")).font(.body.weight(.semibold)).foregroundStyle(Color.ink)
                    Text(app.t("connect.manage.\(type.rawValue)Note")).font(.subheadline).foregroundStyle(Color.mutedInk)
                }
                Spacer(minLength: 0)
                Image(systemName: selected ? "largecircle.fill.circle" : "circle")
                    .foregroundStyle(selected ? Color.verdigrisDeep : Color.hairline)
                    .accessibilityHidden(true)
            }
            .padding(14)
            .frame(maxWidth: .infinity, minHeight: Metrics.minTap, alignment: .leading)
            .background(Color.white, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .overlay(
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .strokeBorder(selected ? Color.verdigrisDeep : Color.hairline, lineWidth: selected ? 2 : 1)
            )
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(selected ? [.isSelected] : [])
        .accessibilityIdentifier("choice.\(type.rawValue)")
    }

    private var icon: String {
        switch type {
        case .business: "briefcase"
        case .personal: "wallet.bifold"
        case .both: "square.stack"
        }
    }
}
