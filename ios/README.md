# SafeStep iOS

Клиентское приложение для того же API, что и сайт. Бэкенд не дублируется: оценка риска, удержание и step-up остаются на сервере. Очередь оператора и аналитика остаются в вебе.

## Что нужно

Mac, Xcode 16 или новее, любой iPhone Simulator. Платный аккаунт Apple Developer не нужен: подпись для симулятора в проекте выключена.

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

Минимальная версия iOS для приложения — 17.

## Вход и API

Email и пароль Firebase проекта `itpm-7dd24`, те же, что на сайте. Google-вход тоже работает.

Положи `GoogleService-Info.plist` в `ios/SafeStep/SafeStep/GoogleService-Info.plist`. Файл в Git не хранится. Bundle ID приложения — `kz.kbtu.safestep.ios`. URL scheme берётся из `REVERSED_CLIENT_ID`.

Запросы идут на `https://itm-production-fed97f30.up.railway.app`. Старый адрес `itm-production.up.railway.app` не используется.

В приложении четыре учебных сценария (обычный перевод, ложный звонок, чужое устройство, крупная покупка) и форма своего перевода. Таймер удержания только показывает срок и сам перевод не отправляет.
