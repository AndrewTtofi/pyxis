// Personal-side features (mirrors web/lib/b2c-api.ts): staff get Pyxis free (/staff), checkout
// instalments on Jinius (/loans/quote kind "checkout", /marketplace/checkout) and big goals
// (/personal/goals/big). Keys arrive in snake_case and decode with .convertFromSnakeCase. CC BY-SA 4.0.
import Foundation

nonisolated struct GuideStep: Decodable, Sendable, Identifiable {
    let key: String
    let who: String
    let status: String  // done | next | todo
    let titleEn: String
    let titleEl: String
    let howEn: String
    let howEl: String
    var id: String { key }
}

nonisolated struct SalaryPackage: Decodable, Sendable {
    nonisolated struct Item: Decodable, Sendable, Identifiable {
        let icon: String
        let en: String
        let el: String
        var id: String { icon }
    }
    let headlineEn: String
    let headlineEl: String
    let items: [Item]
    let labelEn: String
    let labelEl: String
}

nonisolated struct StaffOverview: Decodable, Sendable {
    nonisolated struct Person: Decodable, Sendable, Identifiable {
        let id: String
        let name: String
        let bank: String
        let status: String
        let code: String?
        let link: String?
        let textEn: String?
        let textEl: String?
        let payrollSwitched: Bool
    }
    nonisolated struct Counts: Decodable, Sendable {
        let total: Int
        let invited: Int
        let joined: Int
        let accountsOpened: Int
        let atBoc: Int
    }
    nonisolated struct Benefit: Decodable, Sendable {
        let feesWaived: Bool
        let linesEn: [String]
        let linesEl: [String]
        let labelEn: String
        let labelEl: String
    }
    let business: String
    let payrollPaid: Bool
    let people: [Person]
    let counts: Counts
    let package: SalaryPackage
    let ownerBenefit: Benefit
    let offerEn: String
    let offerEl: String
    let sharedEn: [String]
    let sharedEl: [String]
    let notSharedEn: String
    let notSharedEl: String
    let steps: [GuideStep]
    let demo: Bool
}

nonisolated struct StaffInviteBody: Encodable, Sendable {
    nonisolated struct Person: Encodable, Sendable { let id: String; let contact: String }
    let consent = true
    let people: [Person]
    let lang: String
}

nonisolated struct GoalFactor: Decodable, Sendable, Identifiable {
    let key: String
    let status: String
    let labelEn: String
    let labelEl: String
    let valueEn: String
    let valueEl: String
    let reasonEn: String
    let reasonEl: String
    var id: String { key }
}

nonisolated struct Readiness: Decodable, Sendable {
    nonisolated struct Preapproval: Decodable, Sendable { let kind: String; let purpose: String; let amountCents: Int; let goalId: Int }
    nonisolated struct Application: Decodable, Sendable { let id: Int; let ref: String; let status: String; let statusEn: String; let statusEl: String }
    nonisolated struct Loan: Decodable, Sendable { let amountCents: Int; let termMonths: Int; let monthlyCents: Int; let labelEn: String; let labelEl: String }
    let kind: String
    let score: Int
    let ready: Bool
    let fits: Bool
    let sentenceEn: String
    let sentenceEl: String
    let progressPct: Int
    let progressEn: String
    let progressEl: String
    let factors: [GoalFactor]
    let loan: Loan
    let preapproval: Preapproval
    let application: Application?
    let steps: [GuideStep]
}

nonisolated struct BigGoal: Decodable, Sendable, Identifiable {
    nonisolated struct Big: Decodable, Sendable { let template: String; let kind: String; let priceCents: Int; let monthlyCents: Int }
    nonisolated struct StandingOrder: Decodable, Sendable { let amountCents: Int }
    let id: Int
    let name: String
    let nameEl: String
    let targetCents: Int
    let savedCents: Int
    let standingOrder: StandingOrder?
    let big: Big
    let readiness: Readiness
}

nonisolated struct GoalTemplate: Decodable, Sendable, Identifiable {
    nonisolated struct Example: Decodable, Sendable { let depositCents: Int; let monthlyCents: Int; let months: Int; let readyBy: String }
    let key: String
    let nameEn: String
    let nameEl: String
    let hintEn: String
    let hintEl: String
    let priceCents: Int
    let place: String
    let depositPct: Int
    let example: Example
    var id: String { key }
}

nonisolated struct BigGoals: Decodable, Sendable {
    let goals: [BigGoal]
    let big: [GoalTemplate]
    let rulesEn: String
    let rulesEl: String
}

nonisolated struct BigGoalBody: Encodable, Sendable { let template: String; let priceCents: Int; let place: String }
nonisolated struct StandingOrderBody: Encodable, Sendable { let amountCents: Int; var frequency = "MONTHLY" }

nonisolated struct KindQuoteBody: Encodable, Sendable {
    var workspace = "personal"
    let purpose: String
    let amountCents: Int
    var merchant: String?
    var offerId: String?
    let kind: String
    var goalId: Int?
}

nonisolated struct KindQuote: Decodable, Sendable {
    nonisolated struct Option: Decodable, Sendable, Identifiable {
        nonisolated struct Risk: Decodable, Sendable { let grade: String }
        let id: String
        let termMonths: Int
        let apr: Double
        let monthlyCents: Int
        let productEn: String
        let productEl: String
        let summaryEn: String
        let summaryEl: String
        let risk: Risk
    }
    nonisolated struct Checkout: Decodable, Sendable {
        let available: Bool
        let grade: String
        let sentenceEn: String
        let sentenceEl: String
        let merchantPaidEn: String
        let merchantPaidEl: String
        let alternativeEn: String?
        let alternativeEl: String?
    }
    nonisolated struct Shared: Decodable, Sendable { let en: [String]; let el: [String] }
    let id: Int
    let options: [Option]
    let recommendedOptionId: String
    let checkout: Checkout?
    let shared: Shared
}

nonisolated struct CheckoutBody: Encodable, Sendable {
    let listingId: String
    let quoteId: Int
    let optionId: String
    let consent = true
    let lang: String
}

nonisolated struct CheckoutResult: Decodable, Sendable {
    nonisolated struct Order: Decodable, Sendable {
        nonisolated struct Instalments: Decodable, Sendable { let count: Int; let monthlyCents: Int }
        nonisolated struct MerchantPayment: Decodable, Sendable { let labelEn: String; let labelEl: String }
        let ref: String
        let instalments: Instalments?
        let merchantPayment: MerchantPayment?
    }
    let order: Order?
}

nonisolated struct InstalmentSuggest: Decodable, Sendable {
    let available: Bool
    let instalments: Int
    let monthlyCents: Int
}

nonisolated struct ApplyBody: Encodable, Sendable {
    var workspace = "personal"
    let quoteId: Int
    let optionId: String
    let consent = true
    let lang: String
}

nonisolated struct AppliedOut: Decodable, Sendable { let id: Int; let ref: String; let status: String; let statusEn: String; let statusEl: String }
