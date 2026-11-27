// API models. Field names come from the FastAPI OpenAPI (snake_case, decoded with convertFromSnakeCase).
// Money is integer cents (EUR). Only the fields the app shows are declared; the rest are ignored. CC BY-SA 4.0.
import Foundation

// MARK: Connection, profile

nonisolated struct Connection: Codable, Sendable, Equatable {
    var connected: Bool
    var status: String?
    var subscriptionId: String?
    var accountCount: Int
    var mockMode: Bool
    var source: String?
}

nonisolated struct ConnectResponse: Codable, Sendable {
    var authorizeUrl: String
    var subscriptionId: String?
}

nonisolated struct ConnectRequest: Codable, Sendable {
    var returnTo: String?
}

nonisolated struct CallbackRequest: Codable, Sendable {
    var code: String
    var subscriptionId: String?
    var state: String?
}

nonisolated struct Integrations: Codable, Sendable {
    var mockMode: Bool
    var bank: String
    var jinius: String
    var smartCitySignal: Bool
}

nonisolated enum AccountType: String, Codable, Sendable, CaseIterable {
    case business, personal, both
    var hasBusiness: Bool { self != .personal }
    var hasPersonal: Bool { self != .business }
}

/// `GET /profile` (ProfileOut) and the body of `PUT /profile` (ProfileIn). PUT is a full replace, so the app
/// always sends back every field it read.
nonisolated struct Profile: Codable, Sendable {
    var name: String
    var ownerName: String
    var sector: String
    var city: String
    var vatNumber: String
    var email: String
    var language: String
    var cashBufferCents: Int
    var briefEnabled: Bool
    var briefWeekday: Int
    var alertShortfall: Bool
    var alertOverdue: Bool
    var accountType: AccountType?
}

nonisolated struct BankAccount: Codable, Sendable {
    var accountId: String
    var iban: String?
    var name: String
    var type: String
    var currency: String
}

nonisolated struct Balance: Codable, Sendable {
    var accountId: String
    var availableCents: Int
    var currentCents: Int
}

nonisolated struct AccountWithBalance: Codable, Sendable, Identifiable {
    var account: BankAccount
    var balance: Balance
    var id: String { account.accountId }
}

// MARK: Forecast

nonisolated struct Forecast: Codable, Sendable {
    var summary: ForecastSummary
    var points: [ForecastPoint]
    var events: [ForecastEvent]
    var signals: [CitySignal]?
}

nonisolated struct ForecastSummary: Codable, Sendable {
    nonisolated struct Vat: Codable, Sendable {
        var period: String
        var due: String
        var amountCents: Int
    }

    var today: String
    var openingBalanceCents: Int
    var lowestBalanceCents: Int
    var lowestDate: String
    var firstNegativeDate: String?
    var gapCents: Int
    var baselineLowestCents: Int
    var baselineGapCents: Int
    var atRiskCents: Int
    var vat: Vat?
    var bufferCents: Int?
    var firstBelowBufferDate: String?
}

nonisolated struct ForecastPoint: Codable, Sendable, Identifiable {
    var date: String
    var balanceCents: Int
    var baselineCents: Int
    var id: String { date }
}

nonisolated struct ForecastEvent: Codable, Sendable {
    var date: String
    var amountCents: Int
    var label: String
    var category: String
}

nonisolated struct CitySignal: Codable, Sendable, Identifiable {
    var id: String
    var name: String
    var nameEl: String
    var start: String
    var end: String
    var footfallIndex: Int
    var uplift: Double
}

// MARK: Agents

nonisolated struct Proposal: Codable, Sendable, Identifiable, Equatable {
    var id: Int
    var agent: String
    var kind: String
    var status: String
    var title: String
    var titleEl: String
    var rationale: String
    var rationaleEl: String
    var impactCents: Int
    var payload: [String: JSONValue]
    var result: [String: JSONValue]

    var isOpen: Bool { status == "proposed" }
    /// Approving it moves money (a payment batch or a rescheduled payment) or takes a loan.
    var movesMoney: Bool { kind.hasPrefix("payments.") || agent == "financing" }
}

// MARK: Growth

nonisolated struct GrowthTrajectory: Codable, Sendable {
    nonisolated struct Point: Codable, Sendable, Identifiable {
        var date: String
        var asIsCents: Int
        var planCents: Int
        var growthCents: Int
        var source: String
        var id: String { date }
    }

    nonisolated struct Summary: Codable, Sendable {
        var gainYearCents: Int
        var repaymentsYearCents: Int
        var netYearCents: Int
        var coverage: Double?
        var paybackMonths: Int?
    }

    nonisolated struct Loan: Codable, Sendable {
        var product: String
        var productEl: String
        var amountCents: Int
        var apr: Double
        var termMonths: Int
        var monthlyCents: Int
    }

    nonisolated struct WinWinItem: Codable, Sendable {
        var id: String
        var label: String
        var labelEl: String
        var valueCents: Int
    }

    nonisolated struct WinWin: Codable, Sendable {
        var business: [WinWinItem]
        var bank: [WinWinItem]
    }

    nonisolated struct Why: Codable, Sendable {
        var busiestMonth: Int
        var busiestMonthUpliftPct: Double
        var peakSharePct: Double
        var bigBillSupplier: String?
        var bigBillCents: Int?
        var bigBillDate: String?
        var vatCents: Int?
        var vatDate: String?
        var overdueCents: Int
    }

    var today: String
    var horizonEnd: String
    var points: [Point]
    var planApplied: Bool
    var bridgeApplied: Bool
    var application: GrowthApplication?
    var levers: [String]
    var summary: Summary
    var loan: Loan
    var winWin: WinWin
    var why: Why
}

