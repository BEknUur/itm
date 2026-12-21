import Foundation

struct Session: Codable {
    var idToken: String
    var refreshToken: String
    var email: String
    var expiresAt: Date

    var isExpiring: Bool { expiresAt.timeIntervalSinceNow < 60 }
}

enum APIError: LocalizedError {
    case message(Int, String)

    var errorDescription: String? {
        switch self {
        case let .message(status, text):
            if status == 401 { return "Нужно войти снова. \(text)" }
            if status == 403 { return text }
            if status == 423 { return text }
            if status == 503 { return "Сервер не смог проверить вход Firebase. \(text)" }
            return text
        }
    }
}

enum SafeStepAPI {
    private static let sessionAccount = "session"
    private static let encoder: JSONEncoder = {
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        return encoder
    }()
    private static let decoder: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .custom { decoder in
            let container = try decoder.singleValueContainer()
            let value = try container.decode(String.self)
            guard let date = parseDate(value) else {
                throw DecodingError.dataCorruptedError(in: container, debugDescription: value)
            }
            return date
        }
        return decoder
    }()

    static func loadSession() -> Session? {
        guard let data = KeychainStore.load(account: sessionAccount) else { return nil }
        return try? decoder.decode(Session.self, from: data)
    }

    static func saveSession(_ session: Session) {
        if let data = try? encoder.encode(session) {
            KeychainStore.save(data, account: sessionAccount)
        }
    }

    static func clearSession() {
        KeychainStore.delete(account: sessionAccount)
    }

    static func signUp(email: String, password: String) async throws -> Session {
        try await passwordRequest(path: "accounts:signUp", email: email, password: password)
    }

    static func signIn(email: String, password: String) async throws -> Session {
        try await passwordRequest(path: "accounts:signInWithPassword", email: email, password: password)
    }

    static func signInWithGoogle(idToken: String) async throws -> Session {
        let url = URL(string: "https://identitytoolkit.googleapis.com/v1/accounts:signInWithIdp?key=\(Config.firebaseAPIKey)")!
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try encoder.encode(GoogleSignInBody(idToken: idToken))
        let (data, response) = try await URLSession.shared.data(for: request)
        try throwIfNeeded(data: data, response: response, firebase: true)
        let payload = try JSONDecoder().decode(FirebaseGoogleSignIn.self, from: data)
        let seconds = TimeInterval(payload.expiresIn) ?? 3600
        return Session(
            idToken: payload.idToken,
            refreshToken: payload.refreshToken,
            email: payload.email ?? "",
            expiresAt: Date().addingTimeInterval(seconds)
        )
    }

    private static func passwordRequest(path: String, email: String, password: String) async throws -> Session {
        let url = URL(string: "https://identitytoolkit.googleapis.com/v1/\(path)?key=\(Config.firebaseAPIKey)")!
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try encoder.encode(PasswordSignIn(email: email, password: password, returnSecureToken: true))
        let (data, response) = try await URLSession.shared.data(for: request)
        try throwIfNeeded(data: data, response: response, firebase: true)
        let payload = try JSONDecoder().decode(FirebaseSignIn.self, from: data)
        let seconds = TimeInterval(payload.expiresIn) ?? 3600
        return Session(
            idToken: payload.idToken,
            refreshToken: payload.refreshToken,
            email: payload.email,
            expiresAt: Date().addingTimeInterval(seconds)
        )
    }

    static func customers(session: Session) async throws -> (Session, [Customer]) {
        let fresh = try await valid(session)
        let list: [Customer] = try await send(fresh, path: "/api/customers")
        return (fresh, list)
    }

    static func confirm(_ body: ConfirmBody, session: Session) async throws -> (Session, Payment) {
        let fresh = try await valid(session)
        let payment: Payment = try await send(fresh, path: "/api/payments/confirm", method: "POST", body: body)
        return (fresh, payment)
    }

    static func warning(paymentId: String, language: AppLanguage, session: Session) async throws -> (Session, HoldWarning) {
        let fresh = try await valid(session)
        let warning: HoldWarning = try await send(
            fresh,
            path: "/api/payments/\(paymentId)/warning?lang=\(language.rawValue)"
        )
        return (fresh, warning)
    }

    static func payment(id: String, session: Session) async throws -> (Session, Payment) {
        let fresh = try await valid(session)
        let payment: Payment = try await send(fresh, path: "/api/payments/\(id)")
        return (fresh, payment)
    }

    static func approve(paymentId: String, deviceId: String, session: Session) async throws -> (Session, Payment) {
        let fresh = try await valid(session)
        let payment: Payment = try await send(
            fresh,
            path: "/api/payments/\(paymentId)/step-up/approve",
            method: "POST",
            body: StepUpBody(deviceId: deviceId)
        )
        return (fresh, payment)
    }

    static func deny(paymentId: String, session: Session) async throws -> (Session, Payment) {
        let fresh = try await valid(session)
        let payment: Payment = try await send(
            fresh,
            path: "/api/payments/\(paymentId)/step-up/deny",
            method: "POST"
        )
        return (fresh, payment)
    }

    static func valid(_ session: Session) async throws -> Session {
        guard session.isExpiring else { return session }
        var request = URLRequest(url: URL(string: "https://securetoken.googleapis.com/v1/token?key=\(Config.firebaseAPIKey)")!)
        request.httpMethod = "POST"
        request.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")
        request.httpBody = "grant_type=refresh_token&refresh_token=\(session.refreshToken)".data(using: .utf8)
        let (data, response) = try await URLSession.shared.data(for: request)
        try throwIfNeeded(data: data, response: response, firebase: true)
        let payload = try JSONDecoder().decode(FirebaseRefresh.self, from: data)
        let seconds = TimeInterval(payload.expiresIn) ?? 3600
        let fresh = Session(
            idToken: payload.idToken,
            refreshToken: payload.refreshToken,
            email: session.email,
            expiresAt: Date().addingTimeInterval(seconds)
        )
        saveSession(fresh)
        return fresh
    }

    private static func send<Response: Decodable, Body: Encodable>(
        _ session: Session,
        path: String,
        method: String = "GET",
        body: Body
    ) async throws -> Response {
        try await perform(session, path: path, method: method, data: encoder.encode(body))
    }

    private static func send<Response: Decodable>(
        _ session: Session,
        path: String,
        method: String = "GET"
    ) async throws -> Response {
        try await perform(session, path: path, method: method, data: nil)
    }

    static func perform<Response: Decodable>(
        _ session: Session,
        path: String,
        method: String,
        data: Data?
    ) async throws -> Response {
        guard let url = URL(string: path, relativeTo: Config.apiBase)?.absoluteURL else {
            throw APIError.message(0, "Некорректный адрес API.")
        }
        var request = URLRequest(url: url)
        request.httpMethod = method
        request.setValue("Bearer \(session.idToken)", forHTTPHeaderField: "Authorization")
        request.cachePolicy = .reloadIgnoringLocalCacheData
        request.timeoutInterval = 20
        if let data {
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = data
        }
        let (payload, response) = try await URLSession.shared.data(for: request)
        try throwIfNeeded(data: payload, response: response, firebase: false)
        return try decoder.decode(Response.self, from: payload)
    }

    private static func throwIfNeeded(data: Data, response: URLResponse, firebase: Bool) throws {
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        guard !(200...299).contains(status) else { return }
        if firebase, let payload = try? JSONDecoder().decode(FirebaseErrorBody.self, from: data) {
            throw APIError.message(status, firebaseMessage(payload.error.message))
        }
        if let payload = try? JSONDecoder().decode(APIErrorBody.self, from: data), let detail = payload.detail {
            throw APIError.message(status, detail)
        }
        throw APIError.message(status, "Запрос не прошёл (\(status)).")
    }

    private static func firebaseMessage(_ code: String) -> String {
        switch code {
        case "INVALID_PASSWORD", "INVALID_LOGIN_CREDENTIALS", "EMAIL_NOT_FOUND":
            "Неверный email или пароль."
        case "TOO_MANY_ATTEMPTS_TRY_LATER":
            "Слишком много попыток. Подождите и войдите снова."
        default:
            code.replacingOccurrences(of: "_", with: " ").lowercased()
        }
    }

    private static func parseDate(_ value: String) -> Date? {
        let fractional = ISO8601DateFormatter()
        fractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = fractional.date(from: value) { return date }
        let plain = ISO8601DateFormatter()
        plain.formatOptions = [.withInternetDateTime]
        if let date = plain.date(from: value) { return date }
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = TimeZone(secondsFromGMT: 0)
        for format in ["yyyy-MM-dd'T'HH:mm:ss.SSSSSS", "yyyy-MM-dd'T'HH:mm:ss"] {
            formatter.dateFormat = format
            if let date = formatter.date(from: value) { return date }
        }
        return nil
    }
}

private struct PasswordSignIn: Encodable {
    let email: String
    let password: String
    let returnSecureToken: Bool
}

private struct FirebaseSignIn: Decodable {
    let idToken: String
    let refreshToken: String
    let expiresIn: String
    let email: String
}

private struct GoogleSignInBody: Encodable {
    let postBody: String
    let requestUri = "http://localhost"
    let returnIdpCredential = true
    let returnSecureToken = true

    init(idToken: String) {
        postBody = "id_token=\(idToken)&providerId=google.com"
    }
}

private struct FirebaseGoogleSignIn: Decodable {
    let idToken: String
    let refreshToken: String
    let expiresIn: String
    let email: String?
}

private struct FirebaseRefresh: Decodable {
    let idToken: String
    let refreshToken: String
    let expiresIn: String
}

private struct FirebaseErrorBody: Decodable {
    struct Inner: Decodable { let message: String }
    let error: Inner
}

private struct APIErrorBody: Decodable {
    let detail: String?
}
