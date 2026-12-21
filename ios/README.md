# SafeStep iOS

Нативное SwiftUI-приложение для того же API, что и сайт. Оценка риска, удержание и step-up остаются на сервере. В приложении есть клиентский перевод, история и операторская очередь.

## Что нужно

- Mac с Xcode 16 или новее
- iOS 17 или новее
- любой iPhone Simulator

Платный аккаунт Apple Developer не нужен. Для симулятора проект подписывается локально (`Sign to Run Locally`).

При первом открытии Xcode скачает пакет [GoogleSignIn-iOS](https://github.com/google/GoogleSignIn-iOS).

## Запуск

```bash
open ios/SafeStep/SafeStep.xcodeproj
```

Выбери симулятор iPhone вверху окна и нажми Run.

Из терминала имя симулятора должно совпадать с тем, что установлено локально:

```bash
xcrun simctl list devices available
xcodebuild -project ios/SafeStep/SafeStep.xcodeproj -scheme SafeStep \
  -destination 'platform=iOS Simulator,name=iPhone 16' build
```

## Вход

Проект Firebase: `itpm-7dd24`. Можно войти email/паролем, как на сайте, или через Google.

Bundle ID приложения: `kz.kbtu.safestep.ios`.

Для Google Sign-In положи файл Firebase iOS в:

```text
ios/SafeStep/SafeStep/GoogleService-Info.plist
```

Файл в Git не хранится. Без него email-вход работает, Google-вход нет.

В `ios/SafeStep/Info.plist` уже заданы:

- URL scheme из `REVERSED_CLIENT_ID`: `com.googleusercontent.apps.292574573597-001rmtdnl2aesfd6djs5a6f8m52e4af7`
- `GIDClientID`: `292574573597-001rmtdnl2aesfd6djs5a6f8m52e4af7.apps.googleusercontent.com`

Роль берётся из Firebase custom claim. Обычный пользователь — `customer`. Операторский раздел открывается только при `role: operator`. После смены роли нужно выйти и войти снова.

## API

Запросы идут на `https://itm-production-fed97f30.up.railway.app`. Старый адрес `itm-production.up.railway.app` не используется.

Swagger: https://itm-production-fed97f30.up.railway.app/docs

## Что есть в приложении

- тёмная и светлая тема, логотип SafeStep
- языки интерфейса и предупреждения: ru / kk / uz / ky
- четыре учебных сценария: обычный перевод, ложный звонок, чужое устройство, крупная покупка
- форма своего перевода
- удержание 30 минут: таймер только показывает срок и сам перевод не отправляет
- step-up: подтверждение со своего устройства, проверка с чужого, отказ «Это не я»
- Face ID перед подтверждением со своего устройства; на симуляторе без Face ID демо продолжается
- история переводов и восстановление удержания после перезапуска
- оператор: очередь, поиск, фильтр статусов, fast-release и отмена с причиной, аналитика, выгрузка CSV
- локальное уведомление, когда удержание меняет статус

Оценка риска считается на сервере. Порог удержания — 50 баллов.
