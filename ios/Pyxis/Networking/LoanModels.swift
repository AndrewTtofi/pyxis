// Smart loans (api/app/routers/loans.py): quote, application, the bank's decision.
// Mirrors web/lib/loans-api.ts (snake_case → camelCase by the decoder). CC BY-SA 4.0.
import Foundation

nonisolated struct LoanQuoteRequest: Codable, Sendable {
    var workspace: String
    var purpose: String
    var amountCents: Int
    var merchant: String?
    var offerId: String?
}

nonisolated struct LoanApplyRequest: Codable, Sendable {
    var workspace: String
    var quoteId: Int
    var optionId: String
    var consent: Bool
    var lang: String
}

nonisolated struct LoanFactor: Codable, Sendable, Identifiable {
    var key: String
    var status: String  // good | ok | weak | bad
    var labelEn: String
    var labelEl: String
    var valueEn: String
    var valueEl: String
    var reasonEn: String
    var reasonEl: String
    var id: String { key }
}

nonisolated struct LoanRisk: Codable, Sendable {
    var grade: String
    var score: Double
    var submittable: Bool
    var headlineEn: String
    var headlineEl: String
    var factors: [LoanFactor]
    var improveEn: [String]
    var improveEl: [String]
}

nonisolated struct LoanOption: Codable, Sendable, Identifiable {
    var id: String
    var kind: String
    var productEn: String
    var productEl: String
    var amountCents: Int
    var termMonths: Int
    var apr: Double
    var monthlyCents: Int
    var totalInterestCents: Int
    var totalRepayableCents: Int
    var firstPayment: String
    var lowestCents: Int?
    var lowestDate: String?
    var freeMonthlyAfterCents: Int?
    var risk: LoanRisk
    var summaryEn: String
    var summaryEl: String
}

nonisolated struct LoanQuote: Codable, Sendable {
    nonisolated struct FreeFix: Codable, Sendable, Identifiable {
        var titleEn: String
        var titleEl: String
        var cents: Int
        var href: String
        var id: String { titleEn }
    }

    nonisolated struct Affordability: Codable, Sendable {
        var cashVerdict: String
        var recommend: String  // cash | fix_first | loan
        var headlineEn: String
        var headlineEl: String
        var detailEn: String
        var detailEl: String
        var freeFixes: [FreeFix]
    }

    nonisolated struct Shared: Codable, Sendable {
        var en: [String]
        var el: [String]
        var notSharedEn: String
        var notSharedEl: String
    }

    var id: Int
    var workspace: String
    var purpose: String
    var amountCents: Int
    var affordability: Affordability
    var options: [LoanOption]
    var recommendedOptionId: String
    var risk: LoanRisk
    var shared: Shared
}

nonisolated struct LoanDecision: Codable, Sendable {
    var decision: String  // preapproved | conditional | declined
    var amountCents: Int
    var termMonths: Int
    var apr: Double
    var monthlyCents: Int
    var conditions: [String]
    var conditionsEl: [String]
    var expiresAt: String
    var reason: String
    var reasonEl: String
}

nonisolated struct LoanApplication: Codable, Sendable, Identifiable {
    var id: Int
    var ref: String
    var workspace: String
    var status: String  // submitted | in_review | decided | accepted
    var statusEn: String
    var statusEl: String
    var purpose: String
    var amountCents: Int
    var riskGrade: String
    var decision: LoanDecision?
    var canAccept: Bool
    var packUrl: String

    var waiting: Bool { status == "submitted" || status == "in_review" }
}

nonisolated struct LoanApplications: Codable, Sendable {
    var applications: [LoanApplication]
}

/// A loan to quote, handed to the loans screen by an entry point (Can I afford it?, the assistant).
nonisolated struct LoanRequest: Hashable, Sendable {
    var purpose: String
    var amountCents: Int
    var merchant: String?
    var applicationId: Int?
}
