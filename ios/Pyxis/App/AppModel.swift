// App-wide state: language, API base URL, bank connection, account type, navigation. CC BY-SA 4.0.
import AuthenticationServices
import Foundation
import Observation
import SwiftUI

enum AppTab: String, Hashable { case business, personal, settings }

/// In-app destinations reachable from lists and from the assistant's navigation actions.
enum Route: String, Hashable, Identifiable {
    case ledger, offers, city, reports, jinius
    case cashflow, agents, brief, alerts, afford, activity, inventory
    case importer = "import"
    case save, invest, deals, transactions
    case loans, personalLoans = "personal-loans"
    case staff, bigGoals = "goals"
    case funding, hire, plans  // cash or loan?, can I hire?, guided plans
    case more, suggestions, opportunities, moves  // the overview's "More" and the screens under it
    // Personal: where the money goes (categories, tips), the resident's city, the path to one goal
    // (`AppModel.goalPathId`). A new screen is one case here, one line in `RouteView` and, if the web links to
    // it, one line in `AppModel.navigate(href:)`.
    case spending, yourCity = "personal-city", goalPath = "goal-path"
    /// All transactions (filter, sort, change a category) on each side.
    case allTransactions = "all-transactions", personalAllTransactions = "personal-all-transactions"
    var id: String { rawValue }

    /// Screens that live under the Personal tab.
    var isPersonal: Bool {
        [.save, .invest, .deals, .transactions, .personalLoans, .bigGoals, .spending, .yourCity, .goalPath,
         .personalAllTransactions].contains(self)
    }
}

@Observable
final class AppModel {
    // MARK: Preferences
    var lang: Lang {
        didSet { UserDefaults.standard.set(lang.rawValue, forKey: "pyxis.lang") }
    }
    var baseURLString: String {
        didSet { UserDefaults.standard.set(baseURLString, forKey: "pyxis.baseURL") }
    }
    var speakReplies: Bool {
        didSet { UserDefaults.standard.set(speakReplies, forKey: "pyxis.speak") }
    }

    // MARK: Server state
    var connection: Connection?
    var profile: Profile?
    var integrations: Integrations?
    var bootError: String?
    var connecting = false
    var connectError: String?

    /// Bumped after every write so screens reload (the web's DATA_CHANGED_EVENT).
    var dataVersion = 0

    /// Alert ids already seen on this device (the web keeps them in localStorage).
    var seenAlerts: Set<String> = Set(UserDefaults.standard.stringArray(forKey: "pyxis.seenAlerts") ?? [])
    /// What was seen before the alerts list last opened, so new ones keep their "New" pill on screen.
    var seenAlertsAtOpen: Set<String> = Set(UserDefaults.standard.stringArray(forKey: "pyxis.seenAlerts") ?? [])

    func markAlertsSeen(_ ids: [String]) {
        seenAlertsAtOpen = seenAlerts
        seenAlerts.formUnion(ids)
        UserDefaults.standard.set(Array(seenAlerts.suffix(300)), forKey: "pyxis.seenAlerts")
    }

    // MARK: Navigation
    var tab: AppTab = .business
    var businessPath: [Route] = []
    var personalPath: [Route] = []
    var showAssistant = false
    /// A question to send as soon as the assistant opens (launch argument / deep link).
    var pendingQuestion: String?
    /// A section to scroll to on the business overview (launch argument), e.g. "plan", "grow".
    var scrollTarget: String?
    /// A tab to open on a screen with tabs, keyed by screen ("home", "cashflow", "city", "jinius"); the screen
    /// takes it (and removes it) when it appears. Set by web routes like `/city#roadworks`.
    var tabRequest: [String: String] = [:]
    /// A purchase (or an application) the loans screen should open with (smart loans).
    var loanRequest: LoanRequest?
    /// The goal the path screen shows (`Route.goalPath`, web `/personal/goals/path?goal=<id>`).
    var goalPathId: Int?

    static let defaultBaseURL = "http://localhost:8000"
    /// Where the web callback page hands the bank's approval code back to (BOC_APP_RETURN_URLS on the API).
    static let bankReturnURL = "pyxis://bank/callback"
    /// Use the bank's (or the web callback's) consent page even in demo mode (launch argument, for testing).
    var forceWebConsent = false

