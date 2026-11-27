// Drives the 3-minute demo on the simulator: connect → approve all → apply bridge → apply growth →
// Ask Pyxis "Who owes me money?". Needs the API on localhost:8000 (or $PYXIS_API_URL) after `POST /demo/reset`;
// with $PYXIS_API_URL set, the test resets that API's demo itself. `testDemoPathAtLargestText` runs the same
// path at the largest accessibility text size and checks every key button is on screen and tappable.
// Screenshots go to $PYXIS_SHOTS_DIR (pass TEST_RUNNER_PYXIS_SHOTS_DIR=… to xcodebuild) and into the result bundle.
// CC BY-SA 4.0.
import XCTest

final class DemoPathUITests: XCTestCase {
    private var app: XCUIApplication!
    private var lang = "en"
    private var largest = false
    private var api: String?

    override func setUp() {
        continueAfterFailure = false
        let env = ProcessInfo.processInfo.environment
        lang = env["PYXIS_LANG"] ?? "en"
        api = env["PYXIS_API_URL"]
        // Only an API named explicitly is reset (never the default one someone may be demoing on).
        if let api { reset(api) }
    }

    override func tearDown() {
        if let api { reset(api) }
    }

    private func launch(largestText: Bool) {
        largest = largestText
        app = XCUIApplication()
        app.launchArguments = ["-PyxisLang", lang]
        if let api { app.launchArguments += ["-PyxisBaseURL", api] }
        if largestText {
            app.launchArguments += ["-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryAccessibilityXXXL"]
        }
        app.launch()
    }

    func testDemoPath() {
        launch(largestText: false)
        runDemo()
    }

    func testDemoPathAtLargestText() {
        launch(largestText: true)
        runDemo()
    }

    private func runDemo() {
        // 1. Connect (skipped when the API is already connected).
        let connect = app.buttons["connectBank"]
        if connect.waitForExistence(timeout: 8) {
            app.buttons["choice.both"].tap()
            shot("01-connect")
            connect.tap()
        }

        // 2. The headline and the plan.
        XCTAssertTrue(app.staticTexts["headline"].waitForExistence(timeout: 20))
        shot("02-overview")
        let approveAll = app.buttons["approveAll"]
        scrollTo(approveAll)
        assertTappable(approveAll)
        shot("03-plan")
        approveAll.tap()
        confirmAlert()

        // 3. The bridge offer appears once the plan is approved.
        let bridge = app.buttons["applyBridge"]
        sleep(2)
        scrollToTop()
        scrollTo(bridge, timeout: 30)
        assertTappable(bridge)
        shot("04-bridge-offer")
        bridge.tap()
        confirmAlert()

        // 4. Now grow.
        let grow = app.buttons["applyGrowth"]
        sleep(2)
        scrollToTop()
        scrollTo(grow, timeout: 30)
        assertTappable(grow)
        shot("05-now-grow")
        grow.tap()
        let send = app.buttons["sendGrowth"].firstMatch
        XCTAssertTrue(send.waitForExistence(timeout: 5))
        send.tap()
        XCTAssertTrue(app.staticTexts["growthSent"].waitForExistence(timeout: 20) || app.images["growthSent"].exists
                      || app.otherElements["growthSent"].waitForExistence(timeout: 2))
        sleep(2)
        shot("06-growth-12-months")
        let winWin = app.otherElements["winWin"]
        if winWin.exists { scrollTo(winWin, timeout: 5) ; shot("07-win-win") }

        // 5. Ask Pyxis.
        let ask = app.buttons["askPyxis"]
        assertTappable(ask)
        ask.tap()
        let input = app.textFields["assistantInput"].exists ? app.textFields["assistantInput"] : app.textViews["assistantInput"]
        XCTAssertTrue(input.waitForExistence(timeout: 10))
        shot("08-ask-empty")
        input.tap()
        input.typeText(lang == "el" ? "Ποιος μου χρωστά;" : "Who owes me money?")
        let sendQuestion = app.buttons["sendQuestion"]
        assertTappable(sendQuestion)
        sendQuestion.tap()
        XCTAssertTrue(app.otherElements["listCard"].waitForExistence(timeout: 20)
                      || app.staticTexts["assistantReply"].waitForExistence(timeout: 5))
        sleep(1)
        shot("09-ask-who-owes")
    }

