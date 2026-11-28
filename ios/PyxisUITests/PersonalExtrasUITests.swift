// The step-by-step path to a goal (save with Bank of Cyprus, free up money, the Jinius step), Jinius picks and
// spending tips, and Smart Nicosia everywhere (the business Home's Nicosia tab, chart note, inventory and staff
// tips; the resident's Your city with a local order). Needs the API at $PYXIS_API_URL and resets that API's demo,
// so it is skipped when the variable is not set. PYXIS_LANG=en|el. Screenshots go to $PYXIS_SHOTS_DIR.
// CC BY-SA 4.0.
import XCTest

final class PersonalExtrasUITests: XCTestCase {
    private var app: XCUIApplication!
    private var lang = "en"
    private var apiURL = ""

    override func setUpWithError() throws {
        continueAfterFailure = false
        let env = ProcessInfo.processInfo.environment
        lang = env["PYXIS_LANG"] ?? "en"
        guard let url = env["PYXIS_API_URL"], !url.isEmpty else {
            throw XCTSkip("Set PYXIS_API_URL to an API this test may reset")
        }
        apiURL = url
        request("POST", "/demo/reset")
        let connect = request("POST", "/bank/connect")
        let authorize = (connect["authorize_url"] as? String).flatMap(URLComponents.init(string:))
        let q = Dictionary(uniqueKeysWithValues: (authorize?.queryItems ?? []).map { ($0.name, $0.value ?? "") })
        request("POST", "/bank/callback", ["code": q["code"] ?? "x", "subscription_id": q["subscription_id"] ?? "", "state": q["state"] ?? ""])
    }

    override func tearDown() {
        if !apiURL.isEmpty { request("POST", "/demo/reset") }
    }

    private func launch(_ extra: [String]) {
        app = XCUIApplication()
        app.launchArguments = ["-PyxisLang", lang, "-PyxisBaseURL", apiURL, "-pyxis.moves.notNow", "{}"] + extra
        app.launch()
    }

    private func any(_ id: String) -> XCUIElement { app.descendants(matching: .any)[id].firstMatch }

    // MARK: Goal paths

    func testGoalPath() {
        // From Save: "See your step-by-step path" under the savings goal.
        launch(["-PyxisTab", "personal", "-PyxisRoute", "save"])
        let link = app.buttons["pathLink.1"]
        scrollTo(link, timeout: 30)
        shot("80-save-path-link")
        link.tap()
        XCTAssertTrue(any("pathHeadline").waitForExistence(timeout: 20))
        XCTAssertTrue(any("pathWithout").exists && any("pathWith").exists)
        shot("81-path")

        // Step 1 is next and open: Bank of Cyprus saves every month, after "Do this now?".
        let save = app.buttons["pathAction.save"]
        scrollTo(save)
        shot("82-path-step1")
        save.tap()
        let yes = app.buttons["confirmPath"].firstMatch
        XCTAssertTrue(yes.waitForExistence(timeout: 5))
        shot("83-path-confirm")
        yes.tap()
        XCTAssertTrue(waitGone(save, timeout: 15))
        var path = request("GET", "/personal/goals/1/path")
        XCTAssertEqual(path["done"] as? Int, 1)

        // Step 2 opens by itself: the cuts Pyxis and Jinius found, then one button.
        let free = app.buttons["pathAction.free_up"]
        scrollTo(free, timeout: 15)
        XCTAssertTrue(any("pathCuts").exists)
        shot("84-path-step2")
        free.tap()
        XCTAssertTrue(yes.waitForExistence(timeout: 5))
        yes.tap()
        XCTAssertTrue(waitGone(free, timeout: 15))
        path = request("GET", "/personal/goals/1/path")
        XCTAssertEqual(path["done"] as? Int, 2)
        scrollToTop()
        shot("85-path-done")
    }

    func testBigGoalPathJinius() {
        let goal = request("POST", "/personal/goals/big", ["template": "home", "price_cents": 25_000_000, "place": "Strovolos"])
        let id = goal["id"] as? Int ?? 2
        launch(["-PyxisHref", "/personal/goals/path?goal=\(id)"])
        XCTAssertTrue(any("pathHeadline").waitForExistence(timeout: 30))
        shot("86-path-home")
        let header = any("pathStepHeader.jinius")
        scrollTo(header, timeout: 40)
        header.tap()
        let jinius = app.buttons["pathAction.jinius"]
        scrollTo(jinius)
        jinius.tap()
        let listing = app.descendants(matching: .any).matching(NSPredicate(format: "identifier BEGINSWITH 'listing.'")).firstMatch
        XCTAssertTrue(listing.waitForExistence(timeout: 20))
        scrollTo(listing)
        shot("87-path-jinius")
    }

