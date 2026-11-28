// Conversation state for Ask Pyxis (web/components/assistant). CC BY-SA 4.0.
import Foundation
import Observation

@Observable
final class AssistantModel {
    struct Turn: Identifiable {
        let id = UUID()
        let role: String
        let text: String
        var response: ChatResponse?
    }

    enum ActionState: Equatable { case idle, confirming, running, done(String), failed(String) }

    var turns: [Turn] = []
    var starters: [String] = []
    var sending = false
    var error: String?
    var actionStates: [String: ActionState] = [:]  // key: turn id + action id

    func key(_ turn: Turn, _ action: ChatAction) -> String { "\(turn.id)-\(action.id)" }

    func loadStarters(api: APIClient, workspace: String, lang: Lang) async {
        do {
            let s: AssistantSuggestions = try await api.get("/assistant/suggestions?workspace=\(workspace)&lang=\(lang.rawValue)")
            starters = s.suggestions
        } catch {
            starters = []
        }
    }

    /// Sends the question with the last ≤ 20 messages of context. Returns the reply text.
    @discardableResult
    func send(_ text: String, api: APIClient, workspace: String, lang: Lang, page: String?) async -> String? {
        let q = String(text.trimmingCharacters(in: .whitespacesAndNewlines).prefix(2000))
        guard !q.isEmpty, !sending else { return nil }
        error = nil
        turns.append(Turn(role: "user", text: q))
        sending = true
        defer { sending = false }
        let history = turns.suffix(20).map { ChatMessage(role: $0.role, content: String($0.text.prefix(2000))) }
        do {
            let r: ChatResponse = try await api.post("/assistant/chat",
                ChatRequest(messages: Array(history), workspace: workspace, lang: lang.rawValue, page: page))
            turns.append(Turn(role: "assistant", text: r.reply, response: r))
            return r.reply
        } catch {
            self.error = error.localizedDescription
            return nil
        }
    }

    func retryLast(api: APIClient, workspace: String, lang: Lang, page: String?) async {
        guard let last = turns.last, last.role == "user" else { return }
        turns.removeLast()
        await send(last.text, api: api, workspace: workspace, lang: lang, page: page)
    }

    func clear() {
        turns = []
        actionStates = [:]
        error = nil
    }

    /// Calls a call-action's method/path/body. The endpoint itself writes the audit log.
    func run(_ action: ChatAction, in turn: Turn, api: APIClient, doneFallback: String, notAllowed: String = "") async -> Bool {
        guard let method = action.method, let path = action.path else { return false }
        guard ChatAction.isAllowed(method: method, path: path) else {
            actionStates[key(turn, action)] = .failed(notAllowed)
            return false
        }
        let k = key(turn, action)
        actionStates[k] = .running
        do {
            _ = try await api.call(method: method, path: path, body: action.body)
            actionStates[k] = .done(action.doneLabel ?? doneFallback)
            return true
        } catch {
            actionStates[k] = .failed(error.localizedDescription)
            return false
        }
    }
}