nonisolated struct GrowthApplication: Codable, Sendable {
    var ref: String
    var status: String
    var levers: [String]
    var loanAmountCents: Int
    var monthlyCents: Int
    var netYearCents: Int
    var message: String
    var messageEl: String
}

nonisolated struct GrowthApplyRequest: Codable, Sendable {
    var levers: [String]
    var ovenUpliftPct: Int
    var marketplaceMonthCents: Int
}

// MARK: Ledger (invoices & bills)

nonisolated struct Ledger: Codable, Sendable {
    nonisolated struct Invoice: Codable, Sendable, Identifiable {
        var invoiceId: String
        var number: String
        var customerName: String
        var issueDate: String
        var dueDate: String
        var amountCents: Int
        var state: String
        var daysOverdue: Int
        var expectedDate: String?
        var reminderSentOn: String?
        var id: String { invoiceId }
    }

    nonisolated struct Bill: Codable, Sendable, Identifiable {
        var billId: String
        var supplierName: String
        var description: String
        var dueDate: String
        var amountCents: Int
        var state: String
        var payDate: String?
        var id: String { billId }
    }

    nonisolated struct Receivables: Codable, Sendable {
        var totalCents: Int
        var overdueCents: Int
        var atRiskCents: Int
        var count: Int
        var items: [Invoice]
    }

    nonisolated struct Payables: Codable, Sendable {
        var totalCents: Int
        var scheduledCents: Int
        var count: Int
        var items: [Bill]
    }

    var today: String
    var receivables: Receivables
    var payables: Payables
}

// MARK: Offers

nonisolated struct Offer: Codable, Sendable {
    var id: String
    var supplier: String
    var supplierCity: String?
    var category: String
    var product: String
    var productEl: String
    var unit: String
    var unitEl: String
    var unitPriceCents: Int
    var deliveryDays: Int?
    var rating: Double?
    var marketplace: String?
}

nonisolated struct SavingItem: Codable, Sendable, Identifiable {
    var id: String
    var category: String
    var current: Offer
    var candidate: Offer
    var sameQuality: Bool
    var reasons: [String]
    var reasonsEl: [String]
    var savingYearCents: Int
    var savingPct: Double
    var status: String
    var title: String
    var titleEl: String
    var basis: String?
    var basisEl: String?
    var message: String?
    var messageEl: String?
}

nonisolated struct OfferSavings: Codable, Sendable {
    var workspace: String
    var totalYearCents: Int
    var openYearCents: Int
    var switchedYearCents: Int
    var items: [SavingItem]
    var sourceNote: String
    var sourceNoteEl: String
}

// MARK: Smart Nicosia

nonisolated struct CityOverview: Codable, Sendable {
    nonisolated struct Shop: Codable, Sendable {
        var street: String
        var area: String
        var sector: String
    }

    nonisolated struct Week: Codable, Sendable, Identifiable {
        var start: String
        var end: String
        var footfallIndex: Int
        var expectedSalesCents: Int
        var normalSalesCents: Int
        var effectCents: Int
        var id: String { start }
    }

    nonisolated struct Event: Codable, Sendable, Identifiable {
        var id: String
        var kind: String
        var name: String
        var place: String?
        var start: String
        var end: String
        var inForecast: Bool
        var footfallIndex: Int?
        var uplift: Double?
        var effectCents: Int?
    }

    nonisolated struct Suggestion: Codable, Sendable, Identifiable {
        var id: String
        var partner: String
        var title: String
        var body: String
        var href: String?
        var cta: String?
    }

    var today: String
    var sample: Bool
    var sourceLabel: String
    var sourceNote: String
    var shop: Shop
    var signalEnabled: Bool
    var weeks: [Week]
    var events: [Event]
    var expectedSalesCents: Int
    var normalSalesCents: Int
    var totalEffectCents: Int
    var suggestions: [Suggestion]
}

// MARK: Reports

