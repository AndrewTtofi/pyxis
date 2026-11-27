// Types for the cash flow, agents, brief, alerts, activity, afford, import and transactions screens.
// Mirrors the FastAPI response models (snake_case → camelCase by the decoder). CC BY-SA 4.0.
import Foundation

// MARK: Cash flow (GET /cashflow, POST/DELETE /cashflow/what-ifs)

nonisolated struct Cashflow: Codable, Sendable {
    nonisolated struct Summary: Codable, Sendable {
        var today: String
        var horizonEnd: String
        var openingBalanceCents: Int
        var totalInCents: Int
        var totalOutCents: Int
        var closingBalanceCents: Int
        var lowestBalanceCents: Int
        var lowestDate: String
        var firstNegativeDate: String?
        var gapCents: Int
        var atRiskCents: Int
        var lowestWithoutWhatIfsCents: Int
        var whatIfCount: Int
    }

    nonisolated struct Week: Codable, Sendable, Identifiable {
        var start: String
        var end: String
        var inCents: Int
        var outCents: Int
        var netCents: Int
        var closingCents: Int
        var lowestCents: Int
        var lowestDate: String
        var short: Bool
        var id: String { start }
    }

    nonisolated struct Event: Codable, Sendable, Identifiable {
        var id: String
        var date: String
        var endDate: String?
        var amountCents: Int
        var label: String
        var category: String
        var origin: String
        var changedBy: String?
        var adjustmentId: Int?
    }

    nonisolated struct Adjustment: Codable, Sendable, Identifiable {
        var id: Int
        var kind: String
        var source: String
        var refId: String?
        var onDate: String?
        var amountCents: Int
        var label: String
        var note: String
        var createdAt: String
        var removable: Bool
    }

    nonisolated struct InvoiceOption: Codable, Sendable, Identifiable {
        var id: String
        var customer: String
        var number: String
        var amountCents: Int
        var status: String
        var expectedDate: String?
    }

    nonisolated struct BillOption: Codable, Sendable, Identifiable {
        var id: String
        var supplier: String
        var description: String
        var amountCents: Int
        var dueDate: String
        var latestDate: String
        var plannedDate: String?
    }

    var summary: Summary
    var weeks: [Week]
    var events: [Event]
    var adjustments: [Adjustment]
    var invoices: [InvoiceOption]
    var bills: [BillOption]
}

nonisolated struct WhatIfRequest: Codable, Sendable {
    var kind: String
    var onDate: String
    var refId: String?
    var amountCents: Int
    var label: String
    var note: String
}

// MARK: Agents (GET /agents/summary, /agents/history, /agents/messages)

nonisolated struct StatusCounts: Codable, Sendable {
    var proposed: Int
    var approved: Int
    var executed: Int
    var rejected: Int
    var failed: Int
}

nonisolated struct AgentSummary: Codable, Sendable, Identifiable {
    var agent: String
    var counts: StatusCounts
    var addedCents: Int
    var waitingCents: Int
    var lastActivityAt: String?
    var id: String { agent }
}

nonisolated struct AgentsSummary: Codable, Sendable {
    var agents: [AgentSummary]
    var totals: StatusCounts
    var addedCents: Int
    var waitingCents: Int
    var lastActivityAt: String?
}

nonisolated struct HistoryProposal: Codable, Sendable, Identifiable {
    var id: Int
    var agent: String
    var kind: String
    var status: String
    var title: String
    var titleEl: String
    var rationale: String
    var rationaleEl: String
    var impactCents: Int
    var createdAt: String
    var decidedAt: String?
    var executedAt: String?
}

nonisolated struct AgentMessage: Codable, Sendable, Identifiable {
    var proposalId: Int
    var status: String
    var delivery: String
    var customer: String
    var to: String?
    var language: String
    var subject: String
    var body: String
    var payLink: String
    var invoiceNumber: String
    var amountCents: Int
    var dueDate: String
    var daysOverdue: Int
    var createdAt: String
    var sentAt: String?
    var id: Int { proposalId }
}

// MARK: Weekly brief (GET /brief?week=&lang=)