    init() {
        let d = UserDefaults.standard
        let args = LaunchArgs.current
        lang = args.lang ?? Lang(rawValue: d.string(forKey: "pyxis.lang") ?? "") ?? .device
        baseURLString = args.baseURL ?? d.string(forKey: "pyxis.baseURL") ?? Self.defaultBaseURL
        speakReplies = d.object(forKey: "pyxis.speak") as? Bool ?? false
        if let t = args.tab { tab = t }
        if let r = args.route {
            if r.isPersonal { personalPath = [r]; tab = .personal } else { businessPath = [r]; tab = .business }
        }
        forceWebConsent = args.webConsent
        pendingQuestion = args.ask
        showAssistant = args.ask != nil
        // The overview shows one sentence, the top decision and four tiles; the long sections live under
        // "More", so these scroll targets open their own screen.
        switch args.scrollTo {
        case "moves": businessPath = [.more, .moves]; tab = .business
        case "opportunities": businessPath = [.more, .opportunities]; tab = .business
        case "offer", "grow", "plan": scrollTarget = "decision"
        default: scrollTarget = args.scrollTo
        }
        pendingHref = args.href
        if let t = args.homeTab { tabRequest["home"] = Self.homeTab(t) ?? t }
        // An endpoint answered "No active bank connection" (409): the connection went away elsewhere (a reset,
        // a revoked consent). Ask /bank/status and show the connect screen; the navigation paths are kept, so
        // connecting again returns to the same screen.
        notConnectedObserver = NotificationCenter.default.addObserver(forName: .pyxisNotConnected, object: nil, queue: .main) { [weak self] _ in
            Task { @MainActor in await self?.recheckConnection() }
        }
    }

    @ObservationIgnored private var notConnectedObserver: (any NSObjectProtocol)?
    @ObservationIgnored private var recheckingConnection = false

    /// Re-reads /bank/status after a "not connected" answer (once at a time).
    func recheckConnection() async {
        guard !recheckingConnection, !connecting else { return }
        recheckingConnection = true
        defer { recheckingConnection = false }
        if let c: Connection = try? await api.get("/bank/status"), c.connected != connection?.connected {
            connection = c
        }
    }

    // MARK: Tabs named by web anchors (web: `/cashflow#grow`, `/city#owe`, `/jinius#shop`)

    static func homeTab(_ anchor: String) -> String? {
        switch anchor.lowercased() {
        case "decisions", "home-decisions", "plan", "offer", "grow": "decisions"
        case "moves", "home-moves", "next": "moves"
        case "opps", "opportunities", "home-opps": "opportunities"
        case "city", "nicosia", "home-city": "city"
        default: nil
        }
    }

    static func cashflowTab(_ anchor: String) -> String? {
        switch anchor.lowercased() {
        case "plan": "plan"
        case "grow", "growth": "grow"
        case "payments", "events", "whatifs", "what-ifs", "whatif", "weeks": "payments"
        case "activity", "audit", "transactions": "activity"
        default: nil
        }
    }

    static func cityTab(_ anchor: String) -> String? {
        switch anchor.lowercased() {
        case "street", "suggestions": "street"
        case "events", "footfall": "events"
        case "today", "weather", "live": "today"
        case "owe", "fees", "pay": "owe"
        case "municipality", "pulse", "parking", "city": "municipality"
        case "roadworks", "sim", "simulator", "bridge": "roadworks"
        default: nil
        }
    }

    static func jiniusTab(_ anchor: String) -> String? {
        switch anchor.lowercased() {
        case "opportunities", "customers", "orders": "opportunities"
        case "invoices", "public", "public-sector": "invoices"
        case "suppliers", "jinius-suppliers", "tenders", "invite": "suppliers"
        case "shop", "marketplace": "shop"
        default: nil
        }
    }

    /// Personal Better deals (web `/personal/offers#picks`).
    static func offersTab(_ anchor: String) -> String? {
        switch anchor.lowercased() {
        case "picks", "for-you", "jinius": "picks"
        case "save", "swaps", "marketplace", "compare", "orders": "save"
        default: nil
        }
    }

