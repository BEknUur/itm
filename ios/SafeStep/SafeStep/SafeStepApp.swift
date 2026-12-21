import SwiftUI

@main
struct SafeStepApp: App {
    @State private var model = AppModel()
    @AppStorage("safestep_theme") private var themeRaw = AppTheme.dark.rawValue

    private var theme: AppTheme { AppTheme(rawValue: themeRaw) ?? .dark }

    var body: some Scene {
        WindowGroup {
            RootView(theme: theme) { themeRaw = theme.next.rawValue }
                .environment(model)
                .environment(\.palette, Palette.of(theme))
                .preferredColorScheme(theme == .dark ? .dark : .light)
                .tint(Palette.of(theme).brand)
                .onOpenURL { url in
                    _ = GoogleAuth.handle(url)
                }
                .task { GoogleAuth.configure() }
        }
    }
}

struct RootView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette
    let theme: AppTheme
    let toggleTheme: () -> Void

    var body: some View {
        Group {
            if model.session == nil {
                SignInView(theme: theme, toggleTheme: toggleTheme)
            } else {
                MainTabs(theme: theme, toggleTheme: toggleTheme)
            }
        }
        .background(palette.background.ignoresSafeArea())
        .task {
            if model.session != nil { await model.restore() }
            if ProcessInfo.processInfo.arguments.contains("-safeStepWalkthrough") {
                await Walkthrough.run(model)
            }
        }
    }
}

struct MainTabs: View {
    @Environment(AppModel.self) private var model
    let theme: AppTheme
    let toggleTheme: () -> Void

    var body: some View {
        TabView(selection: Bindable(model).tab) {
            Group {
                if model.payment == nil {
                    TransferView(theme: theme, toggleTheme: toggleTheme)
                } else {
                    ResultView(theme: theme, toggleTheme: toggleTheme)
                }
            }
            .tabItem { Label(model.text("transfer"), systemImage: "arrow.left.arrow.right") }
            .tag(0)

            HistoryView(theme: theme, toggleTheme: toggleTheme)
                .tabItem { Label(model.text("history"), systemImage: "clock") }
                .tag(1)

            OperatorView(theme: theme, toggleTheme: toggleTheme)
                .tabItem { Label(model.text("operator"), systemImage: "person.2") }
                .tag(2)
        }
    }
}

struct ScreenHeader: View {
    @Environment(\.palette) private var palette
    @Environment(AppModel.self) private var model
    let theme: AppTheme
    let toggleTheme: () -> Void
    var showsSignOut = false

    var body: some View {
        HStack(spacing: 12) {
            Image("Logo")
                .resizable()
                .scaledToFit()
                .frame(width: 40, height: 40)
            VStack(alignment: .leading, spacing: 2) {
                Text("SafeStep").font(.headline).foregroundStyle(palette.text)
                Text(model.text("tagline")).font(.caption).foregroundStyle(palette.secondary)
            }
            Spacer()
            Menu {
                ForEach(AppLanguage.allCases) { language in
                    Button(language.label) { Task { await model.setLanguage(language) } }
                }
            } label: {
                Text(model.language.rawValue.uppercased())
                    .font(.caption.weight(.bold))
                    .foregroundStyle(palette.brand)
                    .padding(.horizontal, 8)
                    .padding(.vertical, 6)
                    .background(palette.surface2)
                    .clipShape(Capsule())
            }
            Button(theme == .dark ? model.text("themeLight") : model.text("themeDark"), action: toggleTheme)
                .font(.caption.weight(.semibold))
                .foregroundStyle(palette.brand)
            if showsSignOut {
                Button(model.text("signOut")) { model.signOut() }
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(palette.secondary)
            }
        }
        .padding(.horizontal, 20)
        .padding(.top, 6)
        .padding(.bottom, 10)
    }
}

