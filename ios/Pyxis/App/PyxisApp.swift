// Pyxis for iOS: a client of the Pyxis FastAPI backend. CC BY-SA 4.0.
import SwiftUI

@main
struct PyxisApp: App {
    @State private var app = AppModel()

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(app)
                .environment(\.locale, app.lang.locale)
                .preferredColorScheme(.light)
                .tint(.verdigrisDeep)
                .onOpenURL { app.handle(url: $0) }
        }
    }
}

struct RootView: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Group {
            if app.connection == nil {
                LaunchView()
            } else if !app.isConnected {
                ConnectView()
            } else {
                MainTabs()
            }
        }
        .task {
            await app.bootstrap()
            if let href = app.pendingHref {
                app.pendingHref = nil
                app.navigate(href: href)
            }
        }
        .animation(.default, value: app.isConnected)
    }
}

/// Shown while the first /bank/status call is in flight (or failed).
struct LaunchView: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        ZStack {
            Color.ink.ignoresSafeArea()
            VStack(spacing: 20) {
                // The brief's stacked lockup: mark, then the wordmark at cap height 21/64 of the mark.
                VStack(spacing: -2) {
                    IngotMark().frame(width: 72, height: 72)
                    PyxisWordmarkText(height: 56)
                }
                .accessibilityElement(children: .ignore)
                .accessibilityLabel(Text(verbatim: "Pyxis"))
                if let err = app.bootError {
                    VStack(spacing: 12) {
                        Text(app.t("boot.offline", app.baseURLString))
                            .multilineTextAlignment(.center)
                            .foregroundStyle(.white.opacity(0.85))
                        Text(err).font(.footnote).foregroundStyle(.white.opacity(0.6)).multilineTextAlignment(.center)
                        Button(app.t("error.retry")) { Task { await app.bootstrap() } }
                            .buttonStyle(PrimaryButtonStyle(fill: .white, text: .ink))
                        NavigationLink(app.t("nav.settings")) { SettingsView() }
                            .foregroundStyle(Color.sea)
                    }
                    .padding(.horizontal, 32)
                } else {
                    ProgressView().tint(.white)
                }
            }
        }
        .wrappedInStack()
    }
}

extension View {
    func wrappedInStack() -> some View { NavigationStack { self } }
}

struct MainTabs: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        @Bindable var app = app
        TabView(selection: $app.tab) {
            if app.accountType.hasBusiness {
                Tab(app.t("nav.business"), systemImage: "storefront", value: AppTab.business) {
                    NavigationStack(path: $app.businessPath) {
                        BusinessOverviewView()
                            .navigationDestination(for: Route.self) { RouteView(route: $0) }
                    }
                }
                .accessibilityIdentifier("tab.business")
            }
            if app.accountType.hasPersonal {
                Tab(app.t("nav.personal"), systemImage: "person.crop.circle", value: AppTab.personal) {
                    NavigationStack(path: $app.personalPath) {
                        PersonalOverviewView()
                            .navigationDestination(for: Route.self) { RouteView(route: $0) }
                    }
                }
                .accessibilityIdentifier("tab.personal")
            }
            Tab(app.t("nav.settings"), systemImage: "gearshape", value: AppTab.settings) {
                NavigationStack { SettingsView() }
            }
            .accessibilityIdentifier("tab.settings")
        }
        .tabViewBottomAccessory {
            AskPyxisBar()
        }
        .sheet(isPresented: $app.showAssistant) {
            AssistantView()
                .environment(app)
                .environment(\.locale, app.lang.locale)
                .presentationDetents([.large])
                .presentationDragIndicator(.visible)
        }
    }
}

struct RouteView: View {
    let route: Route
    var body: some View {
        switch route {
        case .ledger: LedgerView()
        case .offers: OffersView(workspace: "business")
        case .city: CityView()
        case .jinius: JiniusView()
        case .reports: ReportsView()
        case .save: SaveView()
        case .invest: InvestView()
        case .deals: OffersView(workspace: "personal")
        case .cashflow: CashflowView()
        case .agents: AgentsView()
        case .brief: BriefView()
        case .alerts: AlertsView()
        case .inventory: InventoryView()
        case .afford: AffordView()
        case .activity: ActivityView()
        case .importer: ImportView()
        case .transactions: TransactionsView()
        case .loans: LoansView(workspace: "business")
        case .personalLoans: LoansView(workspace: "personal")
        case .staff: StaffView()
        case .funding: FundingView()
        case .hire: FundingView(hire: true)
        case .plans: PlansView()
        case .bigGoals: BigGoalsView()
        case .more: BusinessMoreView()
        case .suggestions: SuggestionsView()
        case .opportunities: OpportunitiesView()
        case .moves: MovesView()
        case .spending: SpendingView()
        case .yourCity: YourCityView()
        case .goalPath: GoalPathView()
        case .allTransactions: AllTransactionsView(workspace: "business")
        case .personalAllTransactions: AllTransactionsView(workspace: "personal")
        }
    }
}

/// "Ask Pyxis", always one tap away above the tab bar.
struct AskPyxisBar: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Button {
            app.showAssistant = true
        } label: {
            HStack(spacing: 10) {
                IngotMark(tone: .light).frame(width: 20, height: 20)
                Text(app.t("assistant.open"))
                    .font(.body.weight(.semibold))
                    .foregroundStyle(Color.ink)
                Spacer(minLength: 8)
                Image(systemName: "mic.fill")
                    .foregroundStyle(Color.verdigrisDeep)
                    .accessibilityHidden(true)
            }
            .padding(.horizontal, 16)
            .frame(maxWidth: .infinity, minHeight: Metrics.minTap)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityIdentifier("askPyxis")
        .accessibilityHint(app.t("assistant.subtitle"))
    }
}

/// Standard toolbar for top-level screens: wordmark in the ink bar.
struct PyxisToolbar: ToolbarContent {
    var body: some ToolbarContent {
        ToolbarItem(placement: .principal) { PyxisWordmark() }
    }
}
