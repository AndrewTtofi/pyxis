// Decodes the inventory fixtures (GET /inventory and GET /inventory/needs, captured from the local API in mock
// mode) and checks what the screen relies on: OK / Soon / Now levels, one main action, the oven's loan. CC BY-SA 4.0.
import XCTest
@testable import Pyxis

final class InventoryDecodingTests: XCTestCase {
    private func load<T: Decodable>(_ name: String, as _: T.Type = T.self) throws -> T {
        let url = try XCTUnwrap(Bundle(for: Self.self).url(forResource: name, withExtension: "json"), "missing fixture \(name)")
        return try APIClient.decoder.decode(T.self, from: Data(contentsOf: url))
    }

    func testInventory() throws {
        let inv: InventoryOut = try load("inventory")
        XCTAssertEqual(Set(inv.assets.map(\.kind)), ["oven", "mixer", "fridge", "proofer", "van", "pos"])
        XCTAssertTrue(inv.stock.contains { $0.category == "flour" && ($0.daysCover ?? 0) > 0 })
    }

    func testNeeds() throws {
        let out: InvNeedsOut = try load("inventory_needs")
        XCTAssertFalse(out.needs.isEmpty)
        XCTAssertTrue(out.needs.allSatisfy { ["ok", "soon", "now"].contains($0.level) })
        let oven = try XCTUnwrap(out.needs.first { $0.id == "eol-asset-oven" })
        XCTAssertEqual(oven.primary, "loan")
        XCTAssertNotNil(oven.options.first { $0.kind == "jinius_buy" }?.listings?.first { $0.growthPlan })
        XCTAssertFalse(oven.plainEl.isEmpty)
    }
}
