# Novaro AI — Marketing Command Center

Premium internal platform for digital agency teams: CRM, campaigns, content, analytics, AI operations assistant, client portal, and billing — one cohesive system.

## Stack

| Layer | Tech |
|---|---|
| Frontend | Next.js 14 (App Router), TypeScript, Tailwind CSS, Recharts, Framer Motion, TanStack Query |
| Backend | Python 3.11+, FastAPI, Motor (MongoDB), Pydantic v2, Anthropic SDK |
| Database | MongoDB (Atlas in production) |
| Auth | JWT access + refresh (HttpOnly cookies) + RBAC (`founder` → `manager` → `member`) |

## Project structure

```
novaro/
├── frontend/          # Next.js app (port 3000)
├── backend/           # FastAPI app (port 8000)
├── docker-compose.yml
└── README.md
```

## Quick start

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local

# Backend
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed          # demo data
uvicorn app.main:app --reload --port 8000

# Frontend (new terminal)
cd frontend && npm install && npm run dev
```

Open [http://localhost:3000](http://localhost:3000) — login: `chaudharykuldip453@gmail.com` / `Kuldip@1027`

## Navigation (sidebar groups)

| Group | Modules |
|---|---|
| **Grow** | CRM, Pipeline, Funnels, Forms |
| **Engage** | Email, SMS/WhatsApp, Social, Automation |
| **Analyze** | Analytics, SEO, Ads, Reviews |
| **Run** | Calendar, Invoicing, Tasks, Clients, Settings |

Secondary routes (Campaigns, Studio, Reports, Billing, etc.) are in **⌘K** command palette.

---

## Environment variables

### Backend (`backend/.env`)

Copy from `backend/.env.example`. All variables:

| Variable | Required | Description |
|---|---|---|
| `MONGODB_URI` | Yes | MongoDB connection string |
| `JWT_SECRET` | Yes | Access token signing key (long random string) |
| `JWT_REFRESH_SECRET` | Yes | Refresh token signing key |
| `ANTHROPIC_API_KEY` | For AI | Claude API key |
| `ANTHROPIC_MODEL` | No | Default `claude-sonnet-4-6` |
| `ENCRYPTION_KEY` | Prod | Fernet key for OAuth/social tokens at rest (32+ chars) |
| `FRONTEND_ORIGIN` | Yes | Primary CORS origin (e.g. `http://localhost:3000`) |
| `API_BASE_URL` | Yes | Public backend URL for OAuth redirect URIs |
| `CORS_ORIGINS` | No | Comma-separated extra allowed origins |
| `COOKIE_SECURE` | Prod | Set `true` when serving over HTTPS |
| `RATE_LIMIT_ENABLED` | No | Default `true` |
| `RATE_LIMIT_PER_MINUTE` | No | Default `120` |
| `AUTH_RATE_LIMIT_PER_MINUTE` | No | Login/register limit, default `10` |

#### Providers (backend-only secrets)

| Variable | Description |
|---|---|
| `EMAIL_PROVIDER` | `mock`, `resend`, `sendgrid`, or `brevo` |
| `EMAIL_FROM` | Default from address |
| `EMAIL_PROVIDER_KEY` | Single API key for the chosen email provider |
| `WHATSAPP_TOKEN` | WhatsApp Cloud API access token |
| `WHATSAPP_PHONE_ID` | WhatsApp phone number ID |
| `WHATSAPP_WABA_ID` | WhatsApp Business Account ID (optional) |
| `WHATSAPP_VERIFY_TOKEN` | Webhook verify token (default `novaro-verify`) |
| `SMS_PROVIDER` | `mock` or `twilio` |
| `SMS_PROVIDER_KEY` | Auth token, or `account_sid:auth_token` for Twilio |
| `SMS_ACCOUNT_ID` | Twilio Account SID (if not using composite key) |
| `SMS_FROM_NUMBER` | Sender number (E.164) |
| `META_APP_ID` / `META_APP_SECRET` | Meta OAuth (Ads + Social) |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Google OAuth |
| `GOOGLE_ADS_DEVELOPER_TOKEN` | Google Ads API token |
| `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` | Razorpay (client invoices) |
| `STRIPE_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET` | Stripe (client invoices) |
| `STORAGE_PROVIDER` | `mock`, `s3`, or `cloudinary` |
| `STORAGE_KEY` | S3 access key or Cloudinary API key |
| `STORAGE_SECRET` | S3 secret or Cloudinary API secret |
| `STORAGE_BUCKET` | S3 bucket name or Cloudinary cloud name |
| `STORAGE_PUBLIC_BASE_URL` | Optional CDN/base URL for public objects |
| `STORAGE_REGION` | AWS region (default `ap-south-1`) |
| `ANTHROPIC_API_KEY` | Claude API key |
| `ANTHROPIC_MODEL` | Default `claude-sonnet-4-6` |

