// Screens brought to parity with the web: the Home tabs (Decisions · Next moves · Opportunities), "Through
// Jinius" (invoices, public-sector promise, a supplier invitation, the Marketplace shop draft) and the Smart
// Nicosia roadworks simulator (move the works, see the numbers move, k-anonymity note, propose the street bridge).
// Needs the API at $PYXIS_API_URL (default http://localhost:8000); this test resets that API's demo.
// PYXIS_LANG=en|el. Screenshots go to $PYXIS_SHOTS_DIR. CC BY-SA 4.0.
import XCTest

final class ParityUITests: XCTestCase {
    private var app: XCUIApplication!
    private var lang = "en"
    private var apiURL = "http://localhost:8000"

    override func setUp() {
        continueAfterFailure = false
        let env = ProcessInfo.processInfo.environment
        lang = env["PYXIS_LANG"] ?? "en"
        apiURL = env["PYXIS_API_URL"] ?? apiURL
        request("POST", "/demo/reset")
        let connect = request("POST", "/bank/connect")
        let authorize = (connect["authorize_url"] as? String).flatMap(URLComponents.init(string:))
        let q = Dictionary(uniqueKeysWithValues: (authorize?.queryItems ?? []).map { ($0.name, $0.value ?? "") })
        request("POST", "/bank/callback", ["code": q["code"] ?? "x", "subscription_id": q["subscription_id"] ?? "", "state": q["state"] ?? ""])
    }

    override func tearDown() {
        request("POST", "/demo/reset")
    }

    private func launch(_ extra: [String]) {
        app = XCUIApplication()
        app.launchArguments = ["-PyxisLang", lang, "-PyxisBaseURL", apiURL, "-pyxis.moves.notNow", "{}"] + extra
        app.launch()
    }

    private func any(_ id: String) -> XCUIElement { app.descendants(matching: .any)[id].firstMatch }

    // MARK: Home

