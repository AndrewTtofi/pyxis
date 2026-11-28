// All transactions: decoding of the list (business and personal), the summary and the PUT answer (fixtures from a
// local API in mock mode, demo data only), the query the filters build and how Undo is worked out. CC BY-SA 4.0.
import XCTest
@testable import Pyxis

final class TransactionsTests: XCTestCase {
    private func load<T: Decodable>(_ name: String, as _: T.Type = T.self) throws -> T {
        let url = try XCTUnwrap(Bundle(for: Self.self).url(forResource: name, withExtension: "json"), "missing fixture \(name)")
        return try APIClient.decoder.decode(T.self, from: Data(contentsOf: url))
    }

    func testBusinessList() throws {
        let p: TxPage = try load("transactions_business")
        XCTAssertEqual(p.items.count, 3)
        XCTAssertEqual(p.pageSize, 3)
        XCTAssertEqual(p.pageCount, Int((Double(p.total) / 3).rounded(.up)))
        XCTAssertTrue(p.items.allSatisfy { $0.type == "suppliers" && $0.amountCents < 0 && $0.changed == nil })
        XCTAssertNotNil(p.items.first?.accountId)
        XCTAssertFalse(p.items.first?.categoryLabelEl.isEmpty ?? true)
        // The summary is for the whole filter; by_type ignores the type filter (one count per chip).
        XCTAssertEqual(p.summary.count, p.total)
        XCTAssertEqual(p.summary.netCents, p.summary.inCents + p.summary.outCents)
        XCTAssertTrue(p.summary.byType.contains { $0.key == "expenses" })
        XCTAssertEqual(p.summary.byType.first { $0.key == "suppliers" }?.count, p.total)
        XCTAssertTrue(p.categories.allSatisfy { $0.type != nil })
        XCTAssertEqual(p.accounts.count, 2)
    }

    func testPersonalList() throws {
        let p: TxPage = try load("transactions_personal")
        XCTAssertTrue(p.accounts.isEmpty)
        XCTAssertTrue(p.items.allSatisfy { $0.accountId == nil && $0.accountName == nil })
        XCTAssertTrue(p.types.contains { $0.key == "everyday" })
    }

    func testPutAnswerAndUndo() throws {
        let c: TxChange = try load("transactions_put")
        XCTAssertEqual(c.item.category, "card_payment")
        XCTAssertEqual(c.item.changed, "counterparty")
        XCTAssertEqual(c.previous.category, "supplier")
        XCTAssertNil(c.previous.changed)
        // Undo of a first change: back to Pyxis's choice (DELETE).
        let u = TxUndo(id: c.item.id, previous: c.previous, nowChanged: c.item.changed)
        XCTAssertNil(u.previousChanged)
        XCTAssertFalse(u.resetFirst)
        // A rule over a one-off choice: DELETE first, then PUT the one-off back.
        let r = TxUndo(id: "x", previous: .init(category: "rent", changed: "transaction"), nowChanged: "counterparty")
        XCTAssertTrue(r.resetFirst)
        XCTAssertEqual(TxUndo.path("357012345601-TX00339"), "/transactions/357012345601-TX00339/category")
        XCTAssertEqual(TxUndo.path("a/b c"), "/transactions/a%2Fb%20c/category")
    }

    func testQuery() {
        var f = TxFilters()
        XCTAssertEqual(f.query(workspace: "business"), "workspace=business")
        XCTAssertEqual(f.moreCount, 0)
        f.type = "payroll"
        f.q = " Troodos "
        f.sort = "amount"
        f.direction = "out"
        f.onlyChanged = true
        f.from = Fmt.day("2026-10-01")
        let q = f.query(workspace: "personal", page: 2, pageSize: 10)
        for part in ["workspace=personal", "type=payroll", "q=Troodos", "direction=out", "changed=true", "from=2026-10-01",
                     "sort=amount", "order=desc", "page=2", "page_size=10"] {
            XCTAssertTrue(q.contains(part), "\(part) in \(q)")
        }
        XCTAssertEqual(f.moreCount, 3)
        f.q = "A+B"
        XCTAssertTrue(f.query(workspace: "business").contains("q=A%2BB"))
    }
}
