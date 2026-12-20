import Foundation

enum PaymentStatus: String, Codable {
    case sent = "SENT"
    case held = "HELD"
    case released = "RELEASED"
    case cancelled = "CANCELLED"
    case expired = "EXPIRED"
}

struct Customer: Codable, Identifiable, Hashable {
    let id: String
    let name: String
    let language: String
    let trustedDevices: [String]
    let knownPayees: [String]
    let avgAmount: Double

    enum CodingKeys: String, CodingKey {
        case id, name, language
        case trustedDevices = "trusted_devices"
        case knownPayees = "known_payees"
        case avgAmount = "avg_amount"
    }

    var trustedDeviceID: String? { trustedDevices.first }
}

struct Payment: Codable, Identifiable, Equatable {
    let id: String
    let customerId: String
    let payee: String
    let amount: Double
    let deviceId: String
    let score: Int
    let signals: [String]
    let status: PaymentStatus
    let holdUntil: Date?
    let stepUpAttempts: Int
    let createdAt: Date

    enum CodingKeys: String, CodingKey {
        case id, payee, amount, score, signals, status
        case customerId = "customer_id"
        case deviceId = "device_id"
        case holdUntil = "hold_until"
        case stepUpAttempts = "step_up_attempts"
        case createdAt = "created_at"
    }
}

struct HoldWarning: Codable, Equatable {
    let language: String
    let title: String
    let body: String
    let action: String
    let confirmLabel: String
    let denyLabel: String
    let reasons: [String]

    enum CodingKeys: String, CodingKey {
        case language, title, body, action, reasons
        case confirmLabel = "confirm_label"
        case denyLabel = "deny_label"
    }
}

struct ConfirmBody: Encodable {
    let customerId: String
    let payee: String
    let amount: Double
    let deviceId: String
    let failedOtp: Int

    enum CodingKeys: String, CodingKey {
        case payee, amount
        case customerId = "customer_id"
        case deviceId = "device_id"
        case failedOtp = "failed_otp"
    }
}

struct StepUpBody: Encodable {
    let deviceId: String
    enum CodingKeys: String, CodingKey { case deviceId = "device_id" }
}

struct DemoScenario: Identifiable {
    let id: String
    let title: String
    let detail: String
    let body: ConfirmBody
}

enum DemoScenarios {
    static let all: [DemoScenario] = [
        DemoScenario(
            id: "routine",
            title: "Обычный перевод",
            detail: "Знакомый получатель, привычная сумма. Ожидаем SENT.",
            body: ConfirmBody(customerId: "aigerim", payee: "KZ12 Mother", amount: 20_000, deviceId: "iphone-aigerim", failedOtp: 0)
        ),
        DemoScenario(
            id: "fakeCall",
            title: "Ложный звонок",
            detail: "Крупный перевод на «безопасный счёт». Ожидаем HOLD.",
            body: ConfirmBody(customerId: "aigerim", payee: "KZ99 Safe account", amount: 900_000, deviceId: "iphone-aigerim", failedOtp: 0)
        ),
        DemoScenario(
            id: "takeover",
            title: "Чужое устройство",
            detail: "Новый вход и неудачные OTP. Step-up с этого устройства не пройдёт.",
            body: ConfirmBody(customerId: "aigerim", payee: "KZ99 Safe account", amount: 900_000, deviceId: Config.unknownDeviceID, failedOtp: 3)
        ),
        DemoScenario(
            id: "genuine",
            title: "Крупная покупка",
            detail: "Законный крупный перевод. HOLD, затем подтверждение со своего устройства.",
            body: ConfirmBody(customerId: "timur", payee: "UZ88 Car dealer", amount: 2_000_000, deviceId: "android-timur", failedOtp: 0)
        ),
    ]
}