    // MARK: Helpers

    /// "Do this now?" → "Yes, do it" (the dialog every decision uses).
    private func confirmAlert() {
        let alert = app.alerts.firstMatch
        XCTAssertTrue(alert.waitForExistence(timeout: 5))
        // iOS lays the cancel button out first; tap the action.
        let back = ["Cancel", "Ακύρωση", "Go back", "Πίσω"]
        let action = alert.buttons.allElementsBoundByIndex.first { $0.identifier != "confirmBack" && !back.contains($0.label) }
        XCTAssertNotNil(action)
        if largest, let action { assertTappable(action) }
        action?.tap()
    }

    /// A key button is on screen, hittable and at least 44 pt high (checked at the largest text size).
    private func assertTappable(_ el: XCUIElement, file: StaticString = #filePath, line: UInt = #line) {
        XCTAssertTrue(el.waitForExistence(timeout: 10), "\(el) missing", file: file, line: line)
        XCTAssertTrue(el.isHittable, "\(el) is not hittable", file: file, line: line)
        if largest {
            XCTAssertGreaterThanOrEqual(el.frame.height, 44, "\(el) is smaller than 44 pt", file: file, line: line)
            XCTAssertLessThanOrEqual(el.frame.maxX, app.windows.firstMatch.frame.maxX + 1, "\(el) runs off screen", file: file, line: line)
        }
    }

    private func reset(_ api: String) {
        var req = URLRequest(url: URL(string: api + "/demo/reset")!)
        req.httpMethod = "POST"
        let sem = DispatchSemaphore(value: 0)
        URLSession.shared.dataTask(with: req) { _, _, _ in sem.signal() }.resume()
        _ = sem.wait(timeout: .now() + 30)
    }

    /// Swipes until the element is on screen, clear of the tab bar and the Ask Pyxis bar.
    private func scrollTo(_ el: XCUIElement, timeout: TimeInterval = 10) {
        let deadline = Date().addingTimeInterval(timeout)
        let window = app.windows.firstMatch.frame
        var swipes = 0
        while Date() < deadline && swipes < 60 {
            if el.exists && el.isHittable && el.frame.maxY < window.height * 0.72 && el.frame.minY > 120 { return }
            drag(up: !(el.exists && el.frame.minY < 120))
            swipes += 1
            usleep(300_000)
        }
        XCTAssertTrue(el.exists, "\(el) not found")
    }

    private func scrollToTop() {
        for _ in 0..<8 { app.swipeDown(velocity: .fast) }
    }

    /// A short, controlled drag (a full swipe overshoots small targets).
    private func drag(up: Bool) {
        let a = app.windows.firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: up ? 0.62 : 0.38))
        let b = app.windows.firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: up ? 0.38 : 0.62))
        a.press(forDuration: 0.05, thenDragTo: b, withVelocity: .slow, thenHoldForDuration: 0.15)
    }

    private func shot(_ name: String) {
        let screenshot = XCUIScreen.main.screenshot()
        let att = XCTAttachment(screenshot: screenshot)
        att.name = "\(name)-\(lang)\(largest ? "-ax5" : "")"
        att.lifetime = .keepAlways
        add(att)
        if let dir = ProcessInfo.processInfo.environment["PYXIS_SHOTS_DIR"] {
            try? screenshot.pngRepresentation.write(to: URL(fileURLWithPath: dir).appendingPathComponent("\(name)-\(lang)\(largest ? "-ax5" : "").png"))
        }
    }
}
