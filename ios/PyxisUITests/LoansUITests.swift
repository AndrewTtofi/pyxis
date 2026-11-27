// Smart loans on iOS: quote -> grade -> consent -> the bank's answer -> accept, from the assistant
// (personal laptop) and from "Can I afford it?" (business). Needs the API at $PYXIS_API_URL
// (default http://localhost:8000); this test resets that API's demo. Screenshots go to
// $PYXIS_SHOTS_DIR. CC BY-SA 4.0.
import XCTest

final class LoansUITests: XCTestCase {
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

    private var el: Bool { lang == "el" }

    func testPersonalLoanFromTheAssistant() {
        app = XCUIApplication()
        let question = el ? "Μπορώ να πάρω δάνειο για laptop 2.500 ευρώ;" : "Can I get a loan for a €2,500 laptop?"
        app.launchArguments = ["-PyxisLang", lang, "-PyxisBaseURL", apiURL, "-PyxisTab", "personal", "-PyxisAsk", question]
        app.launch()

        let preapprove = app.buttons[el ? "Προέγκριση" : "Get pre-approved"]
        XCTAssertTrue(preapprove.waitForExistence(timeout: 40))
        shot("50-loans-assistant")
        preapprove.tap()

        XCTAssertTrue(app.staticTexts["loanCashHeadline"].waitForExistence(timeout: 30))
        XCTAssertTrue(app.descendants(matching: .any)["loanStep1"].exists)
        shot("51-loans-quote")
        // One step per screen: cash first → choose → grade → what is shared → the bank's answer.
        nextStep()
        XCTAssertTrue(app.descendants(matching: .any)["loanStep2"].waitForExistence(timeout: 5))
        shot("51b-loans-choose")
        tapScrolled(app.buttons["loanNext"])
        XCTAssertTrue(app.descendants(matching: .any)["loanStep3"].waitForExistence(timeout: 5))
        let send = app.buttons["loanSend"]
        scrollTo(send)
        shot("52-loans-grade")
        send.tap()

        let yes = app.buttons["loanConsentYes"]
        XCTAssertTrue(yes.waitForExistence(timeout: 10))
        scrollTo(yes)
        shot("53-loans-consent")
        yes.tap()

        let accept = app.buttons["loanAccept"]
        XCTAssertTrue(accept.waitForExistence(timeout: 40), "the bank's answer did not arrive")
        shot("54-loans-decision")
        scrollTo(accept)
        accept.tap()
        let confirm = app.buttons["loanAcceptYes"].firstMatch
        XCTAssertTrue(confirm.waitForExistence(timeout: 10))
        confirm.tap()
        let done = app.staticTexts[el ? "Έγινε. Το δάνειο και οι δόσεις του είναι στο πλάνο σας." : "Done. The loan and its repayments are in your plan."]
        XCTAssertTrue(done.waitForExistence(timeout: 20))
        shot("55-loans-accepted")

        let apps = request("GET", "/loans/applications?workspace=personal")["applications"] as? [[String: Any]] ?? []
        XCTAssertEqual(apps.first?["status"] as? String, "accepted")
    }

    func testBusinessLoanOptionsFromCanIAffordIt() {
        app = XCUIApplication()
        app.launchArguments = ["-PyxisLang", lang, "-PyxisBaseURL", apiURL, "-PyxisTab", "business", "-PyxisRoute", "afford"]
        app.launch()
        let label = app.textFields["affordLabel"]
        XCTAssertTrue(label.waitForExistence(timeout: 30))
        label.tap()
        label.typeText(el ? "Φούρνος" : "Deck oven")
        let amount = app.textFields["affordAmount"]
        amount.tap()
        amount.typeText("6500")
        app.buttons["affordCheck"].tap()
        let options = app.buttons["affordLoanOptions"]
        scrollTo(options, timeout: 30)
        options.tap()
        XCTAssertTrue(app.staticTexts["loanCashHeadline"].waitForExistence(timeout: 30))
        nextStep()
        XCTAssertTrue(app.buttons["loanOption.equipment_48"].waitForExistence(timeout: 5))
        shot("56-loans-business-quote")
    }

    // MARK: Helpers

    /// Step 1 → 2: "Next", or "I'd still like to spread the cost" when Pyxis says cash is fine.
    private func nextStep() {
        let next = app.buttons["loanNext"], spread = app.buttons["loanSpread"]
        _ = next.waitForExistence(timeout: 3)
        tapScrolled(next.exists ? next : spread)
    }

    private func tapScrolled(_ el: XCUIElement) {
        scrollTo(el)
        el.tap()
    }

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

    private func scrollTo(_ el: XCUIElement, timeout: TimeInterval = 15) {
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
