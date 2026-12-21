# SafeStep

Деплой Railway + Vercel: [`DEPLOYMENT.md`](DEPLOYMENT.md).

**Публичное демо:** https://safestep-itm.vercel.app (для новой Firebase-защиты нужен redeploy; см. [`DEPLOYMENT.md`](DEPLOYMENT.md))

**iOS-клиент:** [`ios/README.md`](ios/README.md). Тот же API: перевод, удержание, step-up, история и операторская очередь.

**API / Swagger:** https://itm-production-fed97f30.up.railway.app/docs

Публичный backend и прокси `/api` проверены 17 ноября 2026: 16 API-сценариев напрямую,
16 через Vercel и 15 браузерных сценариев прошли. Доказательства:
`SIS 10-11/evidence/hosted-2026-11-17/`.

SafeStep — учебный антифрод-MVP: моделирует задержку рискованного платежа в момент Confirm
на 30 минут и дополнительное подтверждение владельцем или решение оператора.
Проверка устройства демонстрационная; криптографическое доказательство владения не реализовано.
Цикл: **Confirm → Score → Hold → Step-up / Fast-release**.

## iOS

Нужен Mac с Xcode 16 или новее. Платный Apple Developer не нужен: симулятор подписывается локально.

```bash
open ios/SafeStep/SafeStep.xcodeproj
```

В Xcode выбери любой iPhone Simulator и нажми Run. Либо из терминала, подставив имя симулятора, который есть на этой машине (`xcrun simctl list devices available`):

```bash
xcodebuild -project ios/SafeStep/SafeStep.xcodeproj -scheme SafeStep \
  -destination 'platform=iOS Simulator,name=iPhone 16' build
```

Вход — email/пароль Firebase проекта `itpm-7dd24` или Google. Для Google положи `GoogleService-Info.plist` в `ios/SafeStep/SafeStep/`; файл в Git не хранится. Bundle ID: `kz.kbtu.safestep.ios`.

Приложение ходит в `https://itm-production-fed97f30.up.railway.app`. Есть перевод, удержание, предупреждение на ru/kk/uz/ky, step-up с Face ID, история, тёмная и светлая тема. Оператор видит очередь, аналитику и CSV. Оценка риска остаётся на сервере. Подробности: [`ios/README.md`](ios/README.md).

## Запуск

```bash
make up      # db + backend + frontend в Docker
make test    # тесты бэкенда (Postgres, база safestep_test)
make down    # остановить, данные сохраняются
make clean   # остановить и удалить базу
```

- Веб-интерфейс: http://localhost:3000 (разделы клиента, оператора, аналитики и совместная демонстрация)
- API-документация (Swagger): http://localhost:8001/docs
- Порты меняются через `WEB_PORT`, `API_PORT`, `DB_PORT` (по умолчанию 3000, 8001, 5433), см. `.env.example`
- Пороги риска банка (threshold, hold_minutes и т.д.) настраиваются в `backend/.env.example`. Скопируй его в `backend/.env`, Docker подхватит файл автоматически.

Для Firebase Authentication скопируй `frontend/.env.example` в `frontend/.env.local`,
заполни настройки Firebase Web App и включи Email/Password и Google в Firebase Console.
Для backend укажи `SAFESTEP_FIREBASE_PROJECT_ID` в `backend/.env`; локально можно
использовать Application Default Credentials через `GOOGLE_APPLICATION_CREDENTIALS`.
Без настроек Firebase приложение не откроет демо и явно покажет, какие frontend-переменные
нужно добавить.

Для разработки без Docker: `make dev-db`, потом `make dev-api` и `make dev-web` → http://localhost:5173

Если стандартные порты заняты, не останавливайте чужие сервисы:

```bash
DB_PORT=55433 API_PORT=18001 WEB_PORT=13000 docker compose up --build -d
```

В этом случае веб-интерфейс доступен на http://localhost:13000, Swagger — на http://localhost:18001/docs.

## SIS 10–11

Материалы команды находятся в `SIS 10-11/`: 11 Word-документов и `SIS10-11.pptx`.
Это учебный MVP: профили и переводы демонстрационные, реальные деньги не перемещаются.
NAFC — локальный outbox, а не живое подключение. Firebase Authentication защищает доступ к приложению и API.
Роль `operator` задаётся серверным Firebase custom claim; обычный пользователь получает роль `customer`.
Операторские API дополнительно проверяют claim на backend. Имя оператора в форме — демонстрационное, а совпадение
`device_id` не доказывает владение физическим устройством.

Назначить операторскую роль можно из `backend/`:

```bash
cd backend && uv run python scripts/set_firebase_role.py operator@example.com operator
```

После изменения роли пользователь должен выйти и войти снова.