    /// The resident's city (web `/personal/city#weekend`).
    static func yourCityTab(_ anchor: String) -> String? {
        switch anchor.lowercased() {
        case "for-you", "cards": "for-you"
        case "weekend", "weekend-events", "events": "weekend"
        case "route", "route-drive", "route-parking", "parking", "drive": "route"
        case "local", "shops", "local-shops": "local"
        case "fees", "owe", "pay": "fees"
        default: nil
        }
    }

    /// A web route to open once the app has booted (launch argument `-PyxisHref`, for demos and screenshots).
    var pendingHref: String?

    // MARK: Helpers

    var t: Strings { Strings(lang) }

    var api: APIClient {
        APIClient(baseURL: URL(string: baseURLString.trimmingCharacters(in: .whitespaces)) ?? URL(string: Self.defaultBaseURL)!)
    }

    var accountType: AccountType { profile?.accountType ?? .both }
    var isConnected: Bool { connection?.connected == true }

    func money(_ cents: Int, sign: Bool = false, precise: Bool = false) -> String {
        Fmt.money(cents, lang, sign: sign, precise: precise)
    }

    func date(_ iso: String, _ style: Fmt.DateStyle = .short) -> String { Fmt.date(iso, lang, style) }

    func dataChanged() { dataVersion += 1 }

    // MARK: Boot

    func bootstrap() async {
        bootError = nil
        do {
            async let c: Connection = api.get("/bank/status")
            async let p: Profile = api.get("/profile")
            async let i: Integrations = api.get("/integrations")
            connection = try await c
            profile = try await p
            integrations = try? await i
            fixTabForAccountType()
        } catch {
            bootError = error.localizedDescription
        }
    }

    func fixTabForAccountType() {
        if tab == .business && !accountType.hasBusiness { tab = .personal }
        if tab == .personal && !accountType.hasPersonal { tab = .business }
    }

    // MARK: Connect (same flow as web/components/connect-panel.tsx + the /callback/boc page)

    func connect(choice: AccountType, webAuth: WebAuthenticationSession? = nil) async {
        connecting = true
        connectError = nil
        defer { connecting = false }
        do {
            if choice != accountType { try await saveAccountType(choice) }
            let start: ConnectResponse = try await api.post("/bank/connect", ConnectRequest(returnTo: Self.bankReturnURL))
            guard let comps = URLComponents(string: start.authorizeUrl) else {
                connectError = t("connect.failed")
                return
            }
            var q = comps.queryItems ?? []
            if q.first(where: { $0.name == "code" }) == nil || forceWebConsent {
                // Live sandbox: sign in at Bank of Cyprus in a secure browser sheet. The bank redirects to the
                // web callback page, which hands the code back to pyxis://bank/callback (docs/ios.md).
                guard let webAuth, let url = URL(string: start.authorizeUrl) else {
                    connectError = t("connect.liveUnsupported")
                    return
                }
                let back = try await webAuth.authenticate(using: url, callback: .customScheme("pyxis"),
                                                          preferredBrowserSession: .ephemeral, additionalHeaderFields: [:])
                q = URLComponents(url: back, resolvingAgainstBaseURL: false)?.queryItems ?? []
            }
            // In demo mode the "consent page" is skipped: the authorize URL already carries the approval code,
            // exactly what the web's callback page receives after the redirect.
            try await completeConsent(q, fallbackSubscription: start.subscriptionId)
        } catch let e as ASWebAuthenticationSessionError where e.code == .canceledLogin {
            connectError = nil
        } catch {
            connectError = t("connect.failed")
        }
    }

    /// POST /bank/callback with what the bank redirect carried (code, state, subscription id).
    private func completeConsent(_ q: [URLQueryItem], fallbackSubscription: String? = nil) async throws {
        guard let code = q.first(where: { $0.name == "code" })?.value, !code.isEmpty else {
            connectError = t("connect.failed")
            return
        }
        let body = CallbackRequest(
            code: code,
            subscriptionId: q.first(where: { $0.name == "subscription_id" })?.value ?? fallbackSubscription,
            state: q.first(where: { $0.name == "state" })?.value)
        let conn: Connection = try await api.post("/bank/callback", body)
        connection = conn
        fixTabForAccountType()
        dataChanged()
    }

