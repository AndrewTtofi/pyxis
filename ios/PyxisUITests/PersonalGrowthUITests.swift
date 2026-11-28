// The personal side on iOS: staff invite from payroll (consent, invitations, status), checkout
// instalments on a Jinius listing (shop paid in full by Bank of Cyprus), and a home goal with
// readiness and the mortgage pre-approval. Needs the API at $PYXIS_API_URL; resets its demo.
// Screenshots go to $PYXIS_SHOTS_DIR. CC BY-SA 4.0.
import XCTest

final class PersonalGrowthUITests: XCTestCase {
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
    }

    override func tearDown() { request("POST", "/demo/reset") }

    private func launch(route: String) {
        app = XCUIApplication()
        app.launchArguments = ["-PyxisLang", lang, "-PyxisBaseURL", apiURL, "-PyxisRoute", route]
        app.launch()
    }

    func testStaffInviteFromPayroll() {
        launch(route: "staff")
        let yes = app.buttons["staffInviteYes"]
        XCTAssertTrue(yes.waitForExistence(timeout: 40))
        shot("60-staff-offer")
        yes.tap()
        let field = app.textFields["staffContact.s2"]
        XCTAssertTrue(field.waitForExistence(timeout: 10))
        field.tap()
        field.typeText("+357 99 123456")
        shot("61-staff-consent")
        app.buttons["staffInviteSend"].tap()
        let share = app.buttons["staffShare.s2"]
        XCTAssertTrue(share.waitForExistence(timeout: 20))
        scrollTo(share)
        shot("62-staff-invited")
        let staff = request("GET", "/staff")
        XCTAssertEqual((staff["counts"] as? [String: Any])?["invited"] as? Int, 1)
    }

    func testCheckoutInstalmentsOnAListing() {
        launch(route: "deals")
        // "Ways to save" (the marketplace search); "Picked for you" is the first tab.
        let save = app.buttons["offersTab.save"]
        XCTAssertTrue(save.waitForExistence(timeout: 30))
        save.tap()
        let search = request("GET", "/marketplace/search?q=laptop&workspace=personal")
        let first = ((search["items"] as? [[String: Any]])?.first?["id"] as? String) ?? ""
        let pay = app.buttons["instalments.\(first)"]
        scrollTo(pay, timeout: 40)
        shot("63-checkout-listing")
        pay.tap()
        let yes = app.buttons["checkoutYes"]
        XCTAssertTrue(yes.waitForExistence(timeout: 30))
        shot("64-checkout-options")
        yes.tap()
        XCTAssertTrue(app.staticTexts["checkoutDone"].waitForExistence(timeout: 30) || app.otherElements["checkoutDone"].exists)
        shot("65-checkout-done")
        let orders = request("GET", "/marketplace/orders")
        let order = (orders["items"] as? [[String: Any]])?.first
        XCTAssertEqual(order?["pay_with"] as? String, "instalments")
        XCTAssertEqual((order?["merchant_payment"] as? [String: Any])?["by"] as? String, "boc")
    }

    func testHomeGoalReadinessAndPreapproval() {
        launch(route: "goals")
        let home = app.buttons["template.home"]
        XCTAssertTrue(home.waitForExistence(timeout: 40))
        shot("66-goals-templates")
        home.tap()
        let set = app.buttons["goalSet"]
        XCTAssertTrue(set.waitForExistence(timeout: 10))
        set.tap()
        let save = app.buttons["goalSave"]
        XCTAssertTrue(save.waitForExistence(timeout: 30))
        shot("67-goal-home")
        save.tap()
        let pre = app.buttons["goalPreapprove"]
        XCTAssertTrue(pre.waitForExistence(timeout: 30))
        shot("68-goal-readiness")
        pre.tap()
        let send = app.buttons["preapprovalSend"]
        XCTAssertTrue(send.waitForExistence(timeout: 30))
        shot("69-goal-preapproval")
        send.tap()
        XCTAssertTrue(app.staticTexts["preapprovalSent"].waitForExistence(timeout: 30) || app.otherElements["preapprovalSent"].exists)
        let apps = request("GET", "/loans/applications?workspace=personal")
        XCTAssertEqual((apps["applications"] as? [[String: Any]])?.first?["kind"] as? String, "mortgage")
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
        return (box.data.flatMap { try? JSONSerialization.jsonObject(with: $0) } as? [String: Any]) ?? [:]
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