    // MARK: Picks and tips

    func testPicksAndTips() {
        launch(["-PyxisHref", "/personal/offers#picks"])
        XCTAssertTrue(app.buttons["offersTab.picks"].waitForExistence(timeout: 30))
        let towel = app.buttons["buy.jm-fit-towel"]
        XCTAssertTrue(towel.waitForExistence(timeout: 20))
        XCTAssertTrue(any("pickWhy").exists)
        shot("88-picks")
        app.buttons["picksFilter.fitness"].tap()
        XCTAssertTrue(any("picksNote").waitForExistence(timeout: 5))
        shot("89-picks-fitness")
        scrollTo(towel)
        towel.tap()
        let confirm = app.buttons["confirmPurchase"].firstMatch
        XCTAssertTrue(confirm.waitForExistence(timeout: 5))
        confirm.tap()
        // The pick stays on screen as ordered (the API leaves it out of the next refresh).
        XCTAssertTrue(any("ordered.jm-fit-towel").waitForExistence(timeout: 20))
        shot("90-picks-ordered")

        // Spending: a hint under the bars and one tip card at a time.
        app.terminate()
        launch(["-PyxisHref", "/personal/spending"])
        XCTAssertTrue(any("hint.subscriptions").waitForExistence(timeout: 30))
        shot("91-spending")
        for id in ["tip-subs-unused", "tip-swap-groceries"] {
            let notNow = app.buttons["tipNotNow.\(id)"]
            scrollTo(notNow, timeout: 20)
            notNow.tap()
            XCTAssertTrue(waitGone(notNow, timeout: 15))
        }
        let eat = app.buttons["tipPrimary.tip-eating-goal"]
        scrollTo(eat, timeout: 20)
        shot("92-spending-tip")
        eat.tap()
        let yes = app.buttons["confirmTip"].firstMatch
        XCTAssertTrue(yes.waitForExistence(timeout: 5))
        yes.tap()
        XCTAssertTrue(waitGone(eat, timeout: 15))
        shot("93-spending-tip-done")
        let tips = requestArray("GET", "/personal/tips")
        XCTAssertEqual(tips.first { $0["id"] as? String == "tip-eating-goal" }?["status"] as? String, "approved")

        // Personal Home: On Jinius, then Your city.
        app.terminate()
        launch(["-PyxisTab", "personal"])
        let picksTab = app.buttons["pHomeTab.picks"]
        scrollTo(picksTab, timeout: 30)
        XCTAssertTrue(any("picksTeaser").waitForExistence(timeout: 20))
        shot("94-home-picks")
        app.buttons["pHomeTab.city"].tap()
        XCTAssertTrue(any("homeCity").waitForExistence(timeout: 20))
        shot("95-home-city")
    }

    // MARK: Smart Nicosia

    func testYourCity() {
        launch(["-PyxisHref", "/personal/city"])
        XCTAssertTrue(any("residentHeadline").waitForExistence(timeout: 30))
        shot("96-city-foryou")
        for tab in ["weekend", "route"] {
            let b = app.buttons["cityLifeTab.\(tab)"]
            scrollTo(b)
            b.tap()
            usleep(600_000)
            shot("97-city-\(tab)")
        }
        let local = app.buttons["cityLifeTab.local"]
        scrollTo(local)
        local.tap()
        let order = app.buttons["localOrder.local-laiki-grocer"]
        scrollTo(order, timeout: 15)
        shot("98-city-local")
        order.tap()
        let yes = app.buttons["confirmLocal"].firstMatch
        XCTAssertTrue(yes.waitForExistence(timeout: 5))
        yes.tap()
        XCTAssertTrue(waitGone(order, timeout: 15))
        let r = request("GET", "/city/resident?lang=en")
        let shops = r["shops"] as? [[String: Any]] ?? []
        XCTAssertEqual(shops.first { $0["id"] as? String == "local-laiki-grocer" }?["ordered"] as? Bool, true)
        let fees = app.buttons["cityLifeTab.fees"]
        scrollTo(fees)
        fees.tap()
        XCTAssertTrue(any("oweTotal").waitForExistence(timeout: 20))
        shot("99-city-fees")
    }

