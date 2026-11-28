// The screens beyond the demo path: cash flow (paging + add/remove a what-if), statement import (sample →
// preview → import → delete), and a screenshot tour of agents, brief, alerts, afford, activity, transactions
// and settings. Needs the API on localhost:8000 (or $PYXIS_API_URL) with the demo connected (`POST /demo/reset`,
// then connect).
// Screenshots go to $PYXIS_SHOTS_DIR. CC BY-SA 4.0.
import XCTest

final class ScreensUITests: XCTestCase {
    private var app: XCUIApplication!
    private var lang = "en"
    private var apiURL = "http://localhost:8000"

    override func setUp() {
        continueAfterFailure = false
        lang = ProcessInfo.processInfo.environment["PYXIS_LANG"] ?? "en"
        apiURL = ProcessInfo.processInfo.environment["PYXIS_API_URL"] ?? apiURL
    }

    /// Leave the shared demo as it was (account type "both", no imported data), even after a failure.
    override func tearDown() {
        var req = URLRequest(url: URL(string: apiURL + "/demo/reset")!)
        req.httpMethod = "POST"
        let done = expectation(description: "reset")
        URLSession.shared.dataTask(with: req) { _, _, _ in done.fulfill() }.resume()
        wait(for: [done], timeout: 20)
    }

    private func launch(_ route: String? = nil, tab: String? = nil, href: String? = nil) {
        app = XCUIApplication()
        app.launchArguments = ["-PyxisLang", lang, "-PyxisBaseURL", apiURL]
        if let href { app.launchArguments += ["-PyxisHref", href] }
        if let route { app.launchArguments += ["-PyxisRoute", route] }
        if let tab { app.launchArguments += ["-PyxisTab", tab] }
        app.launch()
        connectIfNeeded()
    }

    /// The demo shortcut: on a fresh demo the app starts on Connect.
    private func connectIfNeeded() {
        let connect = app.buttons["connectBank"]
        let deadline = Date().addingTimeInterval(15)
        // Wait until the app knows: either the Connect screen or the tabs (the first /bank/status can be slow).
        while Date() < deadline && !connect.exists && !app.tabBars.firstMatch.exists { usleep(250_000) }
        if connect.exists {
            app.buttons["choice.both"].tap()
            connect.tap()
        }
    }

    // MARK: Cash flow

    func testCashflowPagingAndWhatIf() {
        // `/cashflow#whatifs` opens the Expected payments tab with "Test a scenario" open (as the web link does).
        launch("cashflow", href: "/cashflow#whatifs")
        XCTAssertTrue(app.staticTexts["cashflowHeadline"].waitForExistence(timeout: 20))
        shot("10-cashflow")
        let payments = app.buttons["cashflowTab.payments"]
        XCTAssertTrue(payments.waitForExistence(timeout: 10))
        if !payments.isSelected { payments.tap() }

        // Paged events: 10 per page, next page shows 11–20.
        let next = app.buttons["events.next"]
        scrollTo(next, timeout: 20)
        let range = app.staticTexts["events.range"]
        XCTAssertTrue(range.label.hasPrefix("1"))
        shot("11-cashflow-events")
        next.tap()
        XCTAssertTrue(range.label.hasPrefix("11"), range.label)

        // Add a one-off what-if, see it listed, remove it.
        scrollToTop()
        let add = app.buttons["addWhatIf"]
        if !add.waitForExistence(timeout: 3) {
            // "Test a scenario" is a disclosure on the Expected payments tab: open it.
            let title = lang == "el" ? "Δοκιμάστε ένα σενάριο" : "Test a scenario"
            let byID = app.buttons["scenarioDisclosure"]
            let disclosure = byID.exists ? byID : app.buttons[title].firstMatch
            scrollTo(disclosure)
            disclosure.tap()
        }
        scrollTo(add)
        add.tap()
        let name = app.textFields["whatIfName"]
        XCTAssertTrue(name.waitForExistence(timeout: 5))
        name.tap()
        name.typeText(lang == "el" ? "Νέος φούρνος" : "New deck oven")
        let amount = app.textFields["whatIfAmount"]
        amount.tap()
        amount.typeText("3000")
        shot("12-cashflow-whatif-form")
        app.buttons["submitWhatIf"].tap()
        let row = app.otherElements["whatIfRow"].firstMatch
        XCTAssertTrue(row.waitForExistence(timeout: 15) || app.staticTexts["statusOK"].waitForExistence(timeout: 2))
        sleep(1)
        shot("13-cashflow-whatif-added")
        let remove = app.buttons["removeWhatIf"].firstMatch
        XCTAssertTrue(remove.waitForExistence(timeout: 10))
        scrollTo(remove)
        remove.tap()
        var gone = waitGone(app.buttons["removeWhatIf"].firstMatch, timeout: 8)
        if !gone, app.buttons["removeWhatIf"].firstMatch.exists {
            app.buttons["removeWhatIf"].firstMatch.tap()  // the first tap can land during the list's reload
            gone = waitGone(app.buttons["removeWhatIf"].firstMatch, timeout: 10)
        }
        if !gone { shot("14-cashflow-remove-debug") }
        XCTAssertTrue(gone)
    }

