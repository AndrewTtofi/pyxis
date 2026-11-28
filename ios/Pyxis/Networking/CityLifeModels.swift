// Smart Nicosia everywhere (docs/smart-nicosia.md "Smart Nicosia everywhere"): the business's city prep
// (GET /city/prep) and the resident's city (GET /city/resident, POST /city/resident/local/{id}/order).
// Mirrors web/lib/city-life-api.ts. CC BY-SA 4.0.
import Foundation

nonisolated struct CityPrep: Decodable, Sendable {
    nonisolated struct Mark: Decodable, Sendable, Identifiable {
        let id: String
        let kind: String
        let name: String
        let start: String
        let end: String
        let uplift: Double
        let direction: String
    }

    nonisolated struct Tip: Decodable, Sendable, Identifiable {
        let id: String
        let eventId: String
        let kind: String  // stock | staff | delivery
        let text: String
        let href: String
    }

    let today: String
    let sample: Bool
    let sourceLabel: String
    let signalEnabled: Bool
    let headline: String?
    let marks: [Mark]
    let tips: [Tip]
}

nonisolated struct Resident: Decodable, Sendable {
    nonisolated struct Card: Decodable, Sendable, Identifiable {
        let id: String
        let kind: String  // fees | parking | route | events | transport | local
        let partner: String  // boc | jinius | nicosia | pyxis
        let title: String
        let body: String
        let amountCents: Int?
        let href: String
        let cta: String
        let action: String?  // pay_fee | order_local
        let targetId: String?
    }

    nonisolated struct WeekendEvent: Decodable, Sendable, Identifiable {
        let id: String
        let name: String
        let place: String
        let day: String
        let time: String
        let priceCents: Int
        let free: Bool
        let url: String
    }

    nonisolated struct Works: Decodable, Sendable, Identifiable {
        let id: String
        let name: String
        let place: String
        let start: String
        let end: String
    }

    nonisolated struct Parking: Decodable, Sendable {
        let monthCents: Int
        let tripsMonth: Int
        let carPark: String
        let walkMinutes: Int
        let streetCentsPerHour: Int
        let carParkCentsPerHour: Int
        let savingMonthCents: Int
    }

    let today: String
    let sample: Bool
    let sourceLabel: String
    let homeLabel: String
    let routeName: String
    let headline: String
    let cards: [Card]
    let weekendStart: String
    let weekendEnd: String
    let weekend: [WeekendEvent]
    let closures: [String]
    let works: [Works]
    let parking: Parking
    let shops: [LocalShop]
    let feesTotalCents: Int
    let feesNextDue: String?
}

nonisolated struct LocalShop: Decodable, Sendable, Identifiable {
    let id: String
    let name: String
    let street: String
    let what: String
    let basketCents: Int
    let pickup: String
    let ordered: Bool
    let reference: String?
}
