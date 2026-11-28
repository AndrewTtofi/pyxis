// Goal paths, Jinius picks, spending tips and Smart Nicosia everywhere: decoding of the fixtures (captured from a
// local API in mock mode, demo data only), the helpers the screens use, the web routes that open them, and the new
// strings in both languages. CC BY-SA 4.0.
import XCTest
@testable import Pyxis

final class PersonalExtrasTests: XCTestCase {
    private func load<T: Decodable>(_ name: String, as _: T.Type = T.self) throws -> T {
        let url = try XCTUnwrap(Bundle(for: Self.self).url(forResource: name, withExtension: "json"), "missing fixture \(name)")
        return try APIClient.decoder.decode(T.self, from: Data(contentsOf: url))
    }

    func testGoalPathSimple() throws {
        let p: GoalPath = try load("goal_path_simple")
        XCTAssertEqual(p.kind, "simple")
        XCTAssertEqual(p.leftCents, p.targetCents - p.savedCents)
        XCTAssertEqual(p.fit, "ok")
        XCTAssertEqual(p.reach.monthsSooner, 3)
        XCTAssertEqual(p.steps.map(\.id), ["save", "free_up", "boc"])
        XCTAssertEqual(p.steps.filter { $0.status == "next" }.count, 1, "one step is next")
        let save = try XCTUnwrap(p.steps.first)
        XCTAssertEqual(save.who, "boc")
        XCTAssertEqual(save.action?.kind, "post")
        XCTAssertEqual(save.action?.path, "/personal/goals/\(p.goalId)/standing-order")
        // The action body goes back to the API as it came (snake_case keys are not converted).
        let body = try XCTUnwrap(save.action?.body)
        XCTAssertEqual(body["amount_cents"]?.int, 22500)
        let sent = String(decoding: try JSONEncoder().encode(body), as: UTF8.self)
        XCTAssertTrue(sent.contains("\"amount_cents\":22500"), sent)
        let free = p.steps[1]
        XCTAssertEqual(free.partner, "jinius")
        XCTAssertFalse(free.cuts?.isEmpty ?? true)
        XCTAssertTrue(free.cuts?.allSatisfy { $0.status == "open" || $0.status == "taken" } ?? false)
        XCTAssertTrue(p.steps[2].optional)
        XCTAssertEqual(p.steps[2].action?.kind, "link")
    }

    func testGoalPathBigGoal() throws {
        let p: GoalPath = try load("goal_path_home")
        XCTAssertEqual(p.kind, "mortgage")
        XCTAssertEqual(p.steps.map(\.id), ["save", "free_up", "jinius", "boc"])
        let jinius = p.steps[2]
        XCTAssertEqual(jinius.who, "jinius")
        XCTAssertEqual(jinius.action?.kind, "jinius")
        XCTAssertNotNil(jinius.action?.query)
        XCTAssertTrue(p.steps[3].action?.href?.hasPrefix("/personal/loans?") ?? false)
    }

    func testPicks() throws {
        let p: PersonalPicks = try load("personal_picks")
        XCTAssertEqual(p.interests.first?.key, "fitness")
        XCTAssertNotNil(p.interests.first?.note, "the unused gym has a note")
        XCTAssertFalse(p.items.isEmpty)
        XCTAssertTrue(p.items.allSatisfy { $0.interest != nil && $0.why != nil })
        XCTAssertEqual(p.items.first?.id, "jm-fit-towel")
        // Two per interest at the start.
        XCTAssertEqual(p.items.prefix(2).compactMap(\.interest), ["fitness", "fitness"])
    }

    @MainActor
    func testStablePicks() throws {
        let p: PersonalPicks = try load("personal_picks")
        let first = Array(p.items.prefix(3))
        // The first pick was ordered: the API leaves it out, the screen keeps it (showing "Ordered").
        let fresh = Array(p.items.dropFirst())
        let shown = PicksForYou.stable(first, fresh)
        XCTAssertEqual(shown.first?.id, p.items.first?.id)
        XCTAssertEqual(shown.count, p.items.count)
        XCTAssertEqual(Set(shown.map(\.id)).count, shown.count, "no duplicates")
    }

    func testTips() throws {
        let tips: [SpendingTip] = try load("personal_tips")
        XCTAssertTrue(tips.contains { $0.id == "tip-eating-goal" && $0.action.type == "do" && $0.action.confirm != nil })
        XCTAssertTrue(tips.contains { $0.action.type == "link" && $0.action.href == "/personal/offers#picks" })
        let hints = SpendingTip.hints(tips, Strings(.en))
        XCTAssertEqual(hints["subscriptions"], "2 unused: €660 a year")
        // One hint per category: the first open tip (eating out has two).
        XCTAssertEqual(hints["eating_out"], tips.first { $0.category == "eating_out" }?.hint)
        XCTAssertEqual(SpendingTip.hints(tips, Strings(.el))["subscriptions"], "2 αχρησιμοποίητες: 660 € τον χρόνο")
        XCTAssertEqual(SpendingTip.visible(tips).count, tips.filter { $0.status != "dismissed" }.count)
    }