struct SignInView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette
    let theme: AppTheme
    let toggleTheme: () -> Void
    @State private var email = ""
    @State private var password = ""
    @State private var creating = false

    var body: some View {
        VStack(spacing: 0) {
            ScreenHeader(theme: theme, toggleTheme: toggleTheme)
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    Image("Logo").resizable().scaledToFit().frame(width: 88, height: 88)
                    Text(model.text("hero")).font(.title2.weight(.bold)).foregroundStyle(palette.text)
                    Text(model.text("loginHint")).font(.subheadline).foregroundStyle(palette.secondary)
                    Card {
                        VStack(spacing: 12) {
                            TextField(model.text("email"), text: $email)
                                .textContentType(.username)
                                .keyboardType(.emailAddress)
                                .textInputAutocapitalization(.never)
                                .autocorrectionDisabled()
                                .modifier(FieldBackground())
                                .accessibilityIdentifier("email")
                            SecureField(model.text("password"), text: $password)
                                .textContentType(.password)
                                .modifier(FieldBackground())
                                .accessibilityIdentifier("password")
                            if let error = model.error {
                                Text(error).font(.footnote).foregroundStyle(palette.danger).frame(maxWidth: .infinity, alignment: .leading)
                            }
                            Button(creating ? model.text("signUp") : model.text("signIn")) {
                                Task {
                                    if creating { await model.signUp(email: email, password: password) }
                                    else { await model.signIn(email: email, password: password) }
                                }
                            }
                            .buttonStyle(BrandButton())
                            .disabled(model.busy || email.isEmpty || password.count < 6)
                            .accessibilityIdentifier("signIn")
                            Button(model.text("google")) { Task { await model.signInWithGoogle() } }
                                .font(.subheadline.weight(.semibold))
                                .foregroundStyle(palette.cyan)
                                .disabled(model.busy)
                                .accessibilityIdentifier("google")
                            Button(creating ? model.text("signIn") : model.text("signUp")) { creating.toggle() }
                                .font(.footnote)
                                .foregroundStyle(palette.secondary)
                        }
                    }
                }
                .padding(.horizontal, 20)
                .padding(.bottom, 28)
            }
        }
        .overlay { if model.busy { ProgressView().tint(palette.brand) } }
    }
}

struct TransferView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette
    let theme: AppTheme
    let toggleTheme: () -> Void
    @State private var customerId = "aigerim"
    @State private var payee = "KZ12 Mother"
    @State private var amount = "20000"
    @State private var failedOTP = 0
    @State private var unknownDevice = false

    var body: some View {
        VStack(spacing: 0) {
            ScreenHeader(theme: theme, toggleTheme: toggleTheme, showsSignOut: true)
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    Text(model.text("scenarios")).font(.title3.weight(.bold)).foregroundStyle(palette.text)
                    Text(model.text("scenariosHint")).font(.subheadline).foregroundStyle(palette.secondary)
                    ForEach(DemoScenarios.all) { scenario in
                        Button { Task { await model.confirm(scenario.body) } } label: {
                            Card {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(scenario.title).font(.headline).foregroundStyle(palette.text)
                                    Text(scenario.detail).font(.subheadline).foregroundStyle(palette.secondary)
                                }
                            }
                        }
                        .disabled(model.busy)
                        .accessibilityIdentifier("scenario-\(scenario.id)")
                    }
                    Card {
                        VStack(alignment: .leading, spacing: 12) {
                            Text(model.text("custom")).font(.headline).foregroundStyle(palette.text)
                            Picker("Клиент", selection: $customerId) {
                                ForEach(model.customers) { Text($0.name).tag($0.id) }
                            }
                            .tint(palette.brand)
                            TextField(model.text("payee"), text: $payee).modifier(FieldBackground())
                            TextField(model.text("amount"), text: $amount).keyboardType(.numberPad).modifier(FieldBackground())
                            Stepper("OTP: \(failedOTP)", value: $failedOTP, in: 0...10).foregroundStyle(palette.text)
                            Toggle(model.text("unknownDevice"), isOn: $unknownDevice).tint(palette.brand).foregroundStyle(palette.text)
                            Button(model.text("confirm")) { confirmCustom() }
                                .buttonStyle(BrandButton())
                                .disabled(model.busy)
                                .accessibilityIdentifier("confirmCustom")
                        }
                    }
                    if let error = model.error { Text(error).foregroundStyle(palette.danger) }
                    if !model.notice.isEmpty { Text(model.notice).foregroundStyle(palette.ok) }
                }
                .padding(.horizontal, 20)
                .padding(.bottom, 36)
            }
            .safeAreaPadding(.bottom, 88)
        }
        .overlay { if model.busy { ProgressView().tint(palette.brand) } }
    }

    private func confirmCustom() {
        let value = Double(amount.filter(\.isNumber)) ?? 0
        guard value > 0 else { model.error = "Введите сумму больше нуля."; return }
        let customer = model.customers.first { $0.id == customerId }
        let device = unknownDevice ? Config.unknownDeviceID : (customer?.trustedDeviceID ?? Config.unknownDeviceID)
        Task {
            await model.confirm(ConfirmBody(
                customerId: customerId,
                payee: payee.trimmingCharacters(in: .whitespacesAndNewlines),
                amount: value,
                deviceId: device,
                failedOtp: failedOTP
            ))
        }
    }
}

