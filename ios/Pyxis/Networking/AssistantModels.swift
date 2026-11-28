// Ask Pyxis contract (docs/assistant-api.md): POST /assistant/chat, GET /assistant/suggestions. CC BY-SA 4.0.
import Foundation

nonisolated struct ChatMessage: Codable, Sendable, Equatable {
    var role: String  // "user" | "assistant"
    var content: String
}

nonisolated struct ChatRequest: Codable, Sendable {
    var messages: [ChatMessage]
    var workspace: String
    var lang: String
    var page: String?
}

nonisolated struct ChatResponse: Codable, Sendable {
    var reply: String
    var engine: String  // "rules" or "llm"
    var providerLabel: String?  // with "llm": the model's display name, e.g. "Gemini"
    var cards: [ChatCard]
    var actions: [ChatAction]
    var suggestions: [String]
}

nonisolated struct AssistantSuggestions: Codable, Sendable {
    var suggestions: [String]
}

nonisolated struct ChatAction: Codable, Sendable, Identifiable, Equatable {
    var id: String
    var label: String
    /// Navigation-only actions carry `href`; call actions carry method/path/body/done_label/confirm.
    var href: String?
    var method: String?
    var path: String?
    var body: JSONValue?
    var doneLabel: String?
    var confirm: Bool?

    var isCall: Bool { method != nil && path != nil }

    /// Only these endpoints may be called from an assistant button: the same allow-list as the web
    /// (web/components/assistant/assistant-panel.tsx, docs/security.md S7.6 / A8). The server builds
    /// every action from fixed paths; this is defence in depth against a bug there.
    static let allowedPaths: [String] = [
        #"^/proposals/\d+/approve$"#,
        #"^/agents/run$"#,
        #"^/personal/suggestions/[\w-]+/approve$"#,
        #"^/personal/goals$"#,
        #"^/personal/goals/(big|\d+/check)$"#,
        #"^/cashflow/what-ifs$"#,
        #"^/offers/savings/[\w-]+/(switch|dismiss)$"#,
        #"^/financing/growth/apply$"#,
        #"^/city/[\w/-]+$"#,
        #"^/jinius/(suppliers/[\w-]+/invite|tenders/[\w-]+/award|shop)$"#,
        #"^/banking/(einvoice/[\w-]+|utilities/[\w-]+/pay|payroll/\d{4}-\d{2}-\d{2})$"#,
        #"^/personal/goals/\d+/standing-order$"#,
        #"^/personal/bills/[\w-]+/pay$"#,
        #"^/loans/applications/\d+/accept$"#,
        #"^/opportunities/[\w-]+/(accept|confirm|dismiss)$"#,
        #"^/marketplace/orders$"#,
        #"^/inventory/needs/[\w-]+/(pay|claim|tender|order)$"#,
        #"^/funding/accept$"#,
        #"^/plans/\d+/steps/[a-z0-9_]+/complete$"#,
    ]

    /// POST to an allow-listed path only.
    static func isAllowed(method: String, path: String) -> Bool {
        guard method.uppercased() == "POST" else { return false }
        return allowedPaths.contains { path.range(of: $0, options: .regularExpression) != nil }
    }
}

nonisolated struct ChartPoint: Codable, Sendable, Identifiable {
    var date: String
    var balanceCents: Int
    var withChangeCents: Int?
    var id: String { date }
}

nonisolated struct ListItem: Codable, Sendable {
    var label: String
    var detail: String?
    var amountCents: Int?
}

nonisolated struct AffordAlternative: Codable, Sendable {
    var kind: String
    var label: String
    var verdict: String
}

nonisolated enum ChatCard: Codable, Sendable {
    case metric(label: String, valueCents: Int, date: String?, tone: String?)
    case forecast(points: [ChartPoint])
    case list(title: String, items: [ListItem])
    case afford(verdict: String, label: String, amountCents: Int, lowestCents: Int?, alternatives: [AffordAlternative])
    case unknown(String)

    private enum K: String, CodingKey {
        case type, label, valueCents, date, tone, points, title, items, verdict, amountCents, lowestCents, alternatives
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: K.self)
        let type = try c.decode(String.self, forKey: .type)
        switch type {
        case "metric":
            self = .metric(
                label: try c.decode(String.self, forKey: .label),
                valueCents: try c.decode(Int.self, forKey: .valueCents),
                date: try c.decodeIfPresent(String.self, forKey: .date),
                tone: try c.decodeIfPresent(String.self, forKey: .tone))
        case "forecast":
            self = .forecast(points: try c.decode([ChartPoint].self, forKey: .points))
        case "list":
            self = .list(title: try c.decodeIfPresent(String.self, forKey: .title) ?? "",
                         items: try c.decode([ListItem].self, forKey: .items))
        case "afford":
            self = .afford(
                verdict: try c.decode(String.self, forKey: .verdict),
                label: try c.decodeIfPresent(String.self, forKey: .label) ?? "",
                amountCents: try c.decode(Int.self, forKey: .amountCents),
                lowestCents: try c.decodeIfPresent(Int.self, forKey: .lowestCents),
                alternatives: try c.decodeIfPresent([AffordAlternative].self, forKey: .alternatives) ?? [])
        default:
            self = .unknown(type)
        }
    }

    func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: K.self)
        switch self {
        case let .metric(label, value, date, tone):
            try c.encode("metric", forKey: .type)
            try c.encode(label, forKey: .label)
            try c.encode(value, forKey: .valueCents)
            try c.encodeIfPresent(date, forKey: .date)
            try c.encodeIfPresent(tone, forKey: .tone)
        case let .forecast(points):
            try c.encode("forecast", forKey: .type)
            try c.encode(points, forKey: .points)
        case let .list(title, items):
            try c.encode("list", forKey: .type)
            try c.encode(title, forKey: .title)
            try c.encode(items, forKey: .items)
        case let .afford(verdict, label, amount, lowest, alternatives):
            try c.encode("afford", forKey: .type)
            try c.encode(verdict, forKey: .verdict)
            try c.encode(label, forKey: .label)
            try c.encode(amount, forKey: .amountCents)
            try c.encodeIfPresent(lowest, forKey: .lowestCents)
            try c.encode(alternatives, forKey: .alternatives)
        case let .unknown(type):
            try c.encode(type, forKey: .type)
        }
    }
}
