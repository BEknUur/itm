import SwiftUI

@main
struct SafeStepApp: App {
    @State private var model = AppModel()

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(model)
                .tint(Color(red: 0.106, green: 0.212, blue: 0.365))
        }
    }
}

struct RootView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        Group {
            if model.session == nil {
                SignInView()
            } else if model.payment == nil {
                TransferView()
            } else {
                ResultView()
            }
        }
        .task {
            if model.session != nil, model.customers.isEmpty {
                await model.restore()
            }
        }
    }
}

struct SignInView: View {
    @Environment(AppModel.self) private var model
    @State private var email = ""
    @State private var password = ""

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Text("Тот же вход, что на сайте. Email и пароль Firebase. Деньги не переводятся.")
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                    TextField("Email", text: $email)
                        .textContentType(.username)
                        .keyboardType(.emailAddress)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    SecureField("Пароль", text: $password)
                        .textContentType(.password)
                }
                if let error = model.error {
                    Text(error).foregroundStyle(.red)
                }
                Section {
                    Button("Войти") {
                        Task { await model.signIn(email: email, password: password) }
                    }
                    .disabled(model.busy || email.isEmpty || password.isEmpty)
                }
            }
            .navigationTitle("SafeStep")
            .overlay { if model.busy { ProgressView() } }
        }
    }
}

struct TransferView: View {
    @Environment(AppModel.self) private var model
    @State private var customerId = "aigerim"
    @State private var payee = "KZ12 Mother"
    @State private var amount = "20000"
    @State private var failedOTP = 0
    @State private var unknownDevice = false

    var body: some View {
        NavigationStack {
            List {
                Section("Сценарии") {
                    ForEach(DemoScenarios.all) { scenario in
                        Button {
                            Task { await model.confirm(scenario.body) }
                        } label: {
                            VStack(alignment: .leading, spacing: 4) {
                                Text(scenario.title).font(.headline)
                                Text(scenario.detail)
                                    .font(.subheadline)
                                    .foregroundStyle(.secondary)
                            }
                        }
                        .disabled(model.busy)
                    }
                }
                Section("Свой перевод") {
                    if model.customers.isEmpty {
                        Text("Список клиентов не загрузился.")
                            .foregroundStyle(.secondary)
                    } else {
                        Picker("Клиент", selection: $customerId) {
                            ForEach(model.customers) { customer in
                                Text(customer.name).tag(customer.id)
                            }
                        }
                    }
                    TextField("Получатель", text: $payee)
                    TextField("Сумма, ₸", text: $amount)
                        .keyboardType(.numberPad)
                    Stepper("Неудачные OTP: \(failedOTP)", value: $failedOTP, in: 0...10)
                    Toggle("Чужое устройство", isOn: $unknownDevice)
                    Button("Подтвердить") { Task { confirmCustom() } }
                        .disabled(model.busy || payee.trimmingCharacters(in: .whitespaces).isEmpty)
                }
                if let error = model.error {
                    Text(error).foregroundStyle(.red)
                }
            }
            .navigationTitle("Перевод")
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button("Выйти") { model.signOut() }
                }
            }
            .overlay { if model.busy { ProgressView() } }
            .onAppear {
                if customerId.isEmpty, let first = model.customers.first {
                    customerId = first.id
                }
            }
        }
    }

    private func confirmCustom() {
        let digits = amount.filter(\.isNumber)
        let value = Double(digits) ?? 0
        guard value > 0 else {
            model.error = "Введите сумму больше нуля."
            return
        }
        let customer = model.customers.first { $0.id == customerId }
        let device = unknownDevice ? Config.unknownDeviceID : (customer?.trustedDeviceID ?? Config.unknownDeviceID)
        let body = ConfirmBody(
            customerId: customerId,
            payee: payee.trimmingCharacters(in: .whitespacesAndNewlines),
            amount: value,
            deviceId: device,
            failedOtp: failedOTP
        )
        Task { await model.confirm(body) }
    }
}

struct ResultView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        NavigationStack {
            List {
                if let payment = model.payment {
                    Section {
                        LabeledContent("Статус", value: payment.status.rawValue)
                        LabeledContent("Получатель", value: payment.payee)
                        LabeledContent("Сумма", value: tenge(payment.amount))
                        LabeledContent("Балл", value: "\(payment.score)")
                        if !payment.signals.isEmpty {
                            Text(payment.signals.joined(separator: ", "))
                                .font(.subheadline)
                                .foregroundStyle(.secondary)
                        }
                    }
                    if payment.status == .held {
                        holdSection(payment)
                    } else {
                        Section {
                            Text(closedCopy(payment.status))
                        }
                    }
                }
                if let error = model.error {
                    Text(error).foregroundStyle(.red)
                }
            }
            .navigationTitle("Результат")
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button("Новый перевод") { model.clearPayment() }
                }
            }
            .overlay { if model.busy { ProgressView() } }
        }
    }

    @ViewBuilder
    private func holdSection(_ payment: Payment) -> some View {
        Section("Предупреждение") {
            Picker("Язык", selection: Bindable(model).language) {
                ForEach(AppLanguage.allCases) { language in
                    Text(language.label).tag(language)
                }
            }
            .onChange(of: model.language) { _, language in
                Task { await model.setLanguage(language) }
            }
            if let warning = model.warning {
                Text(warning.title).font(.headline)
                Text(warning.body)
                if !warning.reasons.isEmpty {
                    Text(warning.reasons.joined(separator: "\n"))
                        .font(.subheadline)
                        .foregroundStyle(.secondary)
                }
                Text(warning.action)
                    .font(.subheadline)
            }
            HoldCountdown(until: payment.holdUntil)
            Text("Таймер только показывает срок. Сам он перевод не отправляет.")
                .font(.footnote)
                .foregroundStyle(.secondary)
            LabeledContent("Попытки step-up", value: "\(payment.stepUpAttempts)")
            Button(model.warning?.confirmLabel ?? "Это я, подтвердить") {
                Task { await model.approve(fromTrustedDevice: true) }
            }
            .disabled(model.busy)
            Button("Проверить с чужого устройства") {
                Task { await model.approve(fromTrustedDevice: false) }
            }
            .disabled(model.busy)
            Button(model.warning?.denyLabel ?? "Это не я", role: .destructive) {
                Task { await model.deny() }
            }
            .disabled(model.busy)
        }
    }

    private func closedCopy(_ status: PaymentStatus) -> String {
        switch status {
        case .sent: "Проверка пройдена. Удержания не было."
        case .released: "Удержание снято. Перевод в этой демонстрации разрешён."
        case .cancelled: "Перевод отменён. Деньги в демонстрации не уходят."
        case .held: ""
        }
    }

    private func tenge(_ amount: Double) -> String {
        let number = amount.formatted(.number.grouping(.automatic).precision(.fractionLength(0)))
        return "\(number) ₸"
    }
}

struct HoldCountdown: View {
    let until: Date?

    var body: some View {
        TimelineView(.periodic(from: .now, by: 1)) { context in
            if let until {
                let remaining = max(0, Int(until.timeIntervalSince(context.date)))
                let minutes = remaining / 60
                let seconds = remaining % 60
                Text(String(format: "Пауза %02d:%02d", minutes, seconds))
                    .font(.title2.monospacedDigit())
                if remaining == 0 {
                    Text("Срок паузы вышел. Платёж остаётся на удержании, пока его не подтвердят или не отменят.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }
            }
        }
    }
}
