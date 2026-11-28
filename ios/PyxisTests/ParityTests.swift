// The screens brought to parity with the web: decoding of the Jinius hub, Smart Nicosia extras and growth plan
// fixtures (captured from the local API in mock mode, demo data only), the web routes with anchors that open a
// tab, the Home greeting, and the new strings in both languages. CC BY-SA 4.0.
import XCTest
@testable import Pyxis

final class ParityTests: XCTestCase {
    private func load<T: Decodable>(_ name: String, as _: T.Type = T.self) throws -> T {
        let url = try XCTUnwrap(Bundle(for: Self.self).url(forResource: name, withExtension: "json"), "missing fixture \(name)")
        return try APIClient.decoder.decode(T.self, from: Data(contentsOf: url))
    }

    func testJiniusHub() throws {
        let a: JiniusActivity = try load("jinius_activity")
        XCTAssertEqual(a.publicSector.payDays, 20)
        XCTAssertFalse(a.publicSector.invoices.isEmpty)
        XCTAssertGreaterThanOrEqual(a.invoices.sent, a.invoices.paid)
        let s: JiniusSuppliers = try load("jinius_suppliers")
        XCTAssertTrue(s.items.contains { $0.status == "proposed" })
        XCTAssertTrue(s.items.allSatisfy { $0.email?.hasSuffix(".example") ?? true })
        let shop: JiniusShop = try load("jinius_shop")
        XCTAssertNil(shop.shop)
        XCTAssertEqual(shop.draft.products.count, 5)
    }

    func testCityExtras() throws {
        let f: CityFees = try load("city_fees")
        XCTAssertEqual(f.totalCents, f.items.reduce(0) { $0 + $1.amountCents })
        let r: Roadworks = try load("city_roadworks")
        XCTAssertEqual(r.kMin, 5)
        XCTAssertTrue(r.streets.allSatisfy { $0.businesses >= r.kMin }, "k-anonymity: no street under k")
        XCTAssertLessThanOrEqual(r.best.belowBuffer, r.planned.belowBuffer)
        XCTAssertNotNil(r.shopOffer)
        let w: CityWeather = try load("city_weather")
        XCTAssertEqual(w.days.count, 5)
        let p: ParkingPricing = try load("city_parking_el")
        XCTAssertFalse(p.areas.isEmpty)
        let g: GrowthPlan = try load("growth_plan")
        XCTAssertEqual(g.levers.map(\.id).prefix(3), ["oven", "marketplace", "suppliers"])
        XCTAssertGreaterThan(g.loan.amountCents, 0)
    }

    @MainActor
    func testAnchorsOpenTabs() {
        let app = AppModel()
        app.profile = nil
        app.navigate(href: "/jinius")
        XCTAssertEqual(app.businessPath, [.jinius])
        app.navigate(href: "/jinius#shop")
        XCTAssertEqual(app.tabRequest["jinius"], "shop")
        app.navigate(href: "/city#roadworks")
        XCTAssertEqual(app.businessPath, [.city])
        XCTAssertEqual(app.tabRequest["city"], "roadworks")
        app.navigate(href: "/city#owe")
        XCTAssertEqual(app.tabRequest["city"], "owe")
        app.navigate(href: "/cashflow#grow")
        XCTAssertEqual(app.businessPath, [.cashflow])
        XCTAssertEqual(app.tabRequest["cashflow"], "grow")
        app.navigate(href: "/cashflow?tab=activity")
        XCTAssertEqual(app.tabRequest["cashflow"], "activity")
        app.navigate(href: "/cashflow#whatifs")
        XCTAssertEqual(app.tabRequest["cashflow"], "payments")
        XCTAssertEqual(app.tabRequest["cashflowScenario"], "open")
        app.navigate(href: "/#moves")
        XCTAssertEqual(app.businessPath, [])
        XCTAssertEqual(app.tabRequest["home"], "moves")
    }

    @MainActor
    func testGreeting() {
        let app = AppModel()
        app.lang = .el
        XCTAssertEqual(Greeting.localName(app, "Maria Georgiou"), "Μαρία")
        XCTAssertEqual(Greeting.localName(app, "Eleni Ioannou"), "Eleni")
        XCTAssertEqual(Greeting.localName(app, ""), "")
        XCTAssertTrue(Greeting.longDay("2026-11-27", .el).hasPrefix("Παρασκευή"))
        app.lang = .en
        XCTAssertEqual(Greeting.localName(app, "Maria Georgiou"), "Maria")
        XCTAssertEqual(Greeting.longDay("2026-11-27", .en), "Friday, 27 November")
        let g = Greeting.text(app, name: "")
        XCTAssertTrue(["Good morning.", "Good afternoon.", "Good evening."].contains(g), g)
    }

    func testStrings() {
        let en = Strings(.en), el = Strings(.el)
        for key in ["jinius.page.title", "city.tabs.roadworks", "cashflow.tabs.grow", "moves.tab.decisions",
                    "city.sim.row.below", "financing.grow.apply", "home.briefing"] {
            XCTAssertNotEqual(en(key), key)
            XCTAssertNotEqual(el(key), key)
            XCTAssertNotEqual(en(key), el(key), key)
        }
        XCTAssertEqual(en("cashflow.whatif.disclosure"), "Test a scenario")
        XCTAssertEqual(el("cashflow.whatif.disclosure"), "Δοκιμάστε ένα σενάριο")
        XCTAssertEqual(en("city.shopBridge.rate", "6.9"), "Interest rate: 6.9% a year (indicative).")
        XCTAssertEqual(en("city.owe.confirmBoc", "€120", "Nicosia Municipality", "CY•• 7600", "30 September 2027"),
                       "Schedule €120 to Nicosia Municipality (CY•• 7600) from your Bank of Cyprus account on 30 September 2027? It is recorded in the audit log.")
        XCTAssertTrue(el("city.sim.row.below").contains("μαξιλάρι"))  // plain words: safety cushion
    }

    /// The assistant's buttons may only call the allow-listed endpoints, with POST (as on the web).
    func testAssistantActionAllowList() {
        XCTAssertTrue(ChatAction.isAllowed(method: "POST", path: "/proposals/12/approve"))
        XCTAssertTrue(ChatAction.isAllowed(method: "post", path: "/banking/payroll/2026-12-31"))
        XCTAssertTrue(ChatAction.isAllowed(method: "POST", path: "/personal/bills/eac-2026-12/pay"))
        XCTAssertFalse(ChatAction.isAllowed(method: "POST", path: "/demo/reset"))
        XCTAssertFalse(ChatAction.isAllowed(method: "DELETE", path: "/bank/connection"))
        XCTAssertFalse(ChatAction.isAllowed(method: "GET", path: "/proposals/12/approve"))
        XCTAssertFalse(ChatAction.isAllowed(method: "POST", path: "/proposals/12/approve?x=1"))
    }
}
