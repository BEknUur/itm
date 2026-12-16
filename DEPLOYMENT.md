# Railway backend + PostgreSQL / Vercel frontend

## Railway account migration — 16 December 2026

The replacement Railway project is `sublime-healing`, production environment:

- Backend: <https://itm-production-fed97f30.up.railway.app/api/health>, verified
  HTTP 200 with `{"status":"ok"}`.
- The GitHub service uses Root Directory `/backend`, `Dockerfile`, and healthcheck
  `/api/health`. Deployment `83e94394-4131-433d-9833-df487f52e33c` succeeded
  from commit `9f01de8`.
- Railway supplies `PORT=8080` for this deployment. The public domain targets
  **8080**, not the old service's 8000.
- A new `Postgres` service is running in the same project.
  `SAFESTEP_DATABASE_URL` references `${{Postgres.DATABASE_URL}}`.
  This is a new database with synthetic seed data, not a migration of old records.
- `frontend/vercel.json` now forwards API calls to this replacement backend.
  Vercel production deployment `dpl_DaGUyL9NKVMb3BkN7ZJ4wNYVm6w6` is ready:
  <https://safestep-itm.vercel.app/api/health> returns HTTP 200 and
  `{"status":"ok"}` with `Cache-Control: no-store`.
  It was deployed from tracked frontend source plus the updated proxy config;
  commit the config change before future Git-based deployments.
- `SAFESTEP_FIREBASE_PROJECT_ID=itpm-7dd24` is configured, but the Firebase
  service-account secret still needs to be provided as
  `SAFESTEP_FIREBASE_SERVICE_ACCOUNT_JSON`. Do not enable `SAFESTEP_LOCAL_DEMO_AUTH`
  to bypass this requirement on the public deployment. A successful healthcheck
  alone does not verify signed-in API access.
  An unauthenticated `/api/customers` request returns 401 as intended; a bearer
  probe currently returns 503, `Firebase token verification is unavailable`.

The November deployment details below are historical; the old Railway domain
must not be used for new frontend deployments.

## Live deployment — verified 17 November 2026

| Component | Address / status |
| --- | --- |
| Frontend | <https://safestep-itm.vercel.app> |
| Railway backend | <https://itm-production.up.railway.app/api/health> → HTTP 200, `{"status":"ok"}` |
| Vercel API proxy | <https://safestep-itm.vercel.app/api/health> → HTTP 200, `{"status":"ok"}` |
| Interactive API documentation | <https://itm-production.up.railway.app/docs> |
| PostgreSQL | Existing `Postgres` service in the same Railway project; real demo CRUD verified |

The backend's successful deployment is `f31a100d-e977-4935-87f2-eaaa1ad73f07`
from application commit `be624ba`. It uses the Dockerfile under `/backend`,
listens on port 8000, and checks `/api/health`. The public domain targets 8000.
GitHub watch paths are restricted to `/backend/**` to avoid backend rebuilds for
documentation-only commits. No paid plan was activated by this deployment work;
Railway trial/usage limits still apply.

**Hosted results:** 16 direct Railway API cases, 16 API cases through Vercel,
and 15 Firefox browser scenarios passed. These are separate checks, not one
combined unit-test suite. Browser checks include real demo status changes,
operator reasons, prefix/status filters, polling, audit, RU/KZ and mobile layout.
Warning/analytics error responses were deliberately injected by the test browser
to verify Retry; they were not real service incidents. Outputs are kept separate
from older coursework evidence in `SIS 10-11/evidence/hosted-2026-11-17/`.

### Original build failure and its fix

`Railpack could not determine how to build the app` with a listing of `backend/`,
`frontend/`, Word files and `docker-compose.yml` means the old deployment tried
to build the repository root. Adding a root-level `start.sh` is not the fix.
The service must use **Root Directory `/backend`**, find its **`Dockerfile`**, and
be redeployed **from source after the settings are changed**. A failed historical
deployment keeps its old logs/settings; it does not describe the new successful
deployment. The app root `/` is not the API health endpoint; use `/api/health`.

The instructions below remain a reproducible setup guide.

This is a **pre-authentication deployment snapshot** for a public educational demo
with simulated data, not a bank. The source now requires Firebase Authentication
for the web app and API; that protection is not active on the existing hosted
deployment until the Firebase settings below are configured and the updated code
is redeployed. Do not upload real banking, identity or customer data. No live bank
or NAFC connection is configured.

## 0. Firebase Authentication

1. Create a Firebase project and register a Web App. Enable **Email/Password** and
   **Google** under Authentication → Sign-in method. Add the deployed frontend
   domain to Authentication → Settings → Authorized domains.
2. Set the Web App's `apiKey`, `authDomain`, `projectId`, and `appId` as
   `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`,
   `VITE_FIREBASE_PROJECT_ID`, and `VITE_FIREBASE_APP_ID` in the Vercel project's
   Production/Preview environments. To enable analytics, also set
   `VITE_FIREBASE_MEASUREMENT_ID` to the Web App's `G-...` Measurement ID from its
   linked Google Analytics data stream. Analytics is disabled while that value is
   empty. These values are public client configuration, not server credentials.
   Rebuild and redeploy after setting them.
