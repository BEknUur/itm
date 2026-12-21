import Foundation

enum Config {
    /// Current Railway service. The November host itm-production.up.railway.app is gone.
    static let apiBase = URL(string: "https://itm-production-fed97f30.up.railway.app")!

    /// Public Firebase web key, same project as frontend/.env.example.
    /// Email/password sign-in uses the Identity Toolkit REST API, so the app
    /// does not need a separate iOS client registered in Firebase.
    static let firebaseAPIKey = "AIzaSyBGgL7A575U2xG7WvvyYXCxuwdP9GnkgY0"
    static let firebaseProjectID = "itpm-7dd24"
    static let googleClientID = "292574573597-001rmtdnl2aesfd6djs5a6f8m52e4af7.apps.googleusercontent.com"

    static let unknownDeviceID = "unknown-android"
}

enum AppLanguage: String, CaseIterable, Identifiable {
    case ru, kk, uz, ky

    var id: String { rawValue }

    var label: String {
        switch self {
        case .ru: "Русский"
        case .kk: "Қазақша"
        case .uz: "Oʻzbekcha"
        case .ky: "Кыргызча"
        }
    }

    static func fromCustomer(_ code: String) -> AppLanguage {
        AppLanguage(rawValue: code) ?? .ru
    }
}