- **ISS-06:** непустая причина решения оператора обязательна в UI и API; автоматической подстановки нет.
- **ISS-04:** ошибка загрузки предупреждения отображается с повторным запросом.
- **CR-01:** поиск по началу всего `customer_id` или `payee`, без учёта регистра и пробелов по краям запроса.
  `aig` находит `aigerim`, `ge` — нет; `KZ12` находит `KZ12 Mother`, `Mother` — нет.
  Статусы: All / Held / Sent / Released / Cancelled; изначально Held; очистка сбрасывает запрос и выбирает All.
- Дополнительно: восстановление выбранного платежа после перезагрузки, обновлённый светлый интерфейс
  с собственной маркой SafeStep и отдельная операционная аналитика (`backend/ANALYTICS.md`).
  Аналитика не подменяет CR-01 из документов команды.

Техническая реализация в этой итерации — Beknur; материалы и проверка документов — командная работа.
Роли в таблице ниже обозначают темы защиты, а не подтверждённое авторство изменений кода.

Проверка (PostgreSQL должен работать; тесты удаляют таблицы **только в разрешённой тестовой БД**):

```bash
cd backend
uv run pytest -q
```

Для нестандартного порта передайте `SAFESTEP_TEST_DATABASE_URL` с БД `safestep_test`
или `safestep_sis1011_test`. Не используйте рабочую БД приложения.

Во `frontend/`: `npm ci`, `npm test`, `npm run lint`, `npm run build`.
Браузерные проверки и снимки находятся в `qa/` и `SIS 10-11/evidence/`.
Итоговое соответствие требованиям и реальные результаты: `SIS 10-11/IMPLEMENTATION-VERIFICATION.md`.
Исторические количества тестов в Word не следует выдавать за результаты новой версии:
ориентируйтесь на свежие журналы запуска и приложение к сдаче.

## Демо для защиты (кнопки-сценарии над формой)

| Сценарий | Что происходит | Что показываем |
|---|---|---|
| Routine transfer | score 0 → SENT | обычные платежи не тормозятся |
| Fake “security service” call | score 75 → HOLD, предупреждение на казахском | переключаем язык RU/KZ/UZ/KY, жмём «Бұл мен емеспін» → CANCELLED, инцидент уходит в NAFC feed |
| Account takeover | score 100 → HOLD, вход с нового устройства | step-up с телефона мошенника → 403, после 3 попыток блокировка (423) |
| Genuine big payment | score 55 → HOLD | оператор справа жмёт **Fast-release** → у клиента слева «Transfer released» |

После этого нажимаем **Audit** у платежа (журнал событий) и **Export audit trail (CSV)**.

## Кто что защищает

| Фича (SIS3) | Кто | Backend | Frontend |
|---|---|---|---|
| Risk Score | Temirlan | `domain/risk_rules.py`, `use_cases/payments.py` (ConfirmPayment) | `features/confirm-payment` |
| Automatic Hold | Dias | `domain/entities.py` (Payment.hold), `core/config.py` (hold_minutes) | `entities/payment/ui` (HoldTimer), `widgets/hold-screen` |
| Step-up Verification | Beibars | `use_cases/step_up.py` | `features/step-up` |
| Multilingual Warning | Bekzat | `domain/warnings.py` | `features/select-language` |
| Fast-release | Beknur | `use_cases/fast_release.py`, `application/common.py` (HoldResolver) | `features/hold-decision`, `widgets/payments-queue` |
| Explainable Audit Trail | Temirlan | `use_cases/audit.py`, таблица `audit_events` | `entities/audit` |
| NAFC Connector (mock) | Beknur | `OutboxIncidentGateway` в `infrastructure/db/repositories.py` | `widgets/nafc-feed` |

## Архитектура

**Backend** (`backend/app`): FastAPI, Clean Architecture, DI через Dishka, Postgres (SQLAlchemy async + asyncpg).

```
domain/          сущности, правила скоринга, тексты предупреждений (без зависимостей от фреймворков)
application/     use cases + интерфейсы (Protocol): репозитории, AuditLog, IncidentGateway
infrastructure/  SQLAlchemy-модели, репозитории, outbox NAFC, seed демо-клиентов
presentation/    FastAPI-роутеры и pydantic-схемы (только вызывают use case)
core/            Settings (пороги банка, env SAFESTEP_*), Dishka providers
```

- **SOLID:** новое правило риска добавляется новым классом `RiskRule`, скорер при этом не меняется (OCP). Use cases зависят от интерфейсов, а не от SQLAlchemy (DIP).
- **DRY:** освобождение и отмену платежа выполняет один `HoldResolver`, его используют и клиентский step-up, и оператор.
- **KISS:** нет воркеров. Истечение hold считается по `hold_until`, а после истечения платёж **не уходит сам** и ждёт решения.

**Frontend** (`frontend/src`): React + Vite + TS, Feature-Sliced Design.
Слои `app → pages → widgets → features → entities → shared`. Каждый слой импортирует только нижние слои, и только через `index.ts` слайса.

## Вне скоупа MVP

Data lake, ML-модель, voice callback, живая интеграция с Антифрод-центром (сейчас outbox), Alembic-миграции (сейчас `create_all`).
