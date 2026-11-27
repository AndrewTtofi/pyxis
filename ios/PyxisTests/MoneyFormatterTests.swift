// Money and date formatting: integer cents → "€4,607" (en-CY) / "4.607 €" (el-CY). CC BY-SA 4.0.
import XCTest
@testable import Pyxis

final class MoneyFormatterTests: XCTestCase {
    /// NumberFormatter uses non-breaking spaces in some locales; compare on plain spaces.
    private func plain(_ s: String) -> String {
        s.replacingOccurrences(of: "\u{00A0}", with: " ").replacingOccurrences(of: "\u{202F}", with: " ")
    }

    func testEnglishWholeEuros() {
        XCTAssertEqual(plain(Fmt.money(460_713, .en)), "€4,607")
        XCTAssertEqual(plain(Fmt.money(1_100_000, .en)), "€11,000")
        XCTAssertEqual(plain(Fmt.money(0, .en)), "€0")
    }

    func testGreekWholeEuros() {
        XCTAssertEqual(plain(Fmt.money(460_713, .el)), "4.607 €")
        XCTAssertEqual(plain(Fmt.money(1_100_000, .el)), "11.000 €")
    }

    func testNegativeAndSign() {
        XCTAssertTrue(plain(Fmt.money(-460_713, .en)).contains("4,607"))
        XCTAssertTrue(plain(Fmt.money(-460_713, .en)).hasPrefix("-") || plain(Fmt.money(-460_713, .en)).hasPrefix("−"))
        XCTAssertEqual(plain(Fmt.money(100_000, .en, sign: true)), "+€1,000")
        XCTAssertEqual(plain(Fmt.money(0, .en, sign: true)), "€0")
    }

    func testPreciseCents() {
        XCTAssertEqual(plain(Fmt.money(215_500, .en, precise: true)), "€2,155.00")
        XCTAssertEqual(plain(Fmt.money(2_240, .el, precise: true)), "22,40 €")
    }

    func testRoundingHalfUp() {
        XCTAssertEqual(plain(Fmt.money(570_674, .en)), "€5,707")
        XCTAssertEqual(plain(Fmt.money(150, .en)), "€2")
    }

    func testDates() {
        XCTAssertEqual(Fmt.date("2027-02-12", .en, .dayMonth), "12 February")
        XCTAssertEqual(Fmt.date("2027-02-12", .el, .dayMonth), "12 Φεβρουαρίου")
        XCTAssertEqual(Fmt.date("2027-02-12", .en, .short), "12 Feb")
        XCTAssertEqual(Fmt.date("2026-11-27T15:38:43Z", .en, .long), "27 November 2026")
        XCTAssertEqual(Fmt.date("2026-12-15", .el, .month), "Δεκέμβριος")
    }

    func testStringsCatalogBothLanguages() {
        // The test host is the app, so Bundle.main holds the compiled catalog.
        let en = Strings(.en)
        let el = Strings(.el)
        XCTAssertEqual(en("forecast.short", "€4,607", "12 February"), "You'll be €4,607 short on 12 February.")
        XCTAssertEqual(el("forecast.short", "4.607 €", "12 Φεβρουαρίου"), "Θα σας λείψουν 4.607 € στις 12 Φεβρουαρίου.")
        XCTAssertEqual(el("assistant.open"), "Ρωτήστε την Pyxis")
        XCTAssertEqual(en("p.month.rate", "27"), "You kept 27% of what came in.")
    }
}