Legacy names (`RESEND_API_KEY`, `WHATSAPP_ACCESS_TOKEN`, `TWILIO_*`, `AWS_*`, etc.) still work as aliases.

**Connect Meta/Google:** Settings → Integrations, or OAuth URLs under `/api/integrations/`  
**WhatsApp inbound:** `POST /api/public/webhooks/whatsapp`

#### Google (Ads, GA4, Calendar)

**Connect Ads:** `GET /api/integrations/google_ads/connect?clientId={id}&accountId={customerId}`  
**Connect GA4:** `GET /api/integrations/ga4/connect?clientId={id}&accountId={propertyId}`  
**Calendar:** reuses Google OAuth token for appointment sync  

#### Payments webhooks

`POST /api/public/webhooks/razorpay`, `POST /api/public/webhooks/stripe`

#### LinkedIn Social (optional)

| Variable | Description |
|---|---|
| `LINKEDIN_CLIENT_ID` | LinkedIn app ID |
| `LINKEDIN_CLIENT_SECRET` | LinkedIn secret |

#### Example `.env` provider block

```env
EMAIL_PROVIDER=resend
EMAIL_PROVIDER_KEY=re_xxxx
WHATSAPP_TOKEN=EAAxxxx
WHATSAPP_PHONE_ID=1234567890
WHATSAPP_WABA_ID=9876543210
SMS_PROVIDER=twilio
SMS_PROVIDER_KEY=ACxxxx:your_auth_token
SMS_FROM_NUMBER=+14155551234
META_APP_ID=
META_APP_SECRET=
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_ADS_DEVELOPER_TOKEN=
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
STRIPE_SECRET_KEY=
STORAGE_PROVIDER=s3
STORAGE_KEY=AKIA...
STORAGE_SECRET=...
STORAGE_BUCKET=novaro-assets
ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=claude-sonnet-4-6
```

### Frontend (`frontend/.env.local`)

| Variable | Description |
|---|---|
| `NEXT_PUBLIC_API_URL` | Backend API base (optional if using Next.js rewrite proxy) |

---

## Integrations hub

Open **Settings → Integrations** (or `GET /api/integrations/hub?clientId=`).

| Provider | How to connect |
|---|---|
| Meta Ads | OAuth via Settings → Connect |
| Google Ads | OAuth via Settings → Connect |
| GA4 | OAuth via Settings → Connect |
| WhatsApp | Set `WHATSAPP_TOKEN` + `WHATSAPP_PHONE_ID` |
| Email | Set `EMAIL_PROVIDER` + `EMAIL_PROVIDER_KEY` |
| Payments | Set Razorpay or Stripe env vars |
| Google Calendar | Connect Google Ads OAuth first |
| Webhooks / Zapier | Settings → create HTTPS webhook endpoint |

Tokens are **encrypted at rest** with `ENCRYPTION_KEY`. Metrics sync runs every **30 minutes**; manual sync: `POST /api/integrations/sync`.

---

## AI operations assistant

- **⌘K command palette** — ask about any client's data, draft actions (broadcasts, funnels, etc.)
- **Daily briefing** — dashboard panel + `POST /api/ai/assistant/briefing/generate`
- **Human approval required** for all send/spend actions (`ai_proposals` collection)

Requires `ANTHROPIC_API_KEY`.

---

## Billing & usage

Agency SaaS plans (separate from client invoice payments):