    // MARK: Statement import

    func testImportSampleStatement() {
        launch("import")
        let sample = app.buttons["useSampleStatement"]
        XCTAssertTrue(sample.waitForExistence(timeout: 20))
        shot("20-import")
        // Personal side, so the business demo story stays as it is.
        app.segmentedControls["importSide"].buttons.element(boundBy: 1).tap()
        sample.tap()
        XCTAssertTrue(app.staticTexts["previewSummary"].waitForExistence(timeout: 20))
        shot("21-import-preview")
        let commit = app.buttons["commitImport"]
        scrollTo(commit)
        XCTAssertTrue(commit.isEnabled)
        commit.tap()
        // Importing only the personal side makes the app personal-only (the API follows the imports), so it
        // opens the personal overview with the statement's numbers.
        let twoTabs = NSPredicate(format: "count == 2")
        XCTAssertEqual(XCTWaiter().wait(for: [expectation(for: twoTabs, evaluatedWith: app.tabBars.buttons)], timeout: 30), .completed)
        sleep(2)
        shot("22-import-done-personal")
        // Delete it again from Settings → Upload statement: back to the demo and to "both".
        app.tabBars.buttons.allElementsBoundByIndex.last?.tap()
        let manage = app.buttons["settings.import"]
        scrollTo(manage)
        manage.tap()
        let delete = app.buttons["deleteImport.personal"]
        if !delete.waitForExistence(timeout: 15) { shot("23-import-status-debug") }
        scrollTo(delete, timeout: 20)
        shot("23-import-status")
        delete.tap()
        let alert = app.alerts.firstMatch
        XCTAssertTrue(alert.waitForExistence(timeout: 5))
        alert.buttons.allElementsBoundByIndex.first { !["Cancel", "Ακύρωση"].contains($0.label) }?.tap()
        XCTAssertTrue(waitGone(app.buttons["deleteImport.personal"], timeout: 20))
    }

    // MARK: Tour of the other new screens

    func testScreensTour() {
        launch("agents")
        XCTAssertTrue(app.otherElements["agentsStats"].waitForExistence(timeout: 20)
                      || app.buttons["runAgents"].waitForExistence(timeout: 5))
        shot("30-agents")
        // History shows 5, then "Show more" (only when the agents have suggested more than 5 things).
        let history = app.descendants(matching: .any)["historyRow"].firstMatch
        scrollTo(history, timeout: 25)
        shot("31-agents-history")
        let messages = app.otherElements["messageCard"].firstMatch
        scrollTo(messages, timeout: 25)
        shot("32-agents-messages")

        launch("brief")
        XCTAssertTrue(app.staticTexts["briefSubject"].waitForExistence(timeout: 20))
        shot("40-brief")

        launch(tab: "business")
        let bell = app.buttons["alertsBell"]
        XCTAssertTrue(bell.waitForExistence(timeout: 20))
        bell.tap()
        XCTAssertTrue(app.buttons["alertLink"].firstMatch.waitForExistence(timeout: 20))
        shot("50-alerts")

        launch("afford")
        let label = app.textFields["affordLabel"]
        XCTAssertTrue(label.waitForExistence(timeout: 20))
        label.tap()
        label.typeText(lang == "el" ? "Φούρνος" : "Deck oven")
        let amount = app.textFields["affordAmount"]
        amount.tap()
        amount.typeText("6500")
        app.buttons["affordCheck"].tap()
        let headline = app.staticTexts["affordHeadline"]
        XCTAssertTrue(headline.waitForExistence(timeout: 20))
        scrollTo(headline)
        shot("60-afford")

        launch("activity")
        XCTAssertTrue(app.descendants(matching: .any)["activityRow"].firstMatch.waitForExistence(timeout: 20)
                      || app.staticTexts.containing(NSPredicate(format: "label CONTAINS[c] %@", "·")).firstMatch.waitForExistence(timeout: 5))
        shot("70-activity")

        launch("transactions")
        XCTAssertTrue(app.buttons["transactions.next"].waitForExistence(timeout: 20))
        shot("80-transactions")

        launch(tab: "settings")
        let buffer = app.textFields["bufferField"]
        XCTAssertTrue(buffer.waitForExistence(timeout: 20))
        shot("90-settings")
    }

    // MARK: Helpers

    private func waitGone(_ el: XCUIElement, timeout: TimeInterval) -> Bool {
        let p = NSPredicate(format: "exists == false")
        return XCTWaiter().wait(for: [expectation(for: p, evaluatedWith: el)], timeout: timeout) == .completed
    }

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
