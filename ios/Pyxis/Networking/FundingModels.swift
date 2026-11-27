// Cash or loan? and Can I hire? (GET /funding/compare, /funding/hire, /funding/nudge, POST /funding/accept)
// and guided plans (GET /plans, /plans/next, POST /plans/{id}/steps/{step}/complete). Decoded with
// convertFromSnakeCase; money is integer cents. CC BY-SA 4.0.
import Foundation

nonisolated struct FundingComparison: Decodable, Sendable {
    struct Purchase: Decodable, Sendable {
        let key: String
        let label: String
        let labelEl: String
        let amountCents: Int
        let date: String
    }
    struct Option: Decodable, Sendable {
        let id: String
        let title: String
        let titleEl: String
        let lowestCents: Int
        let lowestDate: String
        let yearEndCents: Int
        let owedCents: Int
        let monthsUnderSafety: Int
        let hireMonth: String?
        let blocks: [String]
        let blocksEl: [String]
    }
    struct Use: Decodable, Sendable, Identifiable {
        let id: String
        let title: String
        let titleEl: String
        let detail: String
        let detailEl: String
        let valueCents: Int
        let best: Bool
    }
    struct LoanTerms: Decodable, Sendable {
        let product: String
        let productEl: String
        let amountCents: Int
        let termMonths: Int
        let monthlyCents: Int
        let totalInterestCents: Int
        let grade: String?
    }
    struct Point: Decodable, Sendable, Identifiable {
        let date: String
        let cashCents: Int
        let loanCents: Int
        var id: String { date }
    }
    let purchase: Purchase
    let recommendation: String
    let headline: String
    let headlineEl: String
    let reason: String
    let reasonEl: String
    let forYou: String
    let forYouEl: String
    let forBank: String
    let forBankEl: String
    let netVsCashCents: Int
    let cash: Option
    let loan: Option
    let loanTerms: LoanTerms
    let uses: [Use]
    let hire: HirePlan?
    let path: [Point]
    let preApproveHref: String
    let disclaimer: String
    let disclaimerEl: String
}

nonisolated struct HirePlan: Decodable, Sendable {
    struct Cost: Decodable, Sendable {
        let salaryMonthCents: Int
        let employerMonthCents: Int
        let thirteenthCents: Int
        let monthCents: Int
        let yearCents: Int
    }
    struct Product: Decodable, Sendable {
        let product: String
        let productEl: String
        let amountCents: Int
        let why: String
        let whyEl: String
    }
    let cost: Cost
    let withOven: Bool
    let combinedPeakPct: Double
    let gainMonthCents: Int
    let start: String?
    let paybackMonth: String?
    let paybackMonths: Int?
    let cashNeededCents: Int
    let yearNetCents: Int
    let paysForItself: Bool
    let payrollNowCents: Int
    let payrollAfterCents: Int
    let headline: String
    let headlineEl: String
    let detail: String
    let detailEl: String
    let product: Product?
    let staffInviteHref: String?
    let payrollHref: String
    let disclaimer: String
    let disclaimerEl: String
}

nonisolated struct FundingNudge: Decodable, Sendable {
    let show: Bool
    let recommendation: String?
    let text: String
    let textEl: String
    let href: String
}

nonisolated struct GuidedPlanOut: Decodable, Sendable, Identifiable {
    struct Action: Decodable, Sendable {
        let label: String
        let labelEl: String
        let href: String?
    }
    struct Step: Decodable, Sendable, Identifiable {
        let id: String
        let n: Int
        let title: String
        let titleEl: String
        let how: String
        let howEl: String
        let who: String
        let whoLabel: String
        let whoLabelEl: String
        let due: String?
        let status: String
        let action: Action?
        let draft: String?
        let draftEl: String?
    }
    let id: Int
    let status: String
    let title: String
    let titleEl: String
    let summary: String
    let summaryEl: String
    let done: Int
    let total: Int
    let steps: [Step]
}

nonisolated struct GuidedPlanList: Decodable, Sendable { let plans: [GuidedPlanOut] }

nonisolated struct GuidedNext: Decodable, Sendable {
    struct Next: Decodable, Sendable {
        let planId: Int
        let title: String
        let titleEl: String
        let done: Int
        let total: Int
        let step: GuidedPlanOut.Step
    }
    let next: Next?
}

nonisolated struct FundingAccepted: Decodable, Sendable {
    let proposalId: Int?
    let plan: GuidedPlanOut
}

nonisolated struct FundingAcceptBody: Encodable, Sendable {
    let purchase: String
}
