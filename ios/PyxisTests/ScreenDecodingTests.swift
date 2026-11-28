// Decodes the cash flow, agents, brief, alerts, activity, afford, import and transactions fixtures (captured
// from the local API in mock mode), and checks the helpers those screens use. CC BY-SA 4.0.
import XCTest
@testable import Pyxis

final class ScreenDecodingTests: XCTestCase {
    private func load<T: Decodable>(_ name: String, as _: T.Type = T.self) throws -> T {
        let url = try XCTUnwrap(Bundle(for: Self.self).url(forResource: name, withExtension: "json"), "missing fixture \(name)")
        return try APIClient.decoder.decode(T.self, from: Data(contentsOf: url))
    }

    func testCashflow() throws {
        let c: Cashflow = try load("cashflow")
        XCTAssertEqual(c.summary.gapCents, 460_713)
        XCTAssertEqual(c.summary.firstNegativeDate, "2027-02-12")
        XCTAssertGreaterThan(c.events.count, 10)  // enough for paging
        XCTAssertEqual(c.weeks.count, 14)
        XCTAssertFalse(c.invoices.isEmpty)
        XCTAssertFalse(c.bills.isEmpty)
    }

    func testAgents() throws {
        let s: AgentsSummary = try load("agents_summary")
        XCTAssertEqual(s.agents.map(\.agent).sorted(), ["collections", "compliance", "financing", "payments", "procurement"].sorted())
        let h: [HistoryProposal] = try load("agents_history")
        XCTAssertFalse(h.isEmpty)
        let m: [AgentMessage] = try load("agents_messages")
        XCTAssertTrue(m.allSatisfy { $0.to?.hasSuffix(".example") ?? true })
    }

    func testBriefAlertsAudit() throws {
        let b: Brief = try load("brief_el")
        XCTAssertEqual(b.lang, "el")
        XCTAssertFalse(b.sections.isEmpty)
        XCTAssertEqual(b.weeks.count, 3)
        let a: AlertsResponse = try load("alerts")
        XCTAssertTrue(a.alerts.contains { $0.kind == "shortfall" && $0.severity == "critical" })
        let log: [AuditEntry] = try load("audit")
        XCTAssertFalse(log.isEmpty)
        XCTAssertNotNil(log.first?.summaryEl)
    }

    func testAffordImportTransactions() throws {
        let a: AffordAnswer = try load("afford")
        XCTAssertTrue(["yes", "tight", "no"].contains(a.verdict))
        XCTAssertFalse(a.points.isEmpty)
        let p: ImportPreview = try load("import_preview")
        XCTAssertTrue(p.looksLikeBoc)
        XCTAssertEqual(p.format, "csv")
        XCTAssertEqual(p.rowCount, 311)
        let s: ImportStatus = try load("import_status")
        XCTAssertEqual(s.business.source, "demo")
        let tx: [PersonalTransaction] = try load("personal_transactions")
        XCTAssertEqual(tx.count, 30)
    }

    func testParseEuros() {
        XCTAssertEqual(Fmt.parseEuros("6500"), 650_000)
        XCTAssertEqual(Fmt.parseEuros("6.500"), 650_000)
        XCTAssertEqual(Fmt.parseEuros("6.500,00"), 650_000)
        XCTAssertEqual(Fmt.parseEuros("6,500.50"), 650_050)
        XCTAssertEqual(Fmt.parseEuros("12,5"), 1_250)
        XCTAssertEqual(Fmt.parseEuros("€ 120"), 12_000)
        XCTAssertNil(Fmt.parseEuros("0"))
        XCTAssertNil(Fmt.parseEuros("abc"))
    }

    func testISODay() throws {
        let d = try XCTUnwrap(Fmt.day("2027-01-15"))
        XCTAssertEqual(Fmt.iso(d), "2027-01-15")
    }

    func testNewStringsBothLanguages() {
        let en = Strings(.en)
        let el = Strings(.el)
        XCTAssertEqual(en("list.showMore", "5"), "Show 5 more")
        XCTAssertEqual(en("list.range", "1", "10", "78"), "1–10 of 78")
        XCTAssertNotEqual(el("cashflow.title"), "cashflow.title")
        XCTAssertNotEqual(el("ios.import.sample"), en("ios.import.sample"))
        XCTAssertEqual(en("cashflow.summary.ok", "€1,000", "12 Feb"), "You stay above zero for the next 90 days. The lowest point is €1,000 on 12 Feb.")
    }

    @MainActor
    func testAssistantRoutesMapToNativeScreens() {
        let app = AppModel()
        app.profile = nil
        let cases: [(String, AppTab, [Route])] = [
            ("/cashflow", .business, [.cashflow]), ("/agents", .business, [.agents]), ("/afford", .business, [.afford]),
            ("/city", .business, [.city]), ("/offers", .business, [.offers]), ("/import", .business, [.importer]),
            ("/brief", .business, [.brief]), ("/invoices", .business, [.ledger]),
        ]
        for (href, tab, path) in cases {
            app.tab = .business
            app.navigate(href: href)
            XCTAssertEqual(app.tab, tab, href)
            XCTAssertEqual(app.businessPath, path, href)
        }
        app.navigate(href: "/financing#grow")
        XCTAssertEqual(app.businessPath, [])
        // The overview shows the bridge offer and "Now grow" in its single "next step" slot.
        XCTAssertEqual(app.scrollTarget, "decision")
        app.navigate(href: "/personal/transactions")
        XCTAssertEqual(app.tab, .personal)
        XCTAssertEqual(app.personalPath, [.personalAllTransactions])  // the web page is now All transactions
    }
}
