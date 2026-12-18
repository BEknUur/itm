import Foundation

@MainActor
@Observable
final class AppModel {
    var session: Session?
    var customers: [Customer] = []
    var payment: Payment?
    var warning: HoldWarning?
    var language: AppLanguage = .ru
    var busy = false
    var error: String?

    init() {
        session = SafeStepAPI.loadSession()
    }

    func signIn(email: String, password: String) async {
        await run {
            let session = try await SafeStepAPI.signIn(email: email.trimmingCharacters(in: .whitespacesAndNewlines), password: password)
            SafeStepAPI.saveSession(session)
            self.session = session
            try await self.reloadCustomers(session)
        }
    }

    func restore() async {
        guard let session else { return }
        await run {
            try await self.reloadCustomers(session)
        }
    }

    func signOut() {
        SafeStepAPI.clearSession()
        session = nil
        customers = []
        payment = nil
        warning = nil
        error = nil
    }

    func confirm(_ body: ConfirmBody) async {
        guard let session else { return }
        await run {
            let (fresh, payment) = try await SafeStepAPI.confirm(body, session: session)
            self.keep(fresh)
            self.payment = payment
            self.language = self.languageFor(payment)
            if payment.status == .held {
                try await self.loadWarning(payment, session: fresh)
            } else {
                self.warning = nil
            }
        }
    }

    func setLanguage(_ language: AppLanguage) async {
        self.language = language
        guard let session, let payment, payment.status == .held else { return }
        await run {
            try await self.loadWarning(payment, session: session)
        }
    }

    func approve(fromTrustedDevice: Bool) async {
        guard let session, let payment else { return }
        let deviceId = fromTrustedDevice
            ? (customers.first { $0.id == payment.customerId }?.trustedDeviceID ?? payment.deviceId)
            : Config.unknownDeviceID
        await run {
            do {
                let (fresh, updated) = try await SafeStepAPI.approve(paymentId: payment.id, deviceId: deviceId, session: session)
                self.keep(fresh)
                self.payment = updated
                if updated.status != .held { self.warning = nil }
            } catch {
                let (fresh, updated) = try await SafeStepAPI.payment(id: payment.id, session: session)
                self.keep(fresh)
                self.payment = updated
                throw error
            }
        }
    }

    func deny() async {
        guard let session, let payment else { return }
        await run {
            let (fresh, updated) = try await SafeStepAPI.deny(paymentId: payment.id, session: session)
            self.keep(fresh)
            self.payment = updated
            self.warning = nil
        }
    }

    func clearPayment() {
        payment = nil
        warning = nil
        error = nil
    }

    private func reloadCustomers(_ session: Session) async throws {
        let (fresh, customers) = try await SafeStepAPI.customers(session: session)
        keep(fresh)
        self.customers = customers
    }

    private func loadWarning(_ payment: Payment, session: Session) async throws {
        let (fresh, warning) = try await SafeStepAPI.warning(paymentId: payment.id, language: language, session: session)
        keep(fresh)
        self.warning = warning
    }

    private func languageFor(_ payment: Payment) -> AppLanguage {
        let code = customers.first { $0.id == payment.customerId }?.language ?? "ru"
        return AppLanguage.fromCustomer(code)
    }

    private func keep(_ session: Session) {
        self.session = session
        SafeStepAPI.saveSession(session)
    }

    private func run(_ work: () async throws -> Void) async {
        busy = true
        error = nil
        defer { busy = false }
        do {
            try await work()
        } catch {
            self.error = error.localizedDescription
        }
    }
}