    @MainActor
    func testCityPrepAndBands() throws {
        let prep: CityPrep = try load("city_prep")
        XCTAssertTrue(prep.headline?.hasPrefix("Nicosia:") ?? false)
        XCTAssertEqual(Set(prep.tips.map(\.kind)), ["stock", "staff", "delivery"])
        let f: Forecast = try load("forecast_signals")
        let signals = try XCTUnwrap(f.signals)
        let first = try XCTUnwrap(f.points.first?.date), last = try XCTUnwrap(f.points.last?.date)
        let bands = ForecastChart.cityBands(signals, first: first, last: last)
        XCTAssertFalse(bands.isEmpty)
        XCTAssertTrue(bands.allSatisfy { $0.x1 >= first && $0.x2 <= last && $0.x1 <= $0.x2 })
        // An event past the chart is left out; one that starts before it is clamped.
        let clamped = ForecastChart.cityBands(signals, first: "2026-12-10", last: "2026-12-20")
        XCTAssertEqual(clamped.map(\.id), ["xmas-market-2026"])
        XCTAssertEqual(clamped.first?.x1, "2026-12-10")
        XCTAssertEqual(CityForecastNote.pct(0.18), "+18%")
        XCTAssertEqual(CityForecastNote.pct(-0.072), "−7%")
    }

    func testResident() throws {
        let r: Resident = try load("city_resident_el")
        XCTAssertEqual(Set(r.cards.map(\.kind)), ["fees", "parking", "route", "events", "transport", "local"])
        let fee = try XCTUnwrap(r.cards.first { $0.action == "pay_fee" })
        XCTAssertNotNil(fee.targetId)
        XCTAssertNotNil(r.feesNextDue)
        let local = try XCTUnwrap(r.cards.first { $0.action == "order_local" })
        XCTAssertTrue(r.shops.contains { $0.id == local.targetId })
        XCTAssertFalse(r.weekend.isEmpty)
        XCTAssertEqual(r.parking.carParkCentsPerHour * 2, r.parking.streetCentsPerHour, "half the price")
    }

    @MainActor
    func testRoutes() {
        let app = AppModel()
        app.profile = nil
        app.navigate(href: "/personal/goals/path?goal=7")
        XCTAssertEqual(app.goalPathId, 7)
        XCTAssertEqual(app.personalPath, [.goalPath])
        XCTAssertEqual(app.tab, .personal)
        // From Save, the path is pushed on top.
        app.personalPath = [.save]
        app.openGoalPath(1)
        XCTAssertEqual(app.personalPath, [.save, .goalPath])
        app.navigate(href: "/personal/offers#picks")
        XCTAssertEqual(app.personalPath, [.deals])
        XCTAssertEqual(app.tabRequest["offers"], "picks")
        app.navigate(href: "/personal/spending")
        XCTAssertEqual(app.personalPath, [.spending])
        app.navigate(href: "/personal/transactions")
        XCTAssertEqual(app.personalPath, [.personalAllTransactions])
        app.navigate(href: "/personal/city#weekend")
        XCTAssertEqual(app.personalPath, [.yourCity])
        XCTAssertEqual(app.tabRequest["yourCity"], "weekend")
        app.navigate(href: "/city")
        XCTAssertEqual(app.businessPath, [.city], "a business opens its street")
        app.navigate(href: "/#city")
        XCTAssertEqual(app.tabRequest["home"], "city")
        XCTAssertEqual(AppModel.yourCityTab("fees"), "fees")
        XCTAssertEqual(AppModel.offersTab("save"), "save")
    }

    func testStrings() {
        let en = Strings(.en), el = Strings(.el)
        for key in ["path.cta", "path.nav", "path.with", "path.without", "picks.tab", "picks.title", "tips.title",
                    "cityLife.home.tab", "cityLife.p.title", "cityLife.p.tab.weekend", "cityLife.prep.stockTitle",
                    "p.spending.title", "nav.p.city", "offers.tabs.save"] {
            XCTAssertNotEqual(en(key), key)
            XCTAssertNotEqual(el(key), key)
            XCTAssertNotEqual(en(key), el(key), key)
        }
        XCTAssertEqual(en("path.title", "Summer in Crete"), "Your path to Summer in Crete")
        XCTAssertEqual(en("path.steps", "1", "3"), "1 of 3 steps done")
        XCTAssertEqual(en("cityLife.chart.item", "Christmas market", "+18%", "4 Dec–24 Dec"), "Christmas market +18% (4 Dec–24 Dec)")
        XCTAssertEqual(el("tips.hint", "x"), "Pyxis: x")
        XCTAssertTrue(en("cityLife.p.parking", "€5.83", "3", "Tripoli Bastion", "€0.75", "€1.50", "5")
            .contains("Tripoli Bastion costs about €0.75 an hour instead of €1.50, 5 minutes"))
        XCTAssertNotEqual(el("connect.notConnected.title"), "connect.notConnected.title")
        XCTAssertTrue(en("connect.tickAll").contains("tick all your accounts"))
    }

    /// 409 "No active bank connection" becomes the calm connect prompt (and makes the app re-check), nothing else.
    func testNotConnectedDetection() {
        XCTAssertTrue(APIError(status: 409, detail: "No active bank connection").isNotConnected)
        XCTAssertFalse(APIError(status: 409, detail: "Already decided").isNotConnected)
        XCTAssertFalse(APIError(status: 500, detail: "No active bank connection").isNotConnected)
        XCTAssertTrue(APIError.isNotConnected(APIError(status: 409, detail: "No active bank connection")))
        XCTAssertFalse(APIError.isNotConnected(URLError(.timedOut)))
        // The loaders keep only the text (error.localizedDescription).
        let e: Error = APIError(status: 409, detail: "No active bank connection")
        XCTAssertTrue(APIError.isNotConnected(message: e.localizedDescription))
        XCTAssertFalse(APIError.isNotConnected(message: "The request timed out."))
        XCTAssertEqual(APIClient.detail(from: Data(#"{"detail":"No active bank connection"}"#.utf8)), APIError.notConnectedDetail)
    }
}
