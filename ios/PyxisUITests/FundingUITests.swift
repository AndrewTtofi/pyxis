// Cash or loan? on iOS: Pyxis's advice for the oven (same headline as the API), the two options, a
// guided plan after "Yes, make me a plan" (when the engine recommends the loan), and the hiring planner.
// Needs the API at $PYXIS_API_URL (default http://localhost:8000); this test resets that API's demo.
// PYXIS_LANG=en|el. Screenshots go to $PYXIS_SHOTS_DIR. CC BY-SA 4.0.
import XCTest

final class FundingUITests: XCTestCase {
    private var app: XCUIApplication!
    private var lang = "en"
    private var apiURL = "http://localhost:8000"
    private var el: Bool { lang == "el" }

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
        // The demo order: the plan's free fixes and the bridge first, then grow.
        for p in requestList("POST", "/agents/run") { if let id = p["id"] as? Int { request("POST", "/proposals/\(id)/approve") } }
        for p in requestList("GET", "/proposals") where p["kind"] as? String == "financing.offer" && p["status"] as? String == "proposed" {
            if let id = p["id"] as? Int { request("POST", "/proposals/\(id)/approve") }
        }
    }

    override func tearDown() {
        request("POST", "/demo/reset")
    }

    func testCashOrLoanForTheOven() {
        let c = request("GET", "/funding/compare")
        app = XCUIApplication()
        app.launchArguments = ["-PyxisLang", lang, "-PyxisBaseURL", apiURL, "-PyxisTab", "business", "-PyxisRoute", "funding"]
        app.launch()

        let headline = app.staticTexts["fundingHeadline"]
        XCTAssertTrue(headline.waitForExistence(timeout: 40))
        XCTAssertEqual(headline.label, (el ? c["headline_el"] : c["headline"]) as? String)
        XCTAssertTrue(app.descendants(matching: .any)["fundingOption.cash"].exists)
        shot("60-funding-compare")

        guard c["recommendation"] as? String == "loan" else {
            XCTAssertTrue(app.buttons["fundingPayCash"].exists)
            return
        }
        app.buttons["fundingAccept"].tap()
        let yes = app.buttons["fundingAcceptYes"].firstMatch
        XCTAssertTrue(yes.waitForExistence(timeout: 5))
        yes.tap()
        let step = app.descendants(matching: .any)["guidedStep.preapprove"]
        XCTAssertTrue(step.waitForExistence(timeout: 30))
        shot("61-funding-plan")
        let plans = requestDict("GET", "/plans?workspace=business")["plans"] as? [[String: Any]] ?? []
        XCTAssertEqual(plans.first?["status"] as? String, "active")
        // Step 1 opens the smart-loan flow with the oven filled in.
        let action = app.buttons["guidedAction.preapprove"]
        XCTAssertTrue(action.waitForExistence(timeout: 10))
        action.tap()
        XCTAssertTrue(app.staticTexts["loanCashHeadline"].waitForExistence(timeout: 30))
        shot("62-funding-preapprove")
    }

    func testHiringPlanner() {
        let h = request("GET", "/funding/hire")
        app = XCUIApplication()
        app.launchArguments = ["-PyxisLang", lang, "-PyxisBaseURL", apiURL, "-PyxisTab", "business", "-PyxisRoute", "hire"]
        app.launch()
        let headline = app.staticTexts["hireHeadline"]
        XCTAssertTrue(headline.waitForExistence(timeout: 40))
        XCTAssertEqual(headline.label, (el ? h["headline_el"] : h["headline"]) as? String)
        shot("63-funding-hire")
    }

    // MARK: Helpers

    @discardableResult
    private func request(_ method: String, _ path: String, _ body: [String: Any]? = nil) -> [String: Any] {
        requestDict(method, path, body)
    }

    private func requestDict(_ method: String, _ path: String, _ body: [String: Any]? = nil) -> [String: Any] {
        (raw(method, path, body) as? [String: Any]) ?? [:]
    }

    private func requestList(_ method: String, _ path: String) -> [[String: Any]] {
        (raw(method, path, nil) as? [[String: Any]]) ?? []
    }

    private func raw(_ method: String, _ path: String, _ body: [String: Any]?) -> Any? {
        var req = URLRequest(url: URL(string: apiURL + path)!)
        req.httpMethod = method
        req.timeoutInterval = 60
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if method != "GET" { req.httpBody = try? JSONSerialization.data(withJSONObject: body ?? [:]) }
        final class Box: @unchecked Sendable { var data: Data? }
        let box = Box()
        let sem = DispatchSemaphore(value: 0)
        URLSession.shared.dataTask(with: req) { data, _, _ in
            box.data = data
            sem.signal()
        }.resume()
        _ = sem.wait(timeout: .now() + 60)
        guard let data = box.data else { return nil }
        return try? JSONSerialization.jsonObject(with: data)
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