struct ResultView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette
    let theme: AppTheme
    let toggleTheme: () -> Void

    var body: some View {
        VStack(spacing: 0) {
            ScreenHeader(theme: theme, toggleTheme: toggleTheme, showsSignOut: true)
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    Button(model.text("newTransfer")) { model.clearPayment() }
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(palette.brand)
                    if let payment = model.payment {
                        Card {
                            VStack(alignment: .leading, spacing: 10) {
                                StatusChip(status: payment.status)
                                row("Получатель", payment.payee)
                                row("Сумма", tenge(payment.amount))
                                row("Балл", "\(payment.score)")
                                if !payment.signals.isEmpty {
                                    Text(payment.signals.joined(separator: ", ")).font(.subheadline).foregroundStyle(palette.secondary)
                                }
                            }
                        }
                        if payment.status == .held { holdCard(payment) }
                        else {
                            Card { Text(closedCopy(payment.status)).foregroundStyle(palette.text) }
                        }
                        auditCard
                    }
                    if let error = model.error { Text(error).foregroundStyle(palette.danger) }
                    if !model.notice.isEmpty { Text(model.notice).foregroundStyle(palette.ok) }
                }
                .padding(.horizontal, 20)
                .padding(.bottom, 36)
            }
            .safeAreaPadding(.bottom, 88)
        }
        .overlay { if model.busy { ProgressView().tint(palette.brand) } }
        .task { await model.loadAudit() }
    }

    private var auditCard: some View {
        Card {
            VStack(alignment: .leading, spacing: 8) {
                Text(model.text("audit")).font(.headline).foregroundStyle(palette.text)
                if model.audit.isEmpty {
                    Text(model.role == "operator" ? "Событий нет." : model.text("operatorOnly"))
                        .font(.subheadline).foregroundStyle(palette.secondary)
                } else {
                    ForEach(model.audit) { event in
                        Text("\(event.action) · \(event.actor)").font(.footnote).foregroundStyle(palette.secondary)
                    }
                }
            }
        }
    }

    private func holdCard(_ payment: Payment) -> some View {
        Card {
            VStack(alignment: .leading, spacing: 12) {
                if model.warningFailed {
                    Button(model.text("retry")) { Task { await model.retryWarning() } }
                        .buttonStyle(BrandButton())
                        .accessibilityIdentifier("retryWarning")
                }
                if let warning = model.warning {
                    Text(warning.title).font(.headline).foregroundStyle(palette.warn)
                    Text(warning.body).foregroundStyle(palette.text)
                    Text(warning.action).font(.subheadline).foregroundStyle(palette.secondary)
                }
                Button("Уведомить, если оператор изменит удержание") {
                    Task { await model.enableNotifications() }
                }
                .font(.footnote.weight(.semibold))
                .foregroundStyle(palette.cyan)
                HoldCountdown(until: payment.holdUntil)
                Text(model.text("faceHint")).font(.footnote).foregroundStyle(palette.muted)
                Button(model.warning?.confirmLabel ?? model.text("approveTrusted")) {
                    Task { await model.approve(fromTrustedDevice: true) }
                }
                .buttonStyle(BrandButton())
                .accessibilityIdentifier("approveTrusted")
                Button(model.text("approveUnknown")) { Task { await model.approve(fromTrustedDevice: false) } }
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(palette.cyan)
                    .accessibilityIdentifier("approveUnknown")
                Button(model.warning?.denyLabel ?? model.text("deny")) { Task { await model.deny() } }
                    .buttonStyle(BrandButton(destructive: true))
                    .accessibilityIdentifier("deny")
            }
        }
    }

    private func row(_ title: String, _ value: String) -> some View {
        HStack {
            Text(title).foregroundStyle(palette.secondary)
            Spacer()
            Text(value).foregroundStyle(palette.text).fontWeight(.semibold)
        }
        .font(.subheadline)
    }

    private func closedCopy(_ status: PaymentStatus) -> String {
        switch status {
        case .sent: "Проверка пройдена. Удержания не было."
        case .released: "Удержание снято."
        case .cancelled: "Перевод отменён."
        case .expired: "Срок удержания истёк. Перевод сам не отправился."
        case .held: ""
        }
    }

    private func tenge(_ amount: Double) -> String {
        amount.formatted(.number.grouping(.automatic).precision(.fractionLength(0))) + " ₸"
    }
}

