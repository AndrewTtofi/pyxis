// Models for the Jinius hub (GET /jinius/*), the Smart Nicosia extras (GET /city/fees, /city/roadworks,
// /city/weather, /city/parking-pricing) and the growth plan (GET /financing/growth). Same contract as
// web/lib/jinius-api.ts, web/lib/city-api.ts and web/lib/growth-api.ts. CC BY-SA 4.0.
import Foundation

// MARK: Jinius (mock until the API is shared)

nonisolated struct JiniusActivity: Decodable, Sendable {
    nonisolated struct Invoices: Decodable, Sendable {
        let sent: Int, sentCents: Int
        let paid: Int, paidCents: Int
        let open: Int, openCents: Int
        let overdue: Int, overdueCents: Int
    }

    nonisolated struct PublicInvoice: Decodable, Sendable, Identifiable {
        let invoiceId: String
        let number: String
        let customerName: String
        let amountCents: Int
        let issueDate: String
        let dueDate: String
        let promiseDate: String
        let status: String
        let paidDate: String?
        let daysToPay: Int?
        let withinPromise: Bool?
        var id: String { invoiceId }
    }

    nonisolated struct Nudge: Decodable, Sendable, Identifiable {
        let id: Int
        let title: String
        let titleEl: String?
    }

    nonisolated struct PublicSector: Decodable, Sendable {
        let payDays: Int
        let invoices: [PublicInvoice]
        let count: Int
        let unpaidCents: Int
        let nudges: [Nudge]
    }

    nonisolated struct Tenders: Decodable, Sendable {
        let requested: Int
        let waiting: Int
        let repliesIn: Int
        let awarded: Int
        let awardedYearCents: Int
    }

    nonisolated struct Suppliers: Decodable, Sendable {
        let onJinius: Int
        let invited: Int
        let toInvite: Int
    }

    nonisolated struct Marketplace: Decodable, Sendable {
        let orders: Int
        let ordersCents: Int
        let days: Int
        let shopStatus: String?
        let shopProducts: Int
    }

    let asOf: String
    let networkAvailable: Bool
    let invoices: Invoices
    let publicSector: PublicSector
    let tenders: Tenders
    let suppliers: Suppliers
    let marketplace: Marketplace
}

nonisolated struct JiniusSupplier: Decodable, Sendable, Identifiable {
    let supplierId: String
    let name: String
    let email: String?
    /// proposed · invited · dismissed · on_jinius
    let status: String
    let bills: Int
    let openCents: Int
    let invitedAt: String?
    let title: String?
    let titleEl: String?
    let rationale: String?
    let rationaleEl: String?
    let subject: String?
    let subjectEl: String?
    let message: String?
    let messageEl: String?
    var id: String { supplierId }
}

nonisolated struct JiniusSuppliers: Decodable, Sendable {
    let items: [JiniusSupplier]
    let toInvite: Int
    let invited: Int
    let onJinius: Int
}

nonisolated struct ShopProduct: Decodable, Sendable, Identifiable {
    let productId: String
    let name: String
    let nameEl: String
    let unit: String
    let unitEl: String
    let priceCents: Int
    var id: String { productId }
}

nonisolated struct JiniusShop: Decodable, Sendable {
    nonisolated struct Shop: Decodable, Sendable {
        let shopId: String?
        let name: String
        let nameEl: String
        let city: String
        let status: String
        let products: [ShopProduct]
    }

    nonisolated struct Draft: Decodable, Sendable {
        let name: String
        let nameEl: String
        let city: String
        let products: [ShopProduct]
    }

    let shop: Shop?
    let draft: Draft
}

// MARK: Smart Nicosia: what you owe the city

nonisolated struct CityFees: Decodable, Sendable {
    nonisolated struct Payment: Decodable, Sendable {
        let method: String?
        let reference: String?
        let executionDate: String?
        let payUrl: String?
    }

    nonisolated struct Item: Decodable, Sendable, Identifiable {
        let id: String
        let payer: String
        let kind: String
        let name: String
        let basis: String
        let amountCents: Int
        let estimate: Bool
        let due: String
        /// due · scheduled · link
        let status: String
        let payment: Payment?
    }

    nonisolated struct NotOwed: Decodable, Sendable, Identifiable {
        let id: String
        let name: String
        let reason: String
    }

    nonisolated struct Fact: Decodable, Sendable, Identifiable {
        let id: String
        let text: String
        let source: String
        let url: String
    }

    let payer: String
    let payee: String
    let payeeAccount: String
    let items: [Item]
    let totalCents: Int
    let nextDue: String?
    let notOwed: [NotOwed]
    let facts: [Fact]
    let dueNote: String
    let forecastNote: String
}

