// The iPhone half of the side-by-side demo video (scripts/demo-video). Skipped unless PYXIS_RECORD=1.
// The orchestrator (scripts/demo-video/record.mjs) serves the current step on $PYXIS_CTRL_URL/step; this test
// waits for each step, does the iPhone's part of it and reports back on $PYXIS_CTRL_URL/ev, including where
// it is about to tap (so the video can show a tap marker). It never resets the API: the orchestrator owns it.
// Pass the variables to xcodebuild as TEST_RUNNER_PYXIS_RECORD=1 TEST_RUNNER_PYXIS_CTRL_URL=… TEST_RUNNER_PYXIS_API_URL=…
// CC BY-SA 4.0.
import XCTest

final class DemoVideoUITests: XCTestCase {
    private var app: XCUIApplication!
    private var ctrl = "http://localhost:8119"
    private var api = "http://localhost:8109"

    override func setUpWithError() throws {
        let env = ProcessInfo.processInfo.environment
        try XCTSkipUnless(env["PYXIS_RECORD"] == "1", "Only for recording the demo video (PYXIS_RECORD=1)")
        continueAfterFailure = false
        ctrl = env["PYXIS_CTRL_URL"] ?? ctrl
        api = env["PYXIS_API_URL"] ?? api
    }

    private func launch(lang: String) {
        app = XCUIApplication()
        app.launchArguments = ["-PyxisLang", lang, "-PyxisBaseURL", api]
        app.launch()
    }

    func testRecordDemoVideo() {
        launch(lang: "en")
        XCTAssertTrue(app.staticTexts["headline"].waitForExistence(timeout: 30))
        sleep(2)
        event("ready")

        // 2. Cash flow: show the forecast chart with the red dip.
        waitFor("chart")
        scrollTo(app.descendants(matching: .any)["chartPeriod"].firstMatch, topAt: 0.14)
        event("chart-done")

        // 3. After "Approve all" on the web: refresh, the gap is now €668 and the bridge offer is the decision.
        waitFor("refresh-plan")
        refresh(until: app.buttons["applyBridge"])
        event("refresh-plan-done")

        // 4. After the bridge on the web: refresh, cash is fine, "Now grow" is the decision.
        waitFor("refresh-bridge")
        refresh(until: app.buttons["applyGrowth"])
        event("refresh-bridge-done")

        // 5. Apply for the growth package on the iPhone.
        waitFor("grow")
        let grow = app.buttons["applyGrowth"]
        usleep(500_000)
        tap(grow, "tap-grow")
        let send = app.buttons["sendGrowth"].firstMatch
        XCTAssertTrue(send.waitForExistence(timeout: 5))
        usleep(1_200_000)
        tap(send, "tap-send")
        XCTAssertTrue(app.staticTexts["growthSent"].waitForExistence(timeout: 20) || app.images["growthSent"].exists
                      || app.otherElements["growthSent"].waitForExistence(timeout: 2))
        event("grow-done")

        // 6. (optional: WITH_GREEK=1 for record.mjs) Ask Pyxis in Greek; the app relaunches in Greek, off camera.
        if waitFor(["greek", "end"]) != "greek" { return }
        app.terminate()
        launch(lang: "el")
        XCTAssertTrue(app.staticTexts["headline"].waitForExistence(timeout: 30))
        sleep(2)
        event("greek-ready")
        waitFor("ask")
        let ask = app.buttons["askPyxis"]
        XCTAssertTrue(ask.waitForExistence(timeout: 10))
        tap(ask, "tap-ask")
        let input = app.textFields["assistantInput"].exists ? app.textFields["assistantInput"] : app.textViews["assistantInput"]
        XCTAssertTrue(input.waitForExistence(timeout: 10))
        usleep(600_000)
        input.tap()
        input.typeText("Πώς μπορώ να αναπτυχθώ;")
        usleep(700_000)
        let sendQuestion = app.buttons["sendQuestion"]
        tap(sendQuestion, "tap-send-question")
        XCTAssertTrue(app.staticTexts["assistantReply"].waitForExistence(timeout: 20)
                      || app.otherElements["assistantReply"].waitForExistence(timeout: 2))
        event("ask-done")
        waitFor("end")
    }

    // MARK: Orchestrator

    private func get(_ path: String) -> String? {
        var result: String?
        let sem = DispatchSemaphore(value: 0)
        URLSession.shared.dataTask(with: URL(string: ctrl + path)!) { data, _, _ in
            if let data { result = String(data: data, encoding: .utf8) }
            sem.signal()
        }.resume()
        _ = sem.wait(timeout: .now() + 5)
        return result
    }

    private func event(_ name: String, x: Double? = nil, y: Double? = nil) {
        var path = "/ev?name=\(name)"
        if let x, let y { path += "&x=\(x)&y=\(y)" }
        _ = get(path)
    }

    /// Waits until the orchestrator's current step is `step`.
    private func waitFor(_ step: String, timeout: TimeInterval = 300) {
        waitFor([step], timeout: timeout)
    }

    /// Waits until the orchestrator's current step is one of `steps`, and returns it.
    @discardableResult
    private func waitFor(_ steps: [String], timeout: TimeInterval = 300) -> String? {
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            if let s = get("/step"), steps.contains(s) { return s }
            usleep(100_000)
        }
        XCTFail("Timed out waiting for step \(steps)")
        return nil
    }

    /// Reports where the tap lands (as a fraction of the screen), then taps.
    private func tap(_ el: XCUIElement, _ name: String) {
        XCTAssertTrue(el.waitForExistence(timeout: 10))
        let w = app.windows.firstMatch.frame
        let f = el.frame
        event(name, x: f.midX / w.width, y: f.midY / w.height)
        usleep(450_000)
        el.tap()
    }

    // MARK: Scrolling

    /// Back to the top (a tap on the status bar), then pull to refresh until `el` shows up (the web's change may
    /// still be on its way at the first pull).
    private func refresh(until el: XCUIElement) {
        for attempt in 0..<4 {
            app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.012)).tap()
            usleep(700_000)
            let headline = app.staticTexts["headline"]
            if !(headline.exists && headline.frame.minY > 0) {
                app.swipeDown(velocity: .fast)
                app.swipeDown(velocity: .fast)
            }
            let a = app.windows.firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.25))
            let b = app.windows.firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.70))
            a.press(forDuration: 0.05, thenDragTo: b, withVelocity: .slow, thenHoldForDuration: 0.3)
            if el.waitForExistence(timeout: attempt < 3 ? 4 : 15) { return }
        }
        XCTFail("\(el) did not appear after refreshing")
    }

    /// Smooth drags (for at most 6 s) until the element's top is near `topAt` (fraction of the screen height).
    private func scrollTo(_ el: XCUIElement, topAt: Double) {
        let h = app.windows.firstMatch.frame.height
        let deadline = Date().addingTimeInterval(6)
        while Date() < deadline {
            // Not in the tree yet (lazy stack): a long drag up. Otherwise drag by the distance still to go.
            let off = el.exists ? (el.frame.minY - h * topAt) / h : 0.35
            if el.exists && abs(off) < 0.06 { return }
            let d = max(-0.35, min(0.35, off))
            let a = app.windows.firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.52 + d / 2))
            let b = app.windows.firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.52 - d / 2))
            a.press(forDuration: 0.05, thenDragTo: b, withVelocity: XCUIGestureVelocity(rawValue: 1000), thenHoldForDuration: 0.15)
        }
    }
}