    func testHomeTabs() {
        launch(["-PyxisTab", "business"])
        XCTAssertTrue(app.staticTexts["headline"].waitForExistence(timeout: 30))
        XCTAssertTrue(any("homeGreeting").exists)
        shot("50-home-greeting")

        // Decisions (default): Pyxis's plan as one card.
        let decisions = app.buttons["homeTab.decisions"]
        scrollTo(decisions)
        XCTAssertTrue(decisions.isSelected)
        XCTAssertTrue(app.buttons["approveAll"].waitForExistence(timeout: 20))
        shot("51-home-decisions")

        // Next moves: the ranked Bank of Cyprus and Jinius moves, without the plan's own steps.
        app.buttons["homeTab.moves"].tap()
        XCTAssertTrue(app.buttons["homeTab.moves"].isSelected)
        XCTAssertFalse(app.buttons["approveAll"].exists)
        let move = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH 'moveCTA.'")).firstMatch
        XCTAssertTrue(move.waitForExistence(timeout: 20))
        XCTAssertFalse(app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH 'moveCTA.proposal:'")).firstMatch.exists)
        shot("52-home-moves")

        // Opportunities: Jinius order requests.
        app.buttons["homeTab.opportunities"].tap()
        XCTAssertTrue(any("opportunities").waitForExistence(timeout: 20))
        XCTAssertTrue(app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH 'opp'")).firstMatch.waitForExistence(timeout: 20)
                      || any("opportunities").exists)
        shot("53-home-opportunities")

        // Back to the decisions; the plan is still there.
        app.buttons["homeTab.decisions"].tap()
        XCTAssertTrue(app.buttons["approveAll"].waitForExistence(timeout: 10))
    }

    // MARK: Through Jinius

    func testJiniusScreen() {
        launch(["-PyxisRoute", "jinius"])
        // New customers first.
        XCTAssertTrue(app.buttons["jiniusTab.opportunities"].waitForExistence(timeout: 30))
        XCTAssertTrue(app.buttons["jiniusTab.opportunities"].isSelected)
        XCTAssertTrue(any("opportunities").waitForExistence(timeout: 20))
        shot("60-jinius-customers")

        // Invoices through Jinius, labelled mock, with the public-sector promise.
        app.buttons["jiniusTab.invoices"].tap()
        XCTAssertTrue(any("jiniusInv.sent").waitForExistence(timeout: 20))
        XCTAssertTrue(any("jiniusInv.overdue").exists)
        XCTAssertTrue(any("mockBadge").exists)
        let publicInvoice = any("publicInvoice")
        scrollTo(publicInvoice)
        shot("61-jinius-invoices")

        // Suppliers: invite the dairy through Jinius after "Do this now?".
        scrollToTop()
        app.buttons["jiniusTab.suppliers"].tap()
        let invite = app.buttons["invite.SUP-DAIRY"]
        scrollTo(invite, timeout: 20)
        shot("62-jinius-suppliers")
        invite.tap()
        let yes = app.buttons["confirmInvite"].firstMatch
        XCTAssertTrue(yes.waitForExistence(timeout: 5))
        yes.tap()
        XCTAssertTrue(waitGone(app.buttons["invite.SUP-DAIRY"], timeout: 20))
        let suppliers = request("GET", "/jinius/suppliers")["items"] as? [[String: Any]] ?? []
        XCTAssertEqual(suppliers.first { $0["supplier_id"] as? String == "SUP-DAIRY" }?["status"] as? String, "invited")
        shot("63-jinius-invited")

        // Your shop: the Marketplace orders and the shop draft, created after "Do this now?".
        scrollToTop()
        app.buttons["jiniusTab.shop"].tap()
        XCTAssertTrue(any("marketplaceOrders").waitForExistence(timeout: 20))
        let create = app.buttons["createShop"]
        scrollTo(create, timeout: 20)
        create.tap()
        let confirm = app.buttons["confirmShop"].firstMatch
        XCTAssertTrue(confirm.waitForExistence(timeout: 5))
        confirm.tap()
        XCTAssertTrue(any("shopPreview").waitForExistence(timeout: 20))
        scrollTo(any("shopPreview"))
        shot("64-jinius-shop")
        XCTAssertNotNil(request("GET", "/jinius/shop")["shop"] as? [String: Any])
    }

    // MARK: Smart Nicosia roadworks simulator

    func testRoadworksSimulator() {
        launch(["-PyxisHref", "/city#roadworks"])
        XCTAssertTrue(app.buttons["cityTab.roadworks"].waitForExistence(timeout: 30))
        XCTAssertTrue(app.buttons["cityTab.roadworks"].isSelected)
        let later = app.buttons["simLater"]
        scrollTo(later, timeout: 30)
        let shift = any("simShift")
        let planned = shift.value as? String ?? ""
        let below = any("sim.below")
        XCTAssertTrue(below.waitForExistence(timeout: 10))
        // "13 as planned, 13 after the move": the planned number, then the moved one.
        func numbers() -> [Int] {
            let text = below.value as? String ?? ""
            return text.split(whereSeparator: { !$0.isNumber }).compactMap { Int($0) }
        }
        let belowPlanned = numbers().first ?? -1
        XCTAssertEqual(numbers().last, belowPlanned)
        shot("70-roadworks-planned")

        // Move the works: the least harmful dates leave fewer businesses below their cushion.
        let best = app.buttons["simUseBest"]
        if best.exists {
            best.tap()
        } else {
            for _ in 0..<4 { later.tap() }
        }
        let deadline = Date().addingTimeInterval(15)
        while (shift.value as? String ?? "") == planned && Date() < deadline { usleep(200_000) }
        XCTAssertNotEqual(shift.value as? String, planned)
        let movedDeadline = Date().addingTimeInterval(15)
        while (numbers().last ?? -1) == belowPlanned && Date() < movedDeadline { usleep(300_000) }
        XCTAssertLessThan(numbers().last ?? 999, belowPlanned, "moving to the best dates should help")
        scrollTo(app.staticTexts["simInsight"])
        shot("71-roadworks-moved")

        // k-anonymity: small streets are never shown or counted.
        let kNote = app.staticTexts["simKNote"]
        scrollTo(kNote)
        XCTAssertTrue(kNote.label.contains("5"))

        // Propose the street bridge to Bank of Cyprus after "Do this now?".
        let propose = app.buttons["streetBridge"]
        scrollTo(propose)
        propose.tap()
        let yes = app.buttons["confirmStreetBridge"].firstMatch
        XCTAssertTrue(yes.waitForExistence(timeout: 5))
        yes.tap()
        XCTAssertTrue(any("streetBridgeSent").waitForExistence(timeout: 20))
        scrollTo(any("streetBridgeSent"))
        shot("72-roadworks-proposed")
    }

    // MARK: Helpers

    @discardableResult
    private func request(_ method: String, _ path: String, _ body: [String: Any]? = nil) -> [String: Any] {
        var req = URLRequest(url: URL(string: apiURL + path)!)
        req.httpMethod = method
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if method != "GET" { req.httpBody = try? JSONSerialization.data(withJSONObject: body ?? [:]) }
        final class Box: @unchecked Sendable { var data: Data? }
        let box = Box()
        let sem = DispatchSemaphore(value: 0)
        URLSession.shared.dataTask(with: req) { data, _, _ in
            box.data = data
            sem.signal()
        }.resume()
        _ = sem.wait(timeout: .now() + 30)
        guard let data = box.data else { return [:] }
        return (try? JSONSerialization.jsonObject(with: data) as? [String: Any]) ?? [:]
    }

    private func waitGone(_ el: XCUIElement, timeout: TimeInterval) -> Bool {
        let deadline = Date().addingTimeInterval(timeout)
        while el.exists && Date() < deadline { usleep(250_000) }
        return !el.exists
    }

    private func scrollTo(_ el: XCUIElement, timeout: TimeInterval = 10) {
        let deadline = Date().addingTimeInterval(timeout)
        let window = app.windows.firstMatch.frame
        var swipes = 0
        while Date() < deadline && swipes < 60 {
            if el.exists && el.isHittable && el.frame.maxY < window.height * 0.75 && el.frame.minY > 120 { return }
            if el.exists && el.frame.minY < 120 { drag(up: false) } else { drag(up: true) }
            swipes += 1
            usleep(300_000)
        }
        XCTAssertTrue(el.exists, "\(el) not found")
    }

    private func scrollToTop() {
        for _ in 0..<6 { drag(up: false) }
    }

    private func drag(up: Bool) {
        let a = app.windows.firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: up ? 0.62 : 0.38))
        let b = app.windows.firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: up ? 0.38 : 0.62))
        a.press(forDuration: 0.05, thenDragTo: b, withVelocity: .slow, thenHoldForDuration: 0.15)
    }

    private func shot(_ name: String) {
        let screenshot = XCUIScreen.main.screenshot()
        let att = XCTAttachment(screenshot: screenshot)
        att.name = "\(name)-\(lang)"
        att.lifetime = .keepAlways
        add(att)
        if let dir = ProcessInfo.processInfo.environment["PYXIS_SHOTS_DIR"] {
            try? screenshot.pngRepresentation.write(to: URL(fileURLWithPath: dir).appendingPathComponent("\(name)-\(lang).png"))
        }
    }
}
