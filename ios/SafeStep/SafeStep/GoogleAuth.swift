import GoogleSignIn
import UIKit

enum GoogleAuth {
    static var clientID: String {
        if let fromPlist = Bundle.main.object(forInfoDictionaryKey: "GIDClientID") as? String, !fromPlist.isEmpty {
            return fromPlist
        }
        if let path = Bundle.main.path(forResource: "GoogleService-Info", ofType: "plist"),
           let values = NSDictionary(contentsOfFile: path),
           let clientID = values["CLIENT_ID"] as? String,
           !clientID.isEmpty {
            return clientID
        }
        return Config.googleClientID
    }

    static func configure() {
        GIDSignIn.sharedInstance.configuration = GIDConfiguration(clientID: clientID)
    }

    static func handle(_ url: URL) -> Bool {
        GIDSignIn.sharedInstance.handle(url)
    }

    @MainActor
    static func signIn() async throws -> String {
        configure()
        var presenter = topViewController()
        for _ in 0..<10 where presenter == nil {
            try await Task.sleep(for: .milliseconds(150))
            presenter = topViewController()
        }
        guard let presenter else {
            throw APIError.message(0, "Не удалось открыть окно Google.")
        }
        let result = try await GIDSignIn.sharedInstance.signIn(withPresenting: presenter)
        guard let idToken = result.user.idToken?.tokenString, !idToken.isEmpty else {
            throw APIError.message(0, "Google не вернул токен входа.")
        }
        return idToken
    }

    static func signOut() {
        GIDSignIn.sharedInstance.signOut()
    }

    static func isCancel(_ error: Error) -> Bool {
        let nsError = error as NSError
        return nsError.domain == "com.google.GIDSignIn" && nsError.code == -5
    }

    @MainActor
    private static func topViewController() -> UIViewController? {
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        let window = scenes.flatMap(\.windows).first(where: \.isKeyWindow) ?? scenes.first?.windows.first
        var controller = window?.rootViewController
        while let presented = controller?.presentedViewController {
            controller = presented
        }
        return controller
    }
}
