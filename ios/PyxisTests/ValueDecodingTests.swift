// Decodes GET /value ("Money Pyxis found you", docs/value-api.md) for both workspaces. CC BY-SA 4.0.
import XCTest
@testable import Pyxis

final class ValueDecodingTests: XCTestCase {
    private func load(_ name: String) throws -> ValueSummary {
        let url = try XCTUnwrap(Bundle(for: Self.self).url(forResource: name, withExtension: "json"), "missing fixture \(name)")
        return try APIClient.decoder.decode(ValueSummary.self, from: Data(contentsOf: url))
    }

    func testBusiness() throws {
        let v = try load("value_business")
        XCTAssertEqual(v.foundYearCents, 267_171)
        XCTAssertEqual(v.foundYearCents, v.items.reduce(0) { $0 + $1.yearlyCents })
        XCTAssertEqual(v.items.first?.labelEl, "Αλεύρι τύπου 55 από Akamas Mills")
        XCTAssertEqual(v.items.map(\.basis), ["expected", "estimate"])
        XCTAssertEqual(v.items.last?.kind, "avoided")
        XCTAssertEqual(v.waitingCount, 5)
        XCTAssertEqual(v.next?.href, "/offers")
        XCTAssertEqual(v.soonerCents, 278_000)
        XCTAssertEqual(v.items.first?.id, "offers:sw-flour-t55")
    }

    func testPersonalEmpty() throws {
        let v = try load("value_personal_empty")
        XCTAssertEqual(v.foundYearCents, 0)
        XCTAssertTrue(v.items.isEmpty)
        XCTAssertEqual(v.waitingCount, 11)
        XCTAssertEqual(v.next?.labelEl, "Ορισμός προϋπολογισμού 150 €")
    }

    func testStringsInBothLanguages() {
        for lang in [Lang.en, .el] {
            let t = Strings(lang)
            XCTAssertNotEqual(t("value.found", "€10"), "value.found")
            XCTAssertTrue(t("value.waiting", 3, "€1,120").contains("3"))
        }
    }
}
