// "Your next best moves" on the business overview and the personal tab (GET /actions/next): the ranked
// Bank of Cyprus and Jinius moves load, and one confirmed tap takes one (the flour tender through Jinius).
// Needs the API at $PYXIS_API_URL (default http://localhost:8000); this test resets that API's demo.
// Screenshots go to $PYXIS_SHOTS_DIR. CC BY-SA 4.0.
import XCTest

final class NextMovesUITests: XCTestCase {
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
        request("POST", "/agents/run")
    }

    override func tearDown() {
        request("POST", "/demo/reset")
    }

    private func launch(tab: String, scrollTo: String? = nil) {
        app = XCUIApplication()
        // "-pyxis.moves.notNow {}": start with no move put aside ("Not now" is kept per device, per day).
        app.launchArguments = ["-PyxisLang", lang, "-PyxisBaseURL", apiURL, "-PyxisTab", tab, "-pyxis.moves.notNow", "{}"]
        if let scrollTo { app.launchArguments += ["-PyxisScrollTo", scrollTo] }
        app.launch()
    }

    func testBusinessNextMovesTakeOneTap() {
        launch(tab: "business", scrollTo: "moves")
        let flour = app.buttons["moveCTA.tender:sw-flour-t55"]
        let more = app.buttons["moves.more"]
        scrollTo(more, timeout: 60)
        shot("40-moves-business")
        if !flour.exists { more.tap() }
        scrollTo(flour)
        shot("41-moves-business-more")
        flour.tap()
        let confirm = app.buttons["confirmMove"].firstMatch
        XCTAssertTrue(confirm.waitForExistence(timeout: 5))
        shot("42-moves-confirm")
        confirm.tap()
        XCTAssertTrue(app.descendants(matching: .any)["moveDone.tender:sw-flour-t55"].waitForExistence(timeout: 15))
        shot("43-moves-done")
        // The tender is open on Jinius and the move has left the list.
        let savings = request("GET", "/offers/savings?workspace=business")
        let items = savings["items"] as? [[String: Any]] ?? []
        XCTAssertEqual(items.first { $0["id"] as? String == "sw-flour-t55" }?["status"] as? String, "switched")
    }

    func testPersonalNextMoves() {
        launch(tab: "personal")
        let section = app.descendants(matching: .any)["nextMoves.personal"]
        let idle = app.buttons["moveCTA.suggestion:move-idle-cash"]
        scrollTo(idle, timeout: 40)
        XCTAssertTrue(section.exists)
        shot("44-moves-personal")
        // "Not now" puts the move aside; the next one moves up.
        app.buttons["moveNotNow.suggestion:move-idle-cash"].tap()
        let deadline = Date().addingTimeInterval(5)
        while idle.exists && Date() < deadline { usleep(200_000) }
        XCTAssertFalse(idle.exists)
        shot("45-moves-personal-not-now")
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
