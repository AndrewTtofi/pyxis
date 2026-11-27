// Decodes JSON captured from the real local API (PyxisTests/Fixtures) into the app's models. CC BY-SA 4.0.
import XCTest
@testable import Pyxis

final class DecodingTests: XCTestCase {
    private func load<T: Decodable>(_ name: String, as _: T.Type = T.self) throws -> T {
        let url = try XCTUnwrap(Bundle(for: Self.self).url(forResource: name, withExtension: "json"), "missing fixture \(name)")
        return try APIClient.decoder.decode(T.self, from: Data(contentsOf: url))
    }

    func testForecastDemoStory() throws {
        let f: Forecast = try load("forecast")
        XCTAssertEqual(f.summary.gapCents, 460_713)
        XCTAssertEqual(f.summary.lowestDate, "2027-02-12")
        XCTAssertEqual(f.points.count, 90)
        XCTAssertNotNil(f.summary.vat)
        XCTAssertFalse(f.signals?.isEmpty ?? true)
    }

    func testProposals() throws {
        let run: [Proposal] = try load("agents_run")
        XCTAssertEqual(run.count, 5)
        XCTAssertTrue(run.allSatisfy(\.isOpen))
        let batch = try XCTUnwrap(run.first { $0.kind == "payments.batch" })
        XCTAssertTrue(batch.movesMoney)
        XCTAssertEqual(batch.payload["payments"]?.array?.count, 3)
        let reminder = try XCTUnwrap(run.first { $0.kind == "collections.reminder" })
        XCTAssertNotNil(reminder.payload["email"]?["subject"]?.string)

        let after: [Proposal] = try load("proposals_after_plan")
        let offer = try XCTUnwrap(after.first { $0.agent == "financing" })
        XCTAssertEqual(offer.payload.int("amount_cents"), 100_000)
        XCTAssertEqual(offer.payload.double("apr"), 0.069)
        let executedBatch = try XCTUnwrap(after.first { $0.kind == "payments.batch" })
        XCTAssertEqual(executedBatch.result.string("raw_status"), "SUBMITTED")
    }

    func testGrowthPath() throws {
        let p: GrowthTrajectory = try load("growth_path")
        XCTAssertNil(p.application)
        XCTAssertEqual(p.loan.amountCents, 650_000)
        XCTAssertEqual(p.summary.paybackMonths, 9)
        XCTAssertEqual(p.summary.coverage, 12.2)
        XCTAssertEqual(p.why.busiestMonth, 12)
        let applied: GrowthTrajectory = try load("growth_path_applied")
        XCTAssertTrue(applied.bridgeApplied)
        XCTAssertNotNil(applied.application?.ref)
        XCTAssertGreaterThan(applied.points.last!.growthCents, applied.points.last!.planCents)
        let app: GrowthApplication = try load("growth_apply")
        XCTAssertEqual(app.status, "submitted")
    }

    func testBusinessLists() throws {
        let l: Ledger = try load("ledger")
        XCTAssertEqual(l.receivables.items.count, l.receivables.count)
        let o: OfferSavings = try load("offers_savings_business")
        XCTAssertEqual(o.items.first?.candidate.marketplace, "jinius")
        let po: OfferSavings = try load("offers_savings_personal")
        XCTAssertFalse(po.items.isEmpty)
        let c: CityOverview = try load("city_overview")
        XCTAssertTrue(c.sample)
        XCTAssertEqual(c.weeks.count, 13)
        XCTAssertNil(c.events.first { !$0.inForecast }?.effectCents)
        let r: Reports = try load("reports")
        XCTAssertFalse(r.months.isEmpty)
    }

    func testPersonal() throws {
        let o: PersonalOverview = try load("personal_overview")
        XCTAssertEqual(o.person.firstName, "Maria")
        XCTAssertEqual(o.netWorthCents, o.accounts.map(\.balanceCents).reduce(0, +))
        let s: PersonalSavings = try load("personal_savings")
        XCTAssertFalse(s.suggestions.isEmpty)
        let i: PersonalInvest = try load("personal_invest")
        XCTAssertEqual(Int(i.allocation.map(\.pct).reduce(0, +)), 100)
    }

    func testAssistantCards() throws {
        let owes: ChatResponse = try load("chat_who_owes")
        guard case let .list(_, items) = owes.cards.first else { return XCTFail("expected a list card") }
        XCTAssertEqual(items.count, 2)
        let nav = owes.actions.first { $0.href == "/invoices" }
        XCTAssertNotNil(nav)
        XCTAssertFalse(nav?.isCall ?? true)
        XCTAssertTrue(owes.actions.contains { $0.isCall })  // reminders / e-invoice, confirm first

        let afford: ChatResponse = try load("chat_afford_el")
        guard case let .afford(verdict, _, amount, _, alts) = afford.cards.first else { return XCTFail("expected afford") }
        XCTAssertEqual(verdict, "no")
        XCTAssertEqual(amount, 300_000)
        XCTAssertFalse(alts.isEmpty)
        XCTAssertTrue(afford.cards.contains { if case .forecast = $0 { true } else { false } })
    }

    func testCallActionRoundTrip() throws {
        let json = #"{"id":"a1","label":"Approve","method":"POST","path":"/proposals/12/approve","body":null,"done_label":"Approved","confirm":true}"#
        let a = try APIClient.decoder.decode(ChatAction.self, from: Data(json.utf8))
        XCTAssertTrue(a.isCall)
        XCTAssertEqual(a.doneLabel, "Approved")
        XCTAssertEqual(a.confirm, true)
    }

    func testProfileRoundTripKeepsFields() throws {
        let p: Profile = try load("profile")
        let data = try APIClient.encoder.encode(p)
        let obj = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
        for key in ["name", "owner_name", "sector", "city", "cash_buffer_cents", "brief_weekday", "account_type"] {
            XCTAssertNotNil(obj[key], key)
        }
    }
}