struct HistoryView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette
    let theme: AppTheme
    let toggleTheme: () -> Void

    var body: some View {
        VStack(spacing: 0) {
            ScreenHeader(theme: theme, toggleTheme: toggleTheme, showsSignOut: true)
            ScrollView {
                VStack(spacing: 12) {
                    if model.history.isEmpty {
                        Text(model.text("historyEmpty")).foregroundStyle(palette.secondary).padding(.top, 24)
                    }
                    ForEach(model.history) { payment in
                        Button {
                            model.tab = 0
                            Task { await model.openHistory(payment) }
                        } label: {
                            Card {
                                HStack {
                                    VStack(alignment: .leading, spacing: 4) {
                                        Text(payment.payee).foregroundStyle(palette.text).font(.headline)
                                        Text(payment.status.rawValue).foregroundStyle(palette.secondary).font(.caption)
                                    }
                                    Spacer()
                                    Text(model.text("restore")).foregroundStyle(palette.brand).font(.caption.weight(.bold))
                                }
                            }
                        }
                    }
                }
                .padding(20)
            }
        }
    }
}

struct OperatorView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.palette) private var palette
    let theme: AppTheme
    let toggleTheme: () -> Void
    @State private var query = ""
    @State private var status = "HELD"
    @State private var reason = ""

    var body: some View {
        VStack(spacing: 0) {
            ScreenHeader(theme: theme, toggleTheme: toggleTheme, showsSignOut: true)
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    if model.role != "operator" {
                        Card { Text(model.text("operatorOnly")).foregroundStyle(palette.text) }
                    } else {
                        TextField(model.text("search"), text: $query).modifier(FieldBackground())
                        Picker("Статус", selection: $status) {
                            Text("HELD").tag("HELD")
                            Text("ALL").tag("ALL")
                            Text("SENT").tag("SENT")
                            Text("RELEASED").tag("RELEASED")
                            Text("CANCELLED").tag("CANCELLED")
                            Text("EXPIRED").tag("EXPIRED")
                        }
                        .pickerStyle(.segmented)
                        ForEach(filtered) { payment in
                            Card {
                                VStack(alignment: .leading, spacing: 8) {
                                    Text("\(payment.customerId) · \(payment.payee)").foregroundStyle(palette.text)
                                    Text("\(payment.status.rawValue) · \(payment.score)").foregroundStyle(palette.secondary)
                                    if payment.status == .held {
                                        TextField(model.text("reason"), text: $reason).modifier(FieldBackground())
                                        HStack {
                                            Button(model.text("release")) { Task { await model.decide(paymentId: payment.id, release: true, reason: reason) } }
                                            Button(model.text("cancel")) { Task { await model.decide(paymentId: payment.id, release: false, reason: reason) } }
                                        }
                                        .foregroundStyle(palette.brand)
                                    }
                                }
                            }
                        }
                        if let analytics = model.analytics {
                            Card {
                                Text(model.text("analytics")).font(.headline).foregroundStyle(palette.text)
                                Text("Всего \(analytics.totalPayments) · удержано \(analytics.heldPayments) · сейчас \(analytics.currentHeld)")
                                    .foregroundStyle(palette.secondary)
                            }
                        }
                        Button(model.text("export")) { Task { await model.exportCSV() } }.buttonStyle(BrandButton())
                        if !model.csvPreview.isEmpty {
                            Text(model.csvPreview).font(.caption.monospaced()).foregroundStyle(palette.secondary)
                        }
                    }
                    if let error = model.error { Text(error).foregroundStyle(palette.danger) }
                }
                .padding(20)
            }
        }
        .task { await model.loadOperator() }
    }

    private var filtered: [Payment] {
        let prefix = query.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        return model.queue.filter { payment in
            (status == "ALL" || payment.status.rawValue == status) &&
            (prefix.isEmpty || payment.customerId.lowercased().hasPrefix(prefix) || payment.payee.lowercased().hasPrefix(prefix))
        }
    }
}