nonisolated struct Brief: Codable, Sendable {
    nonisolated struct WeekRef: Codable, Sendable, Identifiable {
        var offset: Int
        var start: String
        var end: String
        var sendDate: String
        var label: String
        var range: String
        var sent: Bool
        var id: Int { offset }
    }

    nonisolated struct Item: Codable, Sendable {
        var text: String
        var when: String?
        var amount: String?
        var detail: String?
        var tone: String?
    }

    nonisolated struct Section: Codable, Sendable, Identifiable {
        var id: String
        var title: String
        var items: [Item]
        var note: String?
    }

    nonisolated struct Delivery: Codable, Sendable {
        var enabled: Bool
        var summary: String?
    }

    var lang: String
    var businessName: String
    var week: WeekRef
    var weeks: [WeekRef]
    var subject: String
    var greeting: String
    var intro: [String]
    var sections: [Section]
    var signoff: [String]
    var footer: String
    var delivery: Delivery?
}

// MARK: Alerts (GET /alerts)

nonisolated struct AlertItem: Codable, Sendable, Identifiable {
    var id: String
    var kind: String
    var severity: String
    var title: String
    var titleEl: String
    var body: String
    var bodyEl: String
    var date: String
    var amountCents: Int?
    var href: String
    var linkLabel: String
    var linkLabelEl: String
}

nonisolated struct AlertsResponse: Codable, Sendable {
    var today: String
    var alerts: [AlertItem]
}

// MARK: Activity (GET /audit)

nonisolated struct AuditEntry: Codable, Sendable, Identifiable {
    var id: Int
    var createdAt: String
    var actor: String
    var action: String
    var entityType: String?
    var entityId: String?
    var summary: String
    var details: [String: JSONValue]

    var summaryEl: String? { details["summary_el"]?.string ?? details["summaryEl"]?.string }
}

// MARK: Can I afford it? (POST /afford/check)

nonisolated struct AffordRequest: Codable, Sendable {
    var label: String
    var amountCents: Int
    var startDate: String
    var instalments: Int
}

nonisolated struct AffordAnswer: Codable, Sendable {
    nonisolated struct Low: Codable, Sendable {
        var cents: Int
        var date: String
    }

    nonisolated struct Point: Codable, Sendable, Identifiable {
        var date: String
        var currentCents: Int
        var withCents: Int
        var id: String { date }
    }

    nonisolated struct Alternative: Codable, Sendable {
        var kind: String
        var verdict: String
        var startDate: String
        var instalments: Int
        var amountCents: Int
        var instalmentCents: Int
        var worstCents: Int
    }

    var today: String
    var horizonEnd: String
    var label: String
    var amountCents: Int
    var instalments: Int
    var verdict: String
    var floorCents: Int
    var currentLowest: Low
    var withLowest: Low
    var headlineEn: String
    var headlineEl: String
    var detailEn: String
    var detailEl: String
    var reasonsEn: [String]
    var reasonsEl: [String]
    var points: [Point]
    var alternatives: [Alternative]
}

// MARK: Statement import (/import)

nonisolated struct ImportWarning: Codable, Sendable {
    var code: String
    var en: String
    var el: String
}

nonisolated struct ImportPreview: Codable, Sendable {
    nonisolated struct Account: Codable, Sendable {
        var id: String
        var name: String
        var nameEl: String
        var kind: String
        var currency: String
        var balanceCents: Int
        var balanceFrom: String
    }

    nonisolated struct Row: Codable, Sendable {
        var date: String
        var description: String
        var counterparty: String
        var amountCents: Int
        var balanceCents: Int?
        var category: String
    }

    var workspace: String
    var fileName: String
    var format: String
    var looksLikeBoc: Bool
    var dateFormat: String
    var decimal: String
    var account: Account
    var rowCount: Int
    var skipped: Int
    var dateFrom: String
    var dateTo: String
    var rows: [Row]
    var warnings: [ImportWarning]
}

nonisolated struct ImportCommitted: Codable, Sendable {
    var workspace: String
    var rows: Int
    var dateFrom: String
    var dateTo: String
}

nonisolated struct ImportStatus: Codable, Sendable {
    nonisolated struct Workspace: Codable, Sendable {
        var source: String
        var importedAt: String?
        var rows: Int
        var dateFrom: String?
        var dateTo: String?
    }

    var business: Workspace
    var personal: Workspace
    var mockMode: Bool
}

// MARK: Personal transactions (GET /personal/transactions)

nonisolated struct PersonalTransaction: Codable, Sendable, Identifiable {
    var id: String
    var date: String
    var merchant: String
    var category: String
    var amountCents: Int
}
