// The path to a goal (GET /personal/goals/{id}/path), Jinius picks (GET /personal/picks) and spending tips
// (GET /personal/tips). Mirrors web/lib/goal-path-api.ts and web/lib/picks-api.ts; contract in
// docs/personal-api.md. CC BY-SA 4.0.
import Foundation

// MARK: The path to a goal

nonisolated struct GoalPath: Decodable, Sendable {
    nonisolated struct Reach: Decodable, Sendable {
        let without: String?
        let with: String?
        let monthsSooner: Int
    }

    let goalId: Int
    let kind: String  // simple | mortgage | car
    let name: String
    let nameEl: String
    let targetCents: Int
    let savedCents: Int
    let leftCents: Int
    let targetDate: String
    let monthlyNeededCents: Int
    let plannedCents: Int
    let affordable: Bool
    let affordableWithPath: Bool
    let affordableEn: String
    let affordableEl: String
    let reach: Reach
    let headlineEn: String
    let headlineEl: String
    let done: Int
    let total: Int
    let steps: [PathStep]
    let indicativeEn: String
    let indicativeEl: String

    /// "ok" (it fits), "soon" (tight: fits with the path), "now" (doesn't fit yet), like the web badge.
    var fit: String { affordable ? "ok" : affordableWithPath ? "soon" : "now" }
}

nonisolated struct PathStep: Decodable, Sendable, Identifiable {
    let id: String  // save | free_up | jinius | boc
    let n: Int
    let who: String  // you | pyxis | boc | jinius
    let whoLabel: String
    let whoLabelEl: String
    let partner: String  // boc | jinius
    let status: String  // done | next | todo
    let optional: Bool
    let title: String
    let titleEl: String
    let how: String
    let howEl: String
    let brings: String
    let bringsEl: String
    let action: PathAction?
    let cuts: [PathCut]?
}

/// One main button per step: `post` (confirm first, then the API's audited endpoint), `link` (a web route mapped to a
/// native screen) or `jinius` (the marketplace listing found with `query`, bought with the usual flow).
nonisolated struct PathAction: Decodable, Sendable {
    let kind: String
    let label: String
    let labelEl: String
    let path: String?
    let body: JSONValue?
    let confirm: String?
    let confirmEl: String?
    let href: String?
    let listingId: String?
    let query: String?
}

nonisolated struct PathCut: Decodable, Sendable, Identifiable {
    let id: String
    let source: String  // pyxis | jinius
    let title: String
    let titleEl: String
    let monthlyCents: Int
    let status: String  // open | taken
}

// MARK: Picked for you on the Jinius Marketplace

nonisolated struct PersonalPicks: Decodable, Sendable {
    nonisolated struct Interest: Decodable, Sendable, Identifiable {
        let key: String
        let label: String
        let labelEl: String
        let source: String
        let merchant: String
        let why: String
        let whyEl: String
        let note: String?
        let noteEl: String?
        let listingIds: [String]
        var id: String { key }
    }

    let interests: [Interest]
    /// Marketplace listings (as in /marketplace/search) with `interest`, `why` and `reason`.
    let items: [MarketListing]
    let balanceCents: Int?
    let sourceNote: String
    let sourceNoteEl: String
}

// MARK: Spending tips

nonisolated struct SpendingTip: Decodable, Sendable, Identifiable {
    nonisolated struct Action: Decodable, Sendable {
        let type: String  // link | do
        let href: String?
        let label: String
        let labelEl: String
        let confirm: String?
        let confirmEl: String?
    }

    let id: String
    let category: String
    let partner: String  // jinius | boc | pyxis
    let title: String
    let titleEl: String
    let why: String
    let whyEl: String
    let figureCents: Int
    let figure: String  // year | now | price
    let hint: String
    let hintEl: String
    let action: Action
    let status: String  // proposed | approved | dismissed
    let done: String?
    let doneEl: String?

    /// Open tips and the ones approved here (they show what was done); "Not now" hides a tip.
    static func visible(_ tips: [SpendingTip]) -> [SpendingTip] { tips.filter { $0.status != "dismissed" } }

    /// One short line per category for the bars: the first open tip of that category (web `tipHints`).
    static func hints(_ tips: [SpendingTip], _ t: Strings) -> [String: String] {
        var out: [String: String] = [:]
        for x in tips where x.status == "proposed" && out[x.category] == nil { out[x.category] = t.pick(x.hint, x.hintEl) }
        return out
    }
}
