// Async/await client for the Pyxis FastAPI backend (same contract as web/lib/api.ts). CC BY-SA 4.0.
import Foundation

nonisolated struct APIError: LocalizedError, Sendable {
    let status: Int
    let detail: String
    var errorDescription: String? { detail }
}

nonisolated struct APIClient: Sendable {
    let baseURL: URL
    var session: URLSession = .shared

    static let decoder: JSONDecoder = {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        return d
    }()

    static let encoder: JSONEncoder = {
        let e = JSONEncoder()
        e.keyEncodingStrategy = .convertToSnakeCase
        return e
    }()

    /// Builds a URL from a path that may carry a query string ("/offers/savings?workspace=business").
    func url(_ path: String) -> URL {
        let base = baseURL.absoluteString.hasSuffix("/") ? String(baseURL.absoluteString.dropLast()) : baseURL.absoluteString
        return URL(string: base + path) ?? baseURL
    }

    // MARK: Verbs

    func get<T: Decodable>(_ path: String, as _: T.Type = T.self) async throws -> T {
        try await decode(try await raw("GET", path))
    }

    func post<T: Decodable>(_ path: String, _ body: some Encodable, as _: T.Type = T.self) async throws -> T {
        try await decode(try await raw("POST", path, body: try Self.encoder.encode(body)))
    }

    /// POST with an empty JSON object, as the web client does.
    func post<T: Decodable>(_ path: String, as _: T.Type = T.self) async throws -> T {
        try await decode(try await raw("POST", path, body: Data("{}".utf8)))
    }

    func put<T: Decodable>(_ path: String, _ body: some Encodable, as _: T.Type = T.self) async throws -> T {
        try await decode(try await raw("PUT", path, body: try Self.encoder.encode(body)))
    }

    func delete<T: Decodable>(_ path: String, as _: T.Type = T.self) async throws -> T {
        try await decode(try await raw("DELETE", path))
    }

    /// Calls an action exactly as the assistant described it (method, path, body as given).
    func call(method: String, path: String, body: JSONValue?) async throws -> JSONValue {
        let data: Data?
        if let body, !body.isNull {
            data = try JSONEncoder().encode(body)
        } else if method.uppercased() == "GET" || method.uppercased() == "DELETE" {
            data = nil
        } else {
            data = Data("{}".utf8)
        }
        let out = try await raw(method.uppercased(), path, body: data)
        return (try? Self.decoder.decode(JSONValue.self, from: out)) ?? .null
    }

    // MARK: Transport

    /// Sends a request; retries briefly when the API is restarting (connection refused, 502/503).
    func raw(_ method: String, _ path: String, body: Data? = nil, accept: String = "application/json") async throws -> Data {
        var req = URLRequest(url: url(path))
        req.httpMethod = method
        req.timeoutInterval = 20
        req.cachePolicy = .reloadIgnoringLocalCacheData
        req.setValue(accept, forHTTPHeaderField: "Accept")
        if let body {
            req.httpBody = body
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        var attempt = 0
        while true {
            attempt += 1
            do {
                let (data, resp) = try await session.data(for: req)
                let status = (resp as? HTTPURLResponse)?.statusCode ?? 0
                if (status == 502 || status == 503) && attempt < 4 {
                    try await Task.sleep(for: .milliseconds(700 * attempt))
                    continue
                }
                guard (200..<300).contains(status) else {
                    throw APIError(status: status, detail: Self.detail(from: data) ?? "\(method) \(path) failed (\(status))")
                }
                return data
            } catch let e as URLError where Self.isTransient(e) && attempt < 4 {
                try await Task.sleep(for: .milliseconds(700 * attempt))
            }
        }
    }

    private func decode<T: Decodable>(_ data: Data) async throws -> T {
        try Self.decoder.decode(T.self, from: data)
    }

    static func isTransient(_ e: URLError) -> Bool {
        [.cannotConnectToHost, .networkConnectionLost, .timedOut, .cannotFindHost, .notConnectedToInternet]
            .contains(e.code)
    }

    static func detail(from data: Data) -> String? {
        guard let v = try? JSONDecoder().decode(JSONValue.self, from: data) else { return nil }
        if let s = v["detail"]?.string { return s }
        if let s = v["detail"]?["detail"]?.string { return s }
        return nil
    }
}

/// Decodes and ignores any JSON body.
nonisolated struct Ignored: Decodable, Sendable {
    init(from decoder: Decoder) throws {}
}