3. Set `SAFESTEP_FIREBASE_PROJECT_ID` to the same project ID in Railway. Provide
   backend credentials using Railway's secret variables:
   `SAFESTEP_FIREBASE_SERVICE_ACCOUNT_JSON` (the service-account JSON), or use
   Application Default Credentials where available. Never put the service-account
   key in the frontend or commit it to Git.
4. For local Docker Compose, copy the Firebase Web App values into root `.env`
   and set the backend project ID and credential in `backend/.env`. For Vite
   development, copy `frontend/.env.example` to `frontend/.env.local`.

All demo pages and API operations require a signed-in Firebase user. Customer
users default to the `customer` role. Operator screens and endpoints require the
Firebase custom claim `role: "operator"`; the backend checks this claim, so hiding
the operator navigation in the frontend is not the authorization boundary.

Set a role with the backend administration script:

```bash
cd backend
uv run python scripts/set_firebase_role.py operator@example.com operator
```

The script preserves existing custom claims and supports `customer` or `operator`.
The user must sign out and sign in again, or force-refresh their Firebase ID token,
after the claim changes. The health endpoint remains public.

## 1. Railway

1. Sign in at <https://railway.com> using GitHub and grant access to `BEknUur/itm`.
2. Create a project, add **PostgreSQL**, then add a service from that GitHub repo
   in the **same project/environment**. Provider billing/trial availability is
   account-dependent; review any charges before confirming them.
3. In the backend service's settings set **Root Directory** to `/backend`.
   Railway should detect `backend/Dockerfile`. Do not deploy `frontend` here.
4. In that service's **Variables** set:

   ```text
   SAFESTEP_DATABASE_URL=${{Postgres.DATABASE_URL}}
   ```

   Select the PostgreSQL reference from Railway's variable picker. If its service
   is named differently, use that name instead of `Postgres`. This is a reference,
   not a password to copy into source code or chat. Normal `postgres://` and
   `postgresql://` URLs are converted to asyncpg automatically.
5. Set **Healthcheck Path** to `/api/health` (timeout 120 seconds is sufficient
   for the demo). Use the Docker image's default start command; it listens on
   Railway's `PORT`, falling back to 8000 locally. Do not override it with a
   hardcoded development `--reload` command.
6. Deploy/redeploy after variables are set. On first start the application creates
   its tables and synthetic customers. The PostgreSQL service stores the data;
   the backend container's filesystem is not the database.
7. **Settings → Networking → Generate Domain**. Open:

   ```text
   https://YOUR-BACKEND.up.railway.app/api/health
   https://YOUR-BACKEND.up.railway.app/docs
   ```

   Health must return `{"status":"ok"}` before continuing. Keep the database
   connection string private; only the public backend origin is needed next.

This guide uses dashboard settings rather than depending on a legacy
`railway.toml` deployment configuration.

## 2. Configure Vercel's /api proxy

Once the real Railway backend origin exists, run from `frontend/`:

```sh
npm run configure:vercel -- https://YOUR-BACKEND.up.railway.app
```

This creates **`frontend/vercel.json`** from `vercel.template.json`, with:

- `/api/:path*` → the same `/api/:path*` on Railway;
- no API caching (payment statuses/audit must remain current);
- a SPA fallback that does not replace API failures with the HTML page.

Commit/push that generated file before the Vercel deployment. There is deliberately
no active placeholder origin in source: deploying the frontend before this step
would leave `/api` unconfigured. No database URL or token belongs in `VITE_*`.

## 3. Vercel

1. Sign in at <https://vercel.com> using GitHub; import `BEknUur/itm`.
2. **Root Directory: `frontend`**, Framework: **Vite**, Node.js: **22.x**.
3. Install: `npm ci`; Build: `npm run build`; Output: `dist`.
   The generated `vercel.json` contains these settings.
4. Deploy `main`. No frontend environment secret is required for the rewrite.
5. Open `https://YOUR-SITE.vercel.app/api/health`. It must return JSON, not HTML.
6. Open the site's client/operator/demo screens and confirm the visible demo label.

Browser calls use the frontend's `/api` origin, so no cross-origin browser CORS
setup is required for this architecture. If making browser calls directly to
Railway instead, configure `SAFESTEP_CORS_ORIGINS` as a JSON array of the exact
frontend origins. CORS is not authentication.

## 4. Hosted verification

After both public URLs exist, verify this **own authorized demo only**:

```powershell
Set-Location qa
npm ci
npx playwright install firefox
$env:QA_FIREBASE_API_KEY = "YOUR_PUBLIC_WEB_API_KEY"
$env:QA_FIREBASE_EMAIL = "YOUR_QA_USER_EMAIL"
$env:QA_FIREBASE_PASSWORD = "YOUR_QA_USER_PASSWORD"
$env:ALLOW_REMOTE_DEMO = "1"
$env:API_URL = "https://YOUR-BACKEND.up.railway.app"
npm run test:api
$env:APP_URL = "https://YOUR-SITE.vercel.app"
npm test
```

These tests create simulated records; they never clear the database. The browser
suite checks transfers, holds, reasons, prefix/status filters, actual polling,
warning failure/Retry, audit, RU/KZ and mobile behaviour. Screenshots and JSON
results identify the URLs actually tested. If Vercel's deployment protection is
enabled, use an authorized accessible demo domain or configure access in Vercel;
do not confuse its login page with a passing application test.

**Prepared locally is not deployed:** do not mark Railway/Vercel deployment or
hosted tests complete until real domains and provider deployment results exist.