nonisolated struct FeePayRequest: Encodable, Sendable { let method: String }

// MARK: Smart Nicosia: roadworks simulator

nonisolated struct Roadworks: Decodable, Sendable {
    nonisolated struct Works: Decodable, Sendable, Identifiable, Hashable {
        let id: String
        let name: String
        let place: String
        let start: String
        let end: String
    }

    nonisolated struct Scenario: Decodable, Sendable {
        let start: String
        let end: String
        let shiftWeeks: Int
        let belowBuffer: Int
        let pushedBelow: Int
        let salesAtRiskCents: Int
        let bridgeCents: Int
    }

    nonisolated struct StreetNumbers: Decodable, Sendable {
        let belowBuffer: Int
        let salesAtRiskCents: Int
    }

    nonisolated struct Street: Decodable, Sendable, Identifiable {
        let id: String
        let name: String
        let businesses: Int
        let isYourStreet: Bool
        let footfallIndex: Int
        let planned: StreetNumbers
        let moved: StreetNumbers
    }

    nonisolated struct ShopOffer: Decodable, Sendable {
        let product: String
        let amountCents: Int
        let termMonths: Int
        let apr: Double
        let monthlyCents: Int
        let lostSalesCents: Int
        let start: String
        let end: String
    }

    nonisolated struct Request: Decodable, Sendable, Identifiable {
        let ref: String
        let audience: String
        let worksId: String
        let shiftWeeks: Int
        let amountCents: Int
        let businesses: Int
        var id: String { ref }
    }

    let sample: Bool
    let source: String
    let kMin: Int
    let works: [Works]
    let selected: String
    let shiftMin: Int
    let shiftMax: Int
    let planned: Scenario
    let moved: Scenario
    let best: Scenario
    let streets: [Street]
    let groupsHidden: Int
    let insight: String
    let shopOffer: ShopOffer?
    let requests: [Request]
}

nonisolated struct BridgeRequestBody: Encodable, Sendable {
    let worksId: String
    let shiftWeeks: Int
    let audience: String
}

// MARK: Smart Nicosia: weather and parking

nonisolated struct CityWeather: Decodable, Sendable {
    nonisolated struct Day: Decodable, Sendable, Identifiable {
        let date: String
        let rainMm: Double
        let tempMaxC: Double
        let marketDay: Bool
        let impactPct: Int
        let effectCents: Int
        var id: String { date }
    }

    let days: [Day]
    let totalEffectCents: Int
    let summary: String
}

nonisolated struct ParkingPricing: Decodable, Sendable {
    nonisolated struct Week: Decodable, Sendable, Identifiable {
        let start: String
        let priceCents: Int
        let changeCents: Int
        let reasons: [String]
        var id: String { start }
    }

    nonisolated struct Area: Decodable, Sendable, Identifiable {
        let carPark: String
        let url: String?
        let street: String
        let distanceM: Int
        let weeks: [Week]
        var id: String { carPark }
    }

    let baseCents: Int
    let areas: [Area]
    let summary: String
}

// MARK: Growth plan (GET /financing/growth)

nonisolated struct GrowthPlan: Decodable, Sendable {
    nonisolated struct Lever: Decodable, Sendable, Identifiable {
        let id: String
        let included: Bool
        let title: String
        let titleEl: String
        let detail: String
        let detailEl: String
        let product: String
        let productEl: String
        let investmentCents: Int
        let gainYearCents: Int
    }

    nonisolated struct Loan: Decodable, Sendable {
        let product: String
        let productEl: String
        let amountCents: Int
        let apr: Double
        let termMonths: Int
        let monthlyCents: Int
        let totalInterestCents: Int
        let firstRepaymentDate: String?
    }

    let levers: [Lever]
    let loan: Loan
    let summary: GrowthTrajectory.Summary
    let headline: String
    let headlineEl: String
    let disclaimer: String
    let disclaimerEl: String
}