    /// PUT /profile is a full replace: send back every field as read, changing only account_type.
    func saveAccountType(_ type: AccountType) async throws {
        var p: Profile
        if let profile { p = profile } else { p = try await api.get("/profile") }
        p.accountType = type
        profile = try await api.put("/profile", p)
        fixTabForAccountType()
    }

    func resetDemo() async throws {
        let _: Ignored = try await api.post("/demo/reset")
        businessPath = []
        personalPath = []
        await bootstrap()
        dataChanged()
    }

    func disconnect() async throws {
        let c: Connection = try await api.delete("/bank/connection")
        connection = c
        dataChanged()
    }

    // MARK: Navigation from the assistant's hrefs (web routes → native screens)

    func navigate(href: String) {
        let parts = href.split(separator: "#", maxSplits: 1).map(String.init)
        let path = (parts.first ?? href).split(separator: "?").first.map(String.init) ?? href
        let anchor = parts.count > 1 ? parts[1] : nil
        // `?tab=grow` works like `#grow` (the web's cash-flow tabs read both; the hash wins).
        let queryTab = URLComponents(string: href)?.queryItems?.first { $0.name == "tab" }?.value
        let tabName = anchor ?? queryTab
        switch path {
        case "/invoices", "/ledger": go(.business, [.ledger])
        case "/offers": go(.business, [.offers])
        case "/city" where !accountType.hasBusiness, "/personal/city":
            // Personal-only users have no shop street: Smart Nicosia opens as their own city page (as on the web).
            go(.personal, [.yourCity])
            if let t = tabName.flatMap(Self.yourCityTab) { tabRequest["yourCity"] = t }
        case "/city":
            go(.business, [.city])
            if let t = tabName.flatMap(Self.cityTab) { tabRequest["city"] = t }
        case "/jinius":
            go(.business, [.jinius])
            if let t = tabName.flatMap(Self.jiniusTab) { tabRequest["jinius"] = t }
        case "/reports": go(.business, [.reports])
        case "/cashflow":
            go(.business, [.cashflow])
            if let t = tabName.flatMap(Self.cashflowTab) { tabRequest["cashflow"] = t }
            if let a = tabName?.lowercased(), a.hasPrefix("what") { tabRequest["cashflowScenario"] = "open" }
        case "/agents": go(.business, [.agents])
        case "/brief": go(.business, [.brief])
        case "/afford": go(.business, [.afford])
        case "/alerts": go(.business, [.alerts])
        case "/inventory": go(.business, [.inventory])
        case "/staff": go(.business, [.staff])
        case "/funding": go(.business, [href.contains("view=hire") ? .hire : .funding])
        case "/plans": go(.business, [.plans])
        case "/personal/goals": go(.personal, [.bigGoals])
        case "/personal/goals/path":
            let goal = URLComponents(string: href)?.queryItems?.first { $0.name == "goal" }?.value.flatMap { Int($0) }
            if let goal { openGoalPath(goal, replacing: true) } else { go(.personal, [.bigGoals]) }
        case "/import": goAnywhere(.importer)
        case "/audit", "/activity", "/settings/activity": goAnywhere(.activity)
        case "/financing":
            // No separate financing screen: the overview carries the bridge offer and "Now grow".
            go(.business, [])
            scrollTarget = "decision"
            tabRequest["home"] = "decisions"
        case "/loans", "/personal/loans":
            let items = URLComponents(string: href)?.queryItems ?? []
            func q(_ n: String) -> String? { items.first { $0.name == n }?.value }
            openLoans(personal: path == "/personal/loans",
                      LoanRequest(purpose: q("purpose") ?? "", amountCents: Int(q("amount") ?? "") ?? 0,
                                  merchant: q("merchant"), applicationId: q("application").flatMap { Int($0) }))
        case "/personal/save": go(.personal, [.save])
        case "/personal/invest": go(.personal, [.invest])
        case "/personal/offers":
            go(.personal, [.deals])
            if let t = tabName.flatMap(Self.offersTab) { tabRequest["offers"] = t }
        case "/personal/spending": go(.personal, [.spending])
        case "/personal/transactions": go(.personal, [.personalAllTransactions])
        case "/transactions": go(.business, [.allTransactions])
        case "/settings": tab = .settings
        case let p where p.hasPrefix("/personal"): go(.personal, [])
        default:
            go(.business, [])
            if let anchor, ["plan", "offer", "grow"].contains(anchor) { scrollTarget = "decision" }
            if let t = anchor.flatMap(Self.homeTab) {
                tabRequest["home"] = t
                scrollTarget = "decision"
            }
            if anchor == "chart" { scrollTarget = "chart" }
        }
        showAssistant = false
    }