struct StatusChip: View {
    @Environment(\.palette) private var palette
    let status: PaymentStatus
    var body: some View {
        Text(status.rawValue)
            .font(.caption.weight(.bold))
            .padding(.horizontal, 10)
            .padding(.vertical, 5)
            .foregroundStyle(color)
            .background(color.opacity(0.14))
            .clipShape(Capsule())
    }
    private var color: Color {
        switch status {
        case .sent, .released: palette.ok
        case .held: palette.warn
        case .cancelled, .expired: palette.danger
        }
    }
}

struct HoldCountdown: View {
    @Environment(\.palette) private var palette
    let until: Date?
    var body: some View {
        TimelineView(.periodic(from: .now, by: 1)) { context in
            if let until {
                let remaining = max(0, Int(until.timeIntervalSince(context.date)))
                Text(String(format: "Пауза %02d:%02d", remaining / 60, remaining % 60))
                    .font(.title2.monospacedDigit().weight(.semibold))
                    .foregroundStyle(palette.warn)
            }
        }
    }
}

enum Walkthrough {
    @MainActor
    static func run(_ model: AppModel) async {
        let env = ProcessInfo.processInfo.environment
        guard let email = env["SAFESTEP_EMAIL"], let password = env["SAFESTEP_PASSWORD"] else { return }
        if model.session != nil { model.signOut() }
        await pause()
        await model.signIn(email: email, password: password)
        await pause()
        await model.setLanguage(.kk)
        await pause()
        await model.setLanguage(.ru)
        await model.confirm(DemoScenarios.all[0].body)
        await pause()
        model.clearPayment()
        await model.confirm(DemoScenarios.all[1].body)
        await pause()
        await model.setLanguage(.kk)
        await pause()
        await model.approve(fromTrustedDevice: false)
        await pause()
        await model.approve(fromTrustedDevice: true)
        await pause()
        model.clearPayment()
        await model.confirm(DemoScenarios.all[2].body)
        await pause()
        await model.deny()
        await pause()
        model.tab = 1
        await pause()
        model.tab = 2
        await model.loadOperator()
        await pause()
        model.tab = 2
        await model.loadOperator()
        await pause()
        model.signOut()
        await pause()
        guard let operatorEmail = env["SAFESTEP_OPERATOR_EMAIL"],
              let operatorPassword = env["SAFESTEP_OPERATOR_PASSWORD"] else { return }
        await model.signIn(email: operatorEmail, password: operatorPassword)
        model.tab = 0
        model.clearPayment()
        await model.confirm(DemoScenarios.all[1].body)
        await pause()
        model.tab = 2
        await model.loadOperator()
        await pause()
        await model.exportCSV()
        await pause()
        if let held = model.queue.first(where: { $0.status == .held }) {
            await model.decide(paymentId: held.id, release: true, reason: "Проверка оператора: перевод настоящий")
            await model.loadOperator()
            await pause()
        }
    }

    private static func pause() async {
        try? await Task.sleep(for: .seconds(2.2))
    }
}