- **Billing page** `/billing` — plan, limits, per-client usage
- **API:** `GET /api/billing/subscription`, `GET /api/billing/usage`
- Limits enforced on clients, workflows, funnels creation

---

## Security

- Rate limiting on all API routes (stricter on auth)
- CORS locked to `FRONTEND_ORIGIN` (+ optional `CORS_ORIGINS`)
- Pydantic validation on all inputs; webhook URLs must be HTTPS
- Audit log: `GET /api/audit-logs` (manager+)
- API keys stored hashed server-side (founder-only)

---

## Testing

### Backend (pytest)

```bash
cd backend && source .venv/bin/activate
python -m pytest tests/ -v
```

Covers routers, workflow engine, AI assistant, settings/billing, analytics, ads, portal, and more.

### Frontend (Playwright)

Requires backend running with seeded data:

```bash
cd frontend
npx playwright install chromium
npm run test:e2e
```

Smoke tests: login, dashboard KPIs, grouped sidebar, ⌘K palette, settings integrations, strategist chat (mocked SSE), CRM (search, drawer, mocked AI summary), deals, billing.

---

## Module quality bar

Each module should meet this checklist before sign-off:

| Criterion | CRM (Contacts) |
|---|---|
| Loading / empty / error / success on every action | ✅ List, drawer, import, dedup, create, bulk delete, AI tab |
| List: search, filter, sort, pagination, bulk, detail view | ✅ + saved views, segment filter, contact drawer |
| Destructive actions confirm; writes audit-logged; RBAC in UI | ✅ Delete/merge/erase/DPDP; `log_audit` on writes; `canWrite`/`canManage` |
| Cross-module flow + passing test | ✅ Form → contact (`tests/test_crm_flow.py`, Flow A in `test_flows.py`) |
| AI useful output; never auto send/spend | ✅ Summarize only; disclaimer in UI; no outbound from AI route |
| Design system, responsive, a11y, reduced-motion | ✅ Shared UI kit; ListToolbar wraps on mobile |
| Seed data + README | ✅ Dedup pair + custom fields on client 0; this doc |

### CRM module features

| Feature | API |
|---|---|
| List / filter / sort | `GET /api/contacts?clientId=&q=&lifecycleStage=&tag=&segmentId=&sortBy=` |
| Create / update / delete | `POST/PATCH/DELETE /api/contacts/{id}` |
| Import with column map | `POST /api/contacts/import/preview`, `POST /api/contacts/import/mapped` |
| Dedup + merge | `GET /api/contacts/duplicates`, `POST /api/contacts/merge` |
| Custom fields | `GET/POST/DELETE /api/contact-fields` |
| DPDP export / erase | `GET /api/contacts/{id}/export`, `POST /api/contacts/{id}/erase` |
| AI summarize (read-only) | `POST /api/ai/crm/summarize-contact` |

**Demo:** After `python -m app.seed`, open **CRM** → search "Rajesh" → **Find duplicates** (2 dupes on first client) → drawer → **AI summarize**.

---

## Accessibility & performance

- Skip-to-content link, `:focus-visible` rings, improved contrast (`#8FA3BC` muted text)
- `prefers-reduced-motion` respected globally (sidebar animation, particles, KPI transitions)
- Heavy pages **code-split** via `next/dynamic` + `PageLoader` skeleton
- Charts lazy-loaded on dashboard/analytics
- TanStack Query caching: 60s default stale time, live dashboard polls every 45s

---

## Deployment

| Service | Target |
|---|---|
| Frontend | Vercel |
| Backend | Render / Railway |
| Database | MongoDB Atlas |

**Full production guide:** see [`RUNBOOK.md`](RUNBOOK.md) (Atlas setup, secrets, deploy, rollback, key rotation, backups, Sentry).

Quick checklist: `ENV=prod`, `COOKIE_SECURE=true`, `FRONTEND_ORIGIN` + `API_BASE_URL` as `https://`, Atlas `MONGODB_URI`, `SENTRY_DSN`. Do **not** run `python -m app.seed` in production.

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Agency (founder) | `chaudharykuldip453@gmail.com` | `Kuldip@1027` |
| Client portal | `portal@sahajclinic.in` | `client123` |
# marketingai