    /// The step-by-step path to one goal: pushed on top of the screen it was opened from (Save, Goals), or as the
    /// only screen when a web link opens it.
    func openGoalPath(_ id: Int, replacing: Bool = false) {
        goalPathId = id
        if replacing || tab != .personal { go(.personal, [.goalPath]) } else { personalPath.append(.goalPath) }
        showAssistant = false
    }

    /// Smart loans: open the loans screen on one side, optionally quoting a purchase.
    func openLoans(personal: Bool, _ request: LoanRequest?) {
        loanRequest = request
        go(personal ? .personal : .business, [personal ? .personalLoans : .loans])
        showAssistant = false
    }

    /// Screens both sides share (statement upload, activity): open them on whichever side is available.
    private func goAnywhere(_ route: Route) {
        if tab == .personal && accountType.hasPersonal || !accountType.hasBusiness {
            tab = .personal
            personalPath = [route]
        } else {
            tab = .business
            businessPath = [route]
        }
    }

    private func go(_ tab: AppTab, _ path: [Route]) {
        if tab == .business && !accountType.hasBusiness { self.tab = .personal; return }
        if tab == .personal && !accountType.hasPersonal { self.tab = .business; return }
        self.tab = tab
        if tab == .business { businessPath = path } else { personalPath = path }
    }

    func handle(url: URL) {
        // pyxis://ask?q=Who%20owes%20me%20money%3F · pyxis://open?href=/invoices
        guard url.scheme == "pyxis" else { return }
        let items = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems ?? []
        switch url.host {
        case "ask":
            pendingQuestion = items.first(where: { $0.name == "q" })?.value
            showAssistant = true
        case "open":
            if let href = items.first(where: { $0.name == "href" })?.value { navigate(href: href) }
        case "bank" where url.path == "/callback":
            // pyxis://bank/callback?code=…&state=… when the web callback page hands the consent back outside
            // the browser sheet (e.g. opened in Safari).
            Task {
                do { try await completeConsent(items) } catch { connectError = t("connect.failed") }
            }
        default: break
        }
    }
}

/// Launch arguments for demos and screenshots, e.g. `-PyxisLang el -PyxisAsk "Who owes me money?"`.
struct LaunchArgs {
    var lang: Lang?
    var baseURL: String?
    var tab: AppTab?
    var route: Route?
    var ask: String?
    var scrollTo: String?
    var webConsent = false
    var href: String?
    var homeTab: String?

    static let current: LaunchArgs = {
        let d = UserDefaults.standard  // -Key value arguments land in the argument domain
        return LaunchArgs(
            lang: d.string(forKey: "PyxisLang").flatMap(Lang.init(rawValue:)),
            baseURL: d.string(forKey: "PyxisBaseURL"),
            tab: d.string(forKey: "PyxisTab").flatMap(AppTab.init(rawValue:)),
            route: d.string(forKey: "PyxisRoute").flatMap(Route.init(rawValue:)),
            ask: d.string(forKey: "PyxisAsk"),
            scrollTo: d.string(forKey: "PyxisScrollTo"),
            webConsent: d.bool(forKey: "PyxisWebConsent"),
            href: d.string(forKey: "PyxisHref"),
            homeTab: d.string(forKey: "PyxisHomeTab"))
    }()
}
