// All transactions (GET /transactions, PUT|DELETE /transactions/{id}/category, GET /transactions/export.csv),
// business and personal. Contract: docs/transactions-api.md; mirrors web/lib/transactions-api.ts. CC BY-SA 4.0.
import Foundation

nonisolated struct TxPage: Decodable, Sendable {
    let items: [TxItem]
    let page: Int
    let pageSize: Int
    let total: Int
    let pageCount: Int
    let summary: TxSummary
    let types: [TxKind]
    let categories: [TxKind]
    let accounts: [TxAccount]
    let dateFrom: String
    let dateTo: String
}

nonisolated struct TxItem: Decodable, Sendable, Identifiable, Equatable {
    let id: String
    let date: String
    let description: String
    let counterparty: String
    let amountCents: Int
    let accountId: String?
    let accountName: String?
    let autoCategory: String
    let category: String
    /// nil: Pyxis's choice · "transaction": changed by you · "counterparty": always for this name.
    let changed: String?
    let type: String
    let categoryLabel: String
    let categoryLabelEl: String
}

nonisolated struct TxSummary: Decodable, Sendable {
    nonisolated struct Group: Decodable, Sendable, Identifiable {
        let key: String
        let label: String
        let labelEl: String
        let count: Int
        let totalCents: Int
        var id: String { key }
    }

    let count: Int
    let inCents: Int
    let outCents: Int
    let netCents: Int
    let expensesCents: Int
    let changedCount: Int
    /// Ignores the type filter, so every chip has its count for the other filters.
    let byType: [Group]
    let byCategory: [Group]
}

/// A type (chip) or a category; categories carry their type.
nonisolated struct TxKind: Decodable, Sendable, Identifiable, Hashable {
    let key: String
    let label: String
    let labelEl: String
    let type: String?
    var id: String { key }
}

nonisolated struct TxAccount: Decodable, Sendable, Identifiable, Hashable {
    let id: String
    let name: String
}

/// PUT / DELETE answer: the row and what it was before (for "Undo").
nonisolated struct TxChange: Decodable, Sendable {
    nonisolated struct Previous: Decodable, Sendable {
        let category: String
        let changed: String?
    }

    let item: TxItem
    let previous: Previous
}

nonisolated struct TxCategoryBody: Encodable, Sendable {
    let workspace: String
    let category: String
    let always: Bool
}

/// The list's filters, sort and the query string the API takes (the CSV export uses the same, without paging).
nonisolated struct TxFilters: Equatable, Sendable {
    var type: String?
    var category: String?
    var account: String?
    var from: Date?
    var to: Date?
    var q = ""
    var direction: String?  // in | out
    var onlyChanged = false
    var sort = "date"  // date | amount | category | counterparty
    var order = "desc"

    static let sorts: [(sort: String, order: String)] = [
        ("date", "desc"), ("date", "asc"), ("amount", "desc"), ("amount", "asc"), ("counterparty", "asc"), ("category", "asc"),
    ]

    /// How many of the "More filters" are on.
    var moreCount: Int {
        [category != nil, account != nil, from != nil, to != nil, direction != nil, onlyChanged].filter { $0 }.count
    }

    func query(workspace: String, page: Int? = nil, pageSize: Int? = nil) -> String {
        var items = [URLQueryItem(name: "workspace", value: workspace)]
        func add(_ n: String, _ v: String?) { if let v, !v.isEmpty { items.append(URLQueryItem(name: n, value: v)) } }
        add("type", type)
        add("category", category)
        add("account", account)
        add("from", from.map(Fmt.iso))
        add("to", to.map(Fmt.iso))
        add("q", q.trimmingCharacters(in: .whitespaces))
        add("direction", direction)
        if onlyChanged { add("changed", "true") }
        if sort != "date" || order != "desc" {
            add("sort", sort)
            add("order", order)
        }
        if let page { add("page", String(page)) }
        if let pageSize { add("page_size", String(pageSize)) }
        var c = URLComponents()
        c.queryItems = items
        // "+" in a query is a space to the API: encode it.
        return (c.percentEncodedQuery ?? "").replacingOccurrences(of: "+", with: "%2B")
    }
}
