// Jinius opportunities on the business overview and Jinius Marketplace purchases in Better deals:
// the owner sends an order request to Jinius (consent), Jinius approves it through the partner API, the owner
// takes it; and a personal cash purchase from a merchant on Jinius. Needs the API at $PYXIS_API_URL (default
// http://localhost:8000); this test resets that API's demo. Screenshots go to $PYXIS_SHOTS_DIR. CC BY-SA 4.0.
import XCTest

final class OpportunitiesUITests: XCTestCase {
    private var app: XCUIApplication!
    private var lang = "en"
    private var apiURL = "http://localhost:8000"
    private let partnerKey = "dev-jinius-partner-key"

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

    private func launch(_ args: [String]) {
        app = XCUIApplication()
        app.launchArguments = ["-PyxisLang", lang, "-PyxisBaseURL", apiURL] + args
        app.launch()
    }

    private func lowest() -> Int {
        (request("GET", "/forecast")["summary"] as? [String: Any])?["lowest_balance_cents"] as? Int ?? 0
    }

    func testOwnerSendsAnOpportunityAndTakesTheApprovedOrder() {
        let before = lowest()
        launch(["-PyxisTab", "business", "-PyxisScrollTo", "opportunities"])
        let send = app.buttons["opportunitySend.opp-hotel-credit"]
        scrollTo(send, timeout: 60)
        shot("50-opportunities")
        send.tap()
        let confirm = app.buttons["confirmOpportunity"].firstMatch
        XCTAssertTrue(confirm.waitForExistence(timeout: 5))
        shot("51-opportunity-consent")
        confirm.tap()
        XCTAssertTrue(app.descendants(matching: .any)["opportunityWaiting.opp-hotel-credit"].waitForExistence(timeout: 15))
        XCTAssertEqual(lowest(), before)

        // Jinius approves it through the partner API (what its portal does).
        let queue = request("GET", "/partner/v1/jinius/opportunities", partnerKey: partnerKey)["items"] as? [[String: Any]] ?? []
        let item = queue.first { $0["opportunity_id"] as? String == "opp-hotel-credit" }
        let id = item?["id"] as? Int ?? 0
        request("POST", "/partner/v1/jinius/opportunities/\(id)/assessment",
                ["decision": "approved", "terms": ["payment_days": 30], "reason": "Repeat buyer"], partnerKey: partnerKey)

        let take = app.buttons["opportunityTake.opp-hotel-credit"]
        XCTAssertTrue(take.waitForExistence(timeout: 20))
        scrollTo(take)
        shot("52-opportunity-approved")
        take.tap()
        let yes = app.buttons["confirmTake"].firstMatch
        XCTAssertTrue(yes.waitForExistence(timeout: 5))
        yes.tap()
        XCTAssertTrue(app.descendants(matching: .any)["opportunityWon.opp-hotel-credit"].waitForExistence(timeout: 20))
        shot("53-opportunity-won")
        XCTAssertNotEqual(lowest(), before)
    }

    func testPersonalBuysFromAMerchantOnJinius() {
        let search = request("GET", "/marketplace/search?q=laptop&workspace=personal")
        let first = (search["items"] as? [[String: Any]])?.first
        let id = first?["id"] as? String ?? ""
        let total = first?["total_cents"] as? Int ?? 0
        let balance = search["balance_cents"] as? Int ?? 0
        // "Ways to save" (the marketplace search); "Picked for you" is the first tab.
        launch(["-PyxisHref", "/personal/offers#save"])
        let buy = app.buttons["buy.\(id)"]
        scrollTo(buy, timeout: 60)
        shot("54-marketplace")
        buy.tap()
        let confirm = app.buttons["confirmPurchase"].firstMatch
        XCTAssertTrue(confirm.waitForExistence(timeout: 5))
        confirm.tap()
        XCTAssertTrue(app.descendants(matching: .any)["ordered.\(id)"].waitForExistence(timeout: 15))
        shot("55-marketplace-ordered")
        let after = request("GET", "/marketplace/search?q=laptop&workspace=personal")["balance_cents"] as? Int ?? 0
        XCTAssertEqual(after, balance - total)
        let orders = request("GET", "/partner/v1/jinius/orders", partnerKey: partnerKey)["items"] as? [[String: Any]] ?? []
        XCTAssertEqual(orders.count, 1)
    }

    // MARK: Helpers

    @discardableResult
    private func request(_ method: String, _ path: String, _ body: [String: Any]? = nil, partnerKey: String? = nil) -> [String: Any] {
        var req = URLRequest(url: URL(string: apiURL + path)!)
        req.httpMethod = method
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if let partnerKey { req.setValue(partnerKey, forHTTPHeaderField: "X-Partner-Key") }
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

    private func scrollTo(_ el: XCUIElement, timeout: TimeInterval = 10) {
        let deadline = Date().addingTimeInterval(timeout)
        let window = app.windows.firstMatch.frame
        var swipes = 0
        while Date() < deadline && swipes < 60 {
            if el.exists && el.isHittable && el.frame.maxY < window.height * 0.8 && el.frame.minY > 120 { return }
            if el.exists && el.frame.minY < 120 { drag(up: false) } else { drag(up: true) }
            swipes += 1
            usleep(300_000)
        }
        XCTAssertTrue(el.exists, "\(el) not found")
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