nonisolated struct Reports: Codable, Sendable {
    nonisolated struct Month: Codable, Sendable, Identifiable {
        var month: String
        var partial: Bool
        var inCents: Int
        var outCents: Int
        var netCents: Int
        var id: String { month }
    }

    nonisolated struct Customer: Codable, Sendable, Identifiable {
        var name: String
        var invoicedCents: Int
        var share: Double
        var avgDaysLate: Double?
        var outstandingCents: Int
        var overdueCents: Int
        var id: String { name }
    }

    nonisolated struct Supplier: Codable, Sendable, Identifiable {
        var name: String
        var spentCents: Int
        var share: Double
        var id: String { name }
    }

    nonisolated struct Key: Codable, Sendable {
        var avgSalesCents: Int
        var avgRunningCostsCents: Int
        var avgLeftCents: Int
        var balanceCents: Int
        var runwayDays: Int?
        var avgDaysToPay: Double?
        var outstandingCents: Int
        var overdueCents: Int
    }

    var today: String
    var months: [Month]
    var customers: [Customer]
    var suppliers: [Supplier]
    var key: Key
}

// MARK: Personal

nonisolated struct PersonalOverview: Codable, Sendable {
    nonisolated struct Person: Codable, Sendable {
        var name: String
        var firstName: String
    }

    nonisolated struct Account: Codable, Sendable, Identifiable {
        var id: String
        var kind: String
        var name: String
        var nameEl: String?
        var ibanMasked: String?
        var balanceCents: Int
    }

    nonisolated struct Month: Codable, Sendable {
        var label: String
        var incomeCents: Int
        var spentCents: Int
        var savedCents: Int
        var savingsRatePct: Double
        var daysLeft: Int
    }

    nonisolated struct Category: Codable, Sendable, Identifiable {
        var key: String
        var label: String
        var labelEl: String
        var spentCents: Int
        var budgetCents: Int
        var lastMonthCents: Int
        var id: String { key }
    }

    nonisolated struct Upcoming: Codable, Sendable {
        var date: String
        var label: String
        var labelEl: String
        var amountCents: Int
    }

    nonisolated struct Insight: Codable, Sendable, Identifiable {
        var id: String
        var title: String
        var titleEl: String
        var yearlySavingCents: Int
    }

    var person: Person
    var asOf: String
    var netWorthCents: Int
    var accounts: [Account]
    var month: Month
    var categories: [Category]
    var upcoming: [Upcoming]
    var insights: [Insight]
}

nonisolated struct PersonalSavings: Codable, Sendable {
    nonisolated struct EmergencyFund: Codable, Sendable {
        var targetCents: Int
        var currentCents: Int
        var monthsCovered: Double
        var targetMonths: Int
    }

    nonisolated struct Goal: Codable, Sendable, Identifiable {
        var id: Int
        var name: String
        var targetCents: Int
        var savedCents: Int
        var targetDate: String
        var monthlyNeededCents: Int
        var onTrack: Bool
    }

    nonisolated struct Subscription: Codable, Sendable, Identifiable {
        var merchant: String
        var monthlyCents: Int
        var flag: String?
        var id: String { merchant }
    }

    nonisolated struct Suggestion: Codable, Sendable, Identifiable {
        var id: String
        var kind: String
        var title: String
        var titleEl: String
        var body: String
        var bodyEl: String
        var yearlySavingCents: Int
        var actionLabel: String
        var actionLabelEl: String
        var status: String

        /// Approving it moves money between accounts.
        var movesMoney: Bool { kind == "move_idle_cash" }
    }

    var emergencyFund: EmergencyFund
    var goals: [Goal]
    var subscriptions: [Subscription]
    var suggestions: [Suggestion]
}

nonisolated struct GoalRequest: Codable, Sendable {
    var name: String
    var targetCents: Int
    var targetDate: String
}

nonisolated struct ContributeRequest: Codable, Sendable {
    var amountCents: Int
}

nonisolated struct PersonalInvest: Codable, Sendable {
    nonisolated struct Profile: Codable, Sendable {
        var risk: String
        var horizonYears: Int
        var monthlyCents: Int
    }

    nonisolated struct Slice: Codable, Sendable, Identifiable {
        var key: String
        var label: String
        var labelEl: String
        var pct: Double
        var id: String { key }
    }

    nonisolated struct ProjectionPoint: Codable, Sendable, Identifiable {
        var year: Int
        var cashCents: Int
        var investedCents: Int
        var id: Int { year }
    }

    nonisolated struct Product: Codable, Sendable, Identifiable {
        var id: String
        var name: String
        var nameEl: String
        var provider: String
        var kind: String
        var risk: Int
        var expectedReturnPct: Double
        var minCents: Int
        var liquidity: String
        var liquidityEl: String
        var description: String
        var descriptionEl: String
        var fits: Bool
    }

    nonisolated struct Holding: Codable, Sendable, Identifiable {
        var productId: String
        var amountCents: Int
        var since: String
        var id: String { productId }
    }

    var investableCents: Int
    var profile: Profile
    var allocation: [Slice]
    var expectedReturnPct: Double
    var projection: [ProjectionPoint]
    var products: [Product]
    var holdings: [Holding]
    var disclaimer: String
    var disclaimerEl: String
}

nonisolated struct InvestOrder: Codable, Sendable {
    var productId: String
    var amountCents: Int
}
