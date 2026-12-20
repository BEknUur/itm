import Foundation

struct AuditEvent: Codable, Identifiable {
    let id: String
    let paymentId: String
    let action: String
    let actor: String
    let createdAt: Date

    enum CodingKeys: String, CodingKey {
        case id, action, actor
        case paymentId = "payment_id"
        case createdAt = "created_at"
    }
}

struct Analytics: Codable {
    let totalPayments: Int
    let heldPayments: Int
    let currentHeld: Int
    let releasedPayments: Int
    let cancelledPayments: Int
    let cancelledAmount: Double

    enum CodingKeys: String, CodingKey {
        case totalPayments = "total_payments"
        case heldPayments = "held_payments"
        case currentHeld = "current_held"
        case releasedPayments = "released_payments"
        case cancelledPayments = "cancelled_payments"
        case cancelledAmount = "cancelled_amount"
    }
}

struct AgentDecisionBody: Encodable {
    let agent: String
    let reason: String
}

extension SafeStepAPI {
    static func role(in token: String) -> String {
        let parts = token.split(separator: ".")
        guard parts.count >= 2 else { return "customer" }
        var payload = String(parts[1]).replacingOccurrences(of: "-", with: "+").replacingOccurrences(of: "_", with: "/")
        while payload.count % 4 != 0 { payload.append("=") }
        guard let data = Data(base64Encoded: payload),
              let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return "customer" }
        return (json["role"] as? String) == "operator" ? "operator" : "customer"
    }

    static func audit(paymentId: String, session: Session) async throws -> (Session, [AuditEvent]) {
        let fresh = try await valid(session)
        let events: [AuditEvent] = try await perform(fresh, path: "/api/audit/\(paymentId)", method: "GET", data: nil)
        return (fresh, events)
    }

    static func payments(session: Session) async throws -> (Session, [Payment]) {
        let fresh = try await valid(session)
        let list: [Payment] = try await perform(fresh, path: "/api/agent/payments", method: "GET", data: nil)
        return (fresh, list)
    }

    static func analytics(session: Session) async throws -> (Session, Analytics) {
        let fresh = try await valid(session)
        let value: Analytics = try await perform(fresh, path: "/api/agent/analytics", method: "GET", data: nil)
        return (fresh, value)
    }

    static func decide(paymentId: String, release: Bool, reason: String, session: Session) async throws -> (Session, Payment) {
        let fresh = try await valid(session)
        let path = release ? "/api/agent/holds/\(paymentId)/release" : "/api/agent/holds/\(paymentId)/cancel"
        let payment: Payment = try await perform(
            fresh,
            path: path,
            method: "POST",
            data: try JSONEncoder().encode(AgentDecisionBody(agent: fresh.email, reason: reason))
        )
        return (fresh, payment)
    }

    static func exportCSV(session: Session) async throws -> (Session, String) {
        let fresh = try await valid(session)
        guard let url = URL(string: "/api/audit/export.csv", relativeTo: Config.apiBase)?.absoluteURL else {
            throw APIError.message(0, "Некорректный адрес API.")
        }
        var request = URLRequest(url: url)
        request.setValue("Bearer \(fresh.idToken)", forHTTPHeaderField: "Authorization")
        let (data, response) = try await URLSession.shared.data(for: request)
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        guard (200...299).contains(status) else {
            throw APIError.message(status, String(data: data, encoding: .utf8) ?? "CSV недоступен")
        }
        return (fresh, String(data: data, encoding: .utf8) ?? "")
    }
}
