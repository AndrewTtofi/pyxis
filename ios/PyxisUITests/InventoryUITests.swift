// Inventory: the three tabs, a need's main action (a Jinius Tenders quote request for the stock that runs out
// first), and a screenshot of each tab. Needs the API on $PYXIS_API (default http://localhost:8000) with demo
// data; the test resets the demo, connects through the API, and resets again at the end. Screenshots go to $PYXIS_SHOTS_DIR. CC BY-SA 4.0.
import XCTest

final class InventoryUITests: XCTestCase {
    private var app: XCUIApplication!
    private var lang = "en"
    private var api = "http://localhost:8000"

    override func setUp() {
        continueAfterFailure = false
        let env = ProcessInfo.processInfo.environment
        lang = env["PYXIS_LANG"] ?? "en"
        api = env["PYXIS_API_URL"] ?? env["PYXIS_API"] ?? api
        reset()
        connectViaAPI()
    }

    override func tearDown() { reset() }

    /// Connect the demo bank through the API (as the web tests do), so the app opens straight on Inventory.
    private func connectViaAPI() {
        let connected = expectation(description: "connect")
        var req = URLRequest(url: URL(string: "\(api)/bank/connect")!)
        req.httpMethod = "POST"
        URLSession.shared.dataTask(with: req) { data, _, _ in
            guard let data, let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let auth = obj["authorize_url"] as? String,
                  let items = URLComponents(string: auth)?.queryItems else { connected.fulfill(); return }
            var body: [String: String] = [:]
            for k in ["code", "subscription_id", "state"] { body[k] = items.first { $0.name == k }?.value ?? "" }
            var cb = URLRequest(url: URL(string: "\(self.api)/bank/callback")!)
            cb.httpMethod = "POST"
            cb.setValue("application/json", forHTTPHeaderField: "Content-Type")
            cb.httpBody = try? JSONSerialization.data(withJSONObject: body)
            URLSession.shared.dataTask(with: cb) { _, _, _ in connected.fulfill() }.resume()
        }.resume()
        wait(for: [connected], timeout: 20)
    }

    private func reset() {
        var req = URLRequest(url: URL(string: "\(api)/demo/reset")!)
        req.httpMethod = "POST"
        let done = expectation(description: "reset")
        URLSession.shared.dataTask(with: req) { _, _, _ in done.fulfill() }.resume()
        wait(for: [done], timeout: 20)
    }

    func testInventoryTabsAndAJiniusQuote() {
        app = XCUIApplication()
        app.launchArguments = ["-PyxisLang", lang, "-PyxisBaseURL", api, "-PyxisRoute", "inventory"]
        app.launch()
        // Upcoming needs is the first thing shown; the semolina reorder offers a Jinius quote first.
        let tender = app.buttons["need.stock-semolina.tender"]
        XCTAssertTrue(tender.waitForExistence(timeout: 30))
        shot("40-inventory-needs")
        scrollTo(tender)
        tender.tap()
        let yes = app.buttons["confirmNeed"].firstMatch
        XCTAssertTrue(yes.waitForExistence(timeout: 5))
        yes.tap()
        XCTAssertTrue(app.staticTexts["need.stock-semolina.tenderDone"].waitForExistence(timeout: 20)
            || app.otherElements["need.stock-semolina.tenderDone"].waitForExistence(timeout: 2))
        shot("41-inventory-quote-requested")

        // The oven: the Bank of Cyprus pre-approval is its main action.
        let loan = app.buttons["need.eol-asset-oven.loan"]
        scrollTo(loan, timeout: 20)
        XCTAssertTrue(loan.exists)
        shot("42-inventory-oven")

        scrollToTop()
        let tabs = app.segmentedControls["inventory.tabs"]
        XCTAssertTrue(tabs.waitForExistence(timeout: 5))
        tabs.buttons.element(boundBy: 0).tap()
        XCTAssertTrue(app.staticTexts[lang == "el" ? "Φούρνος δαπέδου, 3 θάλαμοι" : "Deck oven, 3 decks"].waitForExistence(timeout: 10))
        shot("43-inventory-equipment")
        tabs.buttons.element(boundBy: 1).tap()
        XCTAssertTrue(app.staticTexts[lang == "el" ? "Σιμιγδάλι ψιλό, σακιά 25 κιλών" : "Fine semolina, 25 kg sacks"].waitForExistence(timeout: 10))
        shot("44-inventory-stock")
    }

    // MARK: Helpers

    private func scrollTo(_ el: XCUIElement, timeout: TimeInterval = 10) {
        let deadline = Date().addingTimeInterval(timeout)
        let window = app.windows.firstMatch.frame
        var swipes = 0
        while Date() < deadline && swipes < 60 {
            if el.exists && el.isHittable && el.frame.maxY < window.height * 0.8 && el.frame.minY > 120 { return }
            drag(up: !(el.exists && el.frame.minY < 120))
            swipes += 1
            usleep(300_000)
        }
        XCTAssertTrue(el.exists, "\(el) not found")
    }

    private func scrollToTop() {
        for _ in 0..<8 { app.swipeDown(velocity: .fast) }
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