    func testBusinessCity() {
        launch(["-PyxisTab", "business", "-PyxisHomeTab", "city"])
        let line = any("homeCityLine")
        XCTAssertTrue(line.waitForExistence(timeout: 30))
        scrollTo(line)
        shot("100-home-nicosia")
        let note = any("forecastCityNote")
        scrollTo(note, timeout: 20)
        shot("101-chart-city")

        app.terminate()
        launch(["-PyxisRoute", "inventory"])
        let more = app.buttons["inventoryCity"].firstMatch
        XCTAssertTrue(more.waitForExistence(timeout: 30))
        more.tap()
        XCTAssertTrue(any("inventoryCityTips").waitForExistence(timeout: 20))
        shot("102-inventory-city")

        app.terminate()
        launch(["-PyxisRoute", "staff"])
        let staff = any("staffCityTips")
        XCTAssertTrue(staff.waitForExistence(timeout: 30))
        scrollTo(staff)
        shot("103-staff-city")
    }

    // MARK: All transactions

    func testAllTransactions() {
        // Business: Cash flow → Activity → See all transactions.
        launch(["-PyxisHref", "/cashflow#activity"])
        let seeAll = any("seeAllTransactions")
        XCTAssertTrue(seeAll.waitForExistence(timeout: 30))
        seeAll.tap()
        let suppliers = app.buttons["txType.expenses"]
        XCTAssertTrue(suppliers.waitForExistence(timeout: 20))
        shot("104-tx-all")
        suppliers.tap()
        let rows = app.descendants(matching: .any).matching(NSPredicate(format: "identifier BEGINSWITH 'txRow.'"))
        XCTAssertTrue(rows.firstMatch.waitForExistence(timeout: 15))
        shot("105-tx-suppliers")
        app.buttons["txMore"].tap()
        XCTAssertTrue(app.buttons["txFilterApply"].waitForExistence(timeout: 5))
        shot("106-tx-more")
        app.buttons["txFilterApply"].tap()

        // Change a category, always for this name; then Undo.
        let row = rows.firstMatch
        scrollTo(row)
        row.tap()
        let picker = app.buttons["txEditCategory"]
        XCTAssertTrue(picker.waitForExistence(timeout: 5))
        shot("107-tx-edit")
        picker.tap()
        let card = app.buttons[lang == "el" ? "Πληρωμές με κάρτα" : "Card payments"].firstMatch
        XCTAssertTrue(card.waitForExistence(timeout: 5))
        card.tap()
        let always = app.switches["txEditAlways"]
        XCTAssertTrue(always.waitForExistence(timeout: 5))
        always.switches.firstMatch.tap()
        app.buttons["txEditSave"].tap()
        XCTAssertTrue(any("txNotice").waitForExistence(timeout: 15))
        shot("108-tx-saved")
        let rules = requestArray("GET", "/transactions/rules?workspace=business")
        XCTAssertEqual(rules.count, 1)
        app.buttons["txUndo"].tap()
        let deadline = Date().addingTimeInterval(10)
        while !requestArray("GET", "/transactions/rules?workspace=business").isEmpty && Date() < deadline { usleep(300_000) }
        XCTAssertTrue(requestArray("GET", "/transactions/rules?workspace=business").isEmpty, "Undo removes the rule")

        // Personal: Spending → All payments → See all transactions.
        app.terminate()
        launch(["-PyxisHref", "/personal/spending"])
        let list = app.buttons["spendingTab.list"]
        XCTAssertTrue(list.waitForExistence(timeout: 30))
        list.tap()
        let seeAllP = any("seeAllTransactions")
        XCTAssertTrue(seeAllP.waitForExistence(timeout: 10))
        seeAllP.tap()
        XCTAssertTrue(app.buttons["txType.everyday"].waitForExistence(timeout: 20))
        shot("109-tx-personal")
    }

    // MARK: Helpers

    @discardableResult
    private func request(_ method: String, _ path: String, _ body: [String: Any]? = nil) -> [String: Any] {
        (try? JSONSerialization.jsonObject(with: raw(method, path, body)) as? [String: Any]) ?? [:]
    }

    private func requestArray(_ method: String, _ path: String) -> [[String: Any]] {
        (try? JSONSerialization.jsonObject(with: raw(method, path, nil)) as? [[String: Any]]) ?? []
    }

    private func raw(_ method: String, _ path: String, _ body: [String: Any]?) -> Data {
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
        return box.data ?? Data()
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
