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
