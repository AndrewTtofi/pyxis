// Data for the business overview (web/components/dashboard.tsx). CC BY-SA 4.0.
import Foundation
import Observation

@Observable
final class BusinessOverviewModel {
    var forecast: Forecast?
    var path: GrowthTrajectory?
    var proposals: [Proposal]?
    var loadError: String?
    var actionError: String?
    var busy: Set<Int> = []
    var growthSending = false
    /// Set by screens that only show proposals, so they don't start the agents again.
    var ranAgents = false

    // Home's greeting and tab counts (web/components/home/business-home.tsx).
    /// The owner's first name for the greeting; empty for imported data (no name to greet).
    var ownerName: String?
    var movesCount: Int?
    var oppsCount: Int?

    /// Every open proposal, as the web's "Decisions (n)".
    var openCount: Int { (proposals ?? []).filter(\.isOpen).count }

    /// The bridge offer: the financing agent's proposal, open or already taken.
    var offer: Proposal? {
        proposals?.first { $0.agent == "financing" && ($0.status == "proposed" || $0.status == "executed") }
    }

    var planItems: [Proposal] { (proposals ?? []).filter { $0.agent != "financing" } }
    var pending: [Proposal] { planItems.filter(\.isOpen) }
    var done: [Proposal] { planItems.filter { !$0.isOpen } }

    /// "Now grow" appears after the bridge (or once applied), as on the web.
    var showGrowth: Bool {
        guard let path, path.loan.amountCents > 0 else { return false }
        return offer?.status == "executed" || path.application != nil
    }

    func load(_ api: APIClient) async {
        loadError = nil
        do {
            async let f: Forecast = api.get("/forecast")
            async let p: GrowthTrajectory = api.get("/financing/growth/path")
            if ranAgents {
                proposals = try await api.get("/proposals")
            } else {
                // Start the agents once per visit, like the web dashboard.
                proposals = try await api.post("/agents/run")
                ranAgents = true
            }
            forecast = try await f
            path = try? await p
        } catch is CancellationError {
        } catch {
            loadError = error.localizedDescription
        }
    }

    /// The greeting's name and the counts on the Home tabs (Next moves, Opportunities).
    func loadHome(_ api: APIClient, lang: Lang, profile: Profile?) async {
        async let status: ImportStatus? = try? api.get("/import/status")
        async let moves: NextActions? = try? api.get("/actions/next?workspace=business&lang=\(lang.rawValue)&limit=20")
        async let opps: OpportunitiesResponse? = try? api.get("/opportunities")
        let imported = await status?.business.source == "import"
        var owner = profile?.ownerName
        if owner == nil { owner = (try? await api.get("/profile", as: Profile.self))?.ownerName }
        ownerName = imported ? "" : (owner ?? "")
        let hidden = NextMovesSection.hiddenToday()
        if let m = await moves { movesCount = m.actions.filter { !$0.isPlan && !hidden.contains($0.id) }.count }
        if let o = await opps { oppsCount = o.open }
    }

    func approve(_ ids: [Int], api: APIClient) async {
        actionError = nil
        busy = Set(ids)
        for id in ids {
            do {
                let _: Proposal = try await api.post("/proposals/\(id)/approve")
            } catch {
                actionError = error.localizedDescription
                break
            }
        }
        busy = []
    }

    func reject(_ id: Int, api: APIClient) async {
        actionError = nil
        busy = [id]
        do {
            let _: Proposal = try await api.post("/proposals/\(id)/reject")
        } catch {
            actionError = error.localizedDescription
        }
        busy = []
    }

    func applyGrowth(api: APIClient) async -> Bool {
        growthSending = true
        defer { growthSending = false }
        do {
            let levers = path?.levers.isEmpty == false ? path!.levers : ["oven", "marketplace", "suppliers"]
            let _: GrowthApplication = try await api.post(
                "/financing/growth/apply",
                GrowthApplyRequest(levers: levers, ovenUpliftPct: 8, marketplaceMonthCents: 90_000))
            return true
        } catch {
            return false
        }
    }
}
