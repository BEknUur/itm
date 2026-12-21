import Foundation
import LocalAuthentication
import UserNotifications

@MainActor
@Observable
final class AppModel {
    var session: Session?
    var customers: [Customer] = []
    var payment: Payment?
    var warning: HoldWarning?
    var warningFailed = false
    var language: AppLanguage = .ru
    var history: [Payment] = []
    var audit: [AuditEvent] = []
    var queue: [Payment] = []
    var analytics: Analytics?
    var csvPreview = ""
    var operatorMessage = ""
    var notice = ""
    var busy = false
    var error: String?
    var tab = 0

    var role: String { session.map { SafeStepAPI.role(in: $0.idToken) } ?? "customer" }
    var text: (String) -> String { { L10n.t($0, self.language) } }

    private var pollTask: Task<Void, Never>?

    init() {
        session = SafeStepAPI.loadSession()
        if let raw = UserDefaults.standard.string(forKey: "safestep_lang"), let lang = AppLanguage(rawValue: raw) {
            language = lang
        }
    }

    func signIn(email: String, password: String) async {
        await authenticate { try await SafeStepAPI.signIn(email: email, password: password) }
    }

    func signUp(email: String, password: String) async {
        await authenticate { try await SafeStepAPI.signUp(email: email, password: password) }
    }

    func signInWithGoogle() async {
        busy = true
        error = nil
        defer { busy = false }
        do {
            let idToken = try await GoogleAuth.signIn()
            let session = try await SafeStepAPI.signInWithGoogle(idToken: idToken)
            SafeStepAPI.saveSession(session)
            self.session = session
            try await reloadCustomers(session)
            loadHistory()
        } catch {
            if GoogleAuth.isCancel(error) { return }
            self.error = error.localizedDescription
        }
    }

    func restore() async {
        guard let session else { return }
        await run {
            try await self.reloadCustomers(session)
            self.loadHistory()
            if let id = UserDefaults.standard.string(forKey: self.holdKey), self.payment == nil {
                let (fresh, payment) = try await SafeStepAPI.payment(id: id, session: self.session ?? session)
                self.keep(fresh)
                if payment.status == .held {
                    self.payment = payment
                    await self.loadWarning()
                    self.startPolling()
                }
            }
        }
    }

    func signOut() {
        pollTask?.cancel()
        GoogleAuth.signOut()
        SafeStepAPI.clearSession()
        session = nil
        customers = []
        payment = nil
        warning = nil
        history = []
        audit = []
        queue = []
        error = nil
    }

    func setLanguage(_ language: AppLanguage) async {
        self.language = language
        UserDefaults.standard.set(language.rawValue, forKey: "safestep_lang")
        if payment?.status == .held { await loadWarning() }
    }

    func confirm(_ body: ConfirmBody) async {
        guard let session else { return }
        await run {
            let (fresh, payment) = try await SafeStepAPI.confirm(body, session: session)
            self.keep(fresh)
            self.payment = payment
            self.remember(payment)
            if payment.status == .held {
                UserDefaults.standard.set(payment.id, forKey: self.holdKey)
                await self.loadWarning()
                self.startPolling()
            } else {
                self.warning = nil
            }
        }
    }

    func retryWarning() async {
        await loadWarning()
    }

    func approve(fromTrustedDevice: Bool) async {
        guard let session, let payment else { return }
        if fromTrustedDevice {
            let ok = await confirmFace()
            guard ok else {
                error = "Face ID не подтвердил владельца."
                return
            }
        }
        let deviceId = fromTrustedDevice
            ? (customers.first { $0.id == payment.customerId }?.trustedDeviceID ?? payment.deviceId)
            : Config.unknownDeviceID
        await run {
            do {
                let (fresh, updated) = try await SafeStepAPI.approve(paymentId: payment.id, deviceId: deviceId, session: session)
                self.keep(fresh)
                self.payment = updated
                self.remember(updated)
                if updated.status != .held {
                    self.warning = nil
                    UserDefaults.standard.removeObject(forKey: self.holdKey)
                    self.pollTask?.cancel()
                }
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
            self.remember(updated)
            self.warning = nil
            UserDefaults.standard.removeObject(forKey: self.holdKey)
            self.pollTask?.cancel()
        }
    }

    func openHistory(_ item: Payment) async {
        guard let session else { return }
        await run {
            let (fresh, payment) = try await SafeStepAPI.payment(id: item.id, session: session)
            self.keep(fresh)
            self.payment = payment
            self.remember(payment)
            if payment.status == .held {
                await self.loadWarning()
                self.startPolling()
            }
            await self.loadAudit()
        }
    }

    func loadAudit() async {
        guard let session, let payment else { return }
        do {
            let (fresh, events) = try await SafeStepAPI.audit(paymentId: payment.id, session: session)
            keep(fresh)
            audit = events
        } catch {
            audit = []
            if role != "operator" {
                operatorMessage = text("operatorOnly")
            }
        }
    }

    func loadOperator() async {
        guard let session else { return }
        guard role == "operator" else {
            operatorMessage = text("operatorOnly")
            queue = []
            analytics = nil
            return
        }
        await run {
            let (fresh, payments) = try await SafeStepAPI.payments(session: session)
            self.keep(fresh)
            self.queue = payments
            let (fresh2, analytics) = try await SafeStepAPI.analytics(session: fresh)
            self.keep(fresh2)
            self.analytics = analytics
            self.operatorMessage = ""
        }
    }

    func decide(paymentId: String, release: Bool, reason: String) async {
        guard let session else { return }
        let trimmed = reason.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            error = "Нужна причина решения."
            return
        }
        await run {
            let (fresh, _) = try await SafeStepAPI.decide(paymentId: paymentId, release: release, reason: trimmed, session: session)
            self.keep(fresh)
            await self.loadOperator()
        }
    }

