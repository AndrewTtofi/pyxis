// App-wide state: language, API base URL, bank connection, account type, navigation. CC BY-SA 4.0.
import Foundation
import Observation
import SwiftUI

enum AppTab: String, Hashable { case business, personal, settings }

/// In-app destinations reachable from lists and from the assistant's navigation actions.
enum Route: String, Hashable, Identifiable {
    case ledger, offers, city, reports
    case save, invest, deals
    var id: String { rawValue }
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

    // MARK: Navigation
    var tab: AppTab = .business
    var businessPath: [Route] = []
    var personalPath: [Route] = []
    var showAssistant = false
    /// A question to send as soon as the assistant opens (launch argument / deep link).
    var pendingQuestion: String?
    /// A section to scroll to on the business overview (launch argument), e.g. "plan", "grow".
    var scrollTarget: String?

    static let defaultBaseURL = "http://localhost:8000"

    init() {
        let d = UserDefaults.standard
        let args = LaunchArgs.current
        lang = args.lang ?? Lang(rawValue: d.string(forKey: "pyxis.lang") ?? "") ?? .device
        baseURLString = args.baseURL ?? d.string(forKey: "pyxis.baseURL") ?? Self.defaultBaseURL
        speakReplies = d.object(forKey: "pyxis.speak") as? Bool ?? false
        if let t = args.tab { tab = t }
        if let r = args.route {
            if [.save, .invest, .deals].contains(r) { personalPath = [r]; tab = .personal } else { businessPath = [r]; tab = .business }
        }
        pendingQuestion = args.ask
        showAssistant = args.ask != nil
        scrollTarget = args.scrollTo
    }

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

    func connect(choice: AccountType) async {
        connecting = true
        connectError = nil
        defer { connecting = false }
        do {
            if choice != accountType { try await saveAccountType(choice) }
            let start: ConnectResponse = try await api.post("/bank/connect")
            // In demo mode the "consent page" is skipped: the authorize URL already carries the approval code,
            // exactly what the web's callback page receives after the redirect.
            guard let comps = URLComponents(string: start.authorizeUrl),
                  let code = comps.queryItems?.first(where: { $0.name == "code" })?.value else {
                connectError = t("connect.liveUnsupported")
                return
            }
            let q = comps.queryItems ?? []
            let body = CallbackRequest(
                code: code,
                subscriptionId: q.first(where: { $0.name == "subscription_id" })?.value ?? start.subscriptionId,
                state: q.first(where: { $0.name == "state" })?.value)
            let conn: Connection = try await api.post("/bank/callback", body)
            connection = conn
            fixTabForAccountType()
            dataChanged()
        } catch {
            connectError = t("connect.failed")
        }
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
        let path = href.split(separator: "#").first.map(String.init) ?? href
        switch path {
        case "/invoices": go(.business, [.ledger])
        case "/offers": go(.business, [.offers])
        case "/city": go(.business, [.city])
        case "/reports": go(.business, [.reports])
        case "/personal/save": go(.personal, [.save])
        case "/personal/invest": go(.personal, [.invest])
        case "/personal/offers": go(.personal, [.deals])
        case "/settings": tab = .settings
        case let p where p.hasPrefix("/personal"): go(.personal, [])
        default: go(.business, [])  // overview, cash flow, financing, agents, afford: the overview has them
        }
        showAssistant = false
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

    static let current: LaunchArgs = {
        let d = UserDefaults.standard  // -Key value arguments land in the argument domain
        return LaunchArgs(
            lang: d.string(forKey: "PyxisLang").flatMap(Lang.init(rawValue:)),
            baseURL: d.string(forKey: "PyxisBaseURL"),
            tab: d.string(forKey: "PyxisTab").flatMap(AppTab.init(rawValue:)),
            route: d.string(forKey: "PyxisRoute").flatMap(Route.init(rawValue:)),
            ask: d.string(forKey: "PyxisAsk"),
            scrollTo: d.string(forKey: "PyxisScrollTo"))
    }()
}