    func enableNotifications() async {
        await requestNoticePermission()
    }

    func exportCSV() async {
        guard let session else { return }
        await run {
            let (fresh, csv) = try await SafeStepAPI.exportCSV(session: session)
            self.keep(fresh)
            self.csvPreview = String(csv.prefix(400))
        }
    }

    func clearPayment() {
        pollTask?.cancel()
        payment = nil
        warning = nil
        warningFailed = false
        audit = []
        error = nil
    }

    private var holdKey: String { "safestep.hold.\(session?.email ?? "none")" }

    private func authenticate(_ work: () async throws -> Session) async {
        await run {
            let session = try await work()
            SafeStepAPI.saveSession(session)
            self.session = session
            try await self.reloadCustomers(session)
            self.loadHistory()
        }
    }

    private func reloadCustomers(_ session: Session) async throws {
        let (fresh, customers) = try await SafeStepAPI.customers(session: session)
        keep(fresh)
        self.customers = customers
    }

    private func loadWarning() async {
        guard let session, let payment else { return }
        do {
            let (fresh, warning) = try await SafeStepAPI.warning(paymentId: payment.id, language: language, session: session)
            keep(fresh)
            self.warning = warning
            warningFailed = false
        } catch {
            warning = nil
            warningFailed = true
            self.error = error.localizedDescription
        }
    }

    private func remember(_ payment: Payment) {
        history.removeAll { $0.id == payment.id }
        history.insert(payment, at: 0)
        history = Array(history.prefix(12))
        UserDefaults.standard.set(history.map(\.id), forKey: "safestep.history.\(session?.email ?? "")")
    }

    private func loadHistory() {
        let ids = UserDefaults.standard.stringArray(forKey: "safestep.history.\(session?.email ?? "")") ?? []
        history = ids.compactMap { id in history.first { $0.id == id } }
        Task { await refreshHistory(ids) }
    }

    private func refreshHistory(_ ids: [String]) async {
        guard let session else { return }
        var loaded: [Payment] = []
        var fresh = session
        for id in ids {
            if let (next, payment) = try? await SafeStepAPI.payment(id: id, session: fresh) {
                fresh = next
                loaded.append(payment)
            }
        }
        keep(fresh)
        history = loaded
    }

    private func startPolling() {
        pollTask?.cancel()
        pollTask = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(3))
                await self?.refreshHeldPayment()
            }
        }
    }

    private func refreshHeldPayment() async {
        guard let session, let payment, payment.status == .held else { return }
        guard let (fresh, updated) = try? await SafeStepAPI.payment(id: payment.id, session: session) else { return }
        keep(fresh)
        guard updated.status != .held else { return }
        self.payment = updated
        remember(updated)
        warning = nil
        notice = text("heldNotice") + ": " + updated.status.rawValue
        UserDefaults.standard.removeObject(forKey: holdKey)
        pollTask?.cancel()
        postNotice(updated)
    }

    private func requestNoticePermission() async {
        _ = try? await UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound])
    }

    private func postNotice(_ payment: Payment) {
        let content = UNMutableNotificationContent()
        content.title = "SafeStep"
        content.body = "\(payment.payee): \(payment.status.rawValue)"
        let request = UNNotificationRequest(identifier: payment.id, content: content, trigger: nil)
        UNUserNotificationCenter.current().add(request)
    }

    private func confirmFace() async -> Bool {
        let context = LAContext()
        var error: NSError?
        guard context.canEvaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, error: &error) else {
            // Simulator without enrolled Face ID still lets the demo continue.
            return true
        }
        return (try? await context.evaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, localizedReason: "Подтвердите, что это вы")) ?? false
    }

    private func keep(_ session: Session) {
        self.session = session
        SafeStepAPI.saveSession(session)
    }

    private func run(_ work: () async throws -> Void) async {
        busy = true
        error = nil
        defer { busy = false }
        do { try await work() } catch { self.error = error.localizedDescription }
    }
}
