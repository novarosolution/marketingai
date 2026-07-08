# Novaro AI — Production Runbook

Operations guide for deploying, monitoring, and recovering the Novaro marketing platform in production.

---

## Architecture (production)

| Component | Platform | URL example |
|-----------|----------|-------------|
| Frontend | Vercel | `https://app.novaro.in` |
| Backend API | Render or Railway | `https://api.novaro.in` |
| Database | MongoDB Atlas | `mongodb+srv://…/novaro` |
| Error tracking | Sentry | Project DSN in env |
| Object storage | S3 / Cloudinary | Per `STORAGE_*` env |

**Single scheduler rule:** Only **one** backend instance may run with `SCHEDULER_ENABLED=true`. Additional replicas must set `SCHEDULER_ENABLED=false` to avoid duplicate cron jobs.

---

## 1. MongoDB Atlas setup

1. Create a cluster at [MongoDB Atlas](https://cloud.mongodb.com) (M10+ recommended for production).
2. **Database Access** → Add user with `readWrite` on database `novaro`.
3. **Network Access** → Add Render/Railway outbound IPs, or `0.0.0.0/0` temporarily during first deploy (tighten after).
4. **Database** → Connect → Drivers → copy `mongodb+srv://…` URI.
5. Append database name if missing: `…mongodb.net/novaro?retryWrites=true&w=majority`.
6. Set `MONGODB_URI` in backend environment (Render/Railway dashboard).

**Verify:**

```bash
curl https://api.novaro.in/health
# {"status":"ok","db":"ok","env":"prod"}
```

**Never run the seed script in production** (`ENV=prod` is blocked). Create the first team user via `/api/auth/register` on an empty DB, or migrate from staging.

---

## 2. Generate production secrets

On a trusted machine (never commit output):

```bash
cd backend
python scripts/gen_secrets.py
```

Set in backend env:

| Variable | Purpose |
|----------|---------|
| `JWT_SECRET` | Access token signing |
| `JWT_REFRESH_SECRET` | Refresh token signing |
| `ENCRYPTION_KEY` | Fernet encryption for OAuth tokens at rest |
| `META_WEBHOOK_VERIFY_TOKEN` | Meta/WhatsApp webhook verification |

**Security guarantees (code-enforced in `ENV=prod`):**

- `COOKIE_SECURE=true` — HttpOnly cookies only over HTTPS
- `RATE_LIMIT_ENABLED=true` — API + auth rate limits active
- `FRONTEND_ORIGIN` + `API_BASE_URL` must be `https://`
- CORS locked to `FRONTEND_ORIGIN` (or explicit `CORS_ORIGINS` list)
- OAuth tokens stored encrypted (`encrypt_token` / Fernet)
- Team API keys stored as SHA-256 hashes only (`keyHash` in `api_keys` collection)

---

## 3. Deploy backend (Render)

1. Push repo to GitHub.
2. Render → **New Blueprint** → select `render.yaml`.
3. Set sync=false env vars from `backend/.env.production.example`:
   - `MONGODB_URI`, `FRONTEND_ORIGIN`, `API_BASE_URL`, `ANTHROPIC_API_KEY`, `SENTRY_DSN`, provider keys.
4. Add custom domain `api.novaro.in` → enable HTTPS.
5. Confirm health: `GET /health` returns `db: ok`.
6. Confirm jobs: `GET /health/jobs` shows 10 registered jobs and `scheduler_running: true`.

### Deploy backend (Railway)

1. Railway → New Project → Deploy from GitHub.
2. Set root to repo; Railway reads `railway.toml` (Dockerfile in `backend/`).
3. Add env vars from `backend/.env.production.example`.
4. Generate domain or attach `api.novaro.in`.
5. Keep `numReplicas: 1` until you split scheduler to a worker service.

---

## 4. Deploy frontend (Vercel)

1. Vercel → Import Git repo → set **Root Directory** to `frontend`.
2. Environment variables (Production):

   | Variable | Value |
   |----------|-------|
   | `NEXT_PUBLIC_API_URL` | `https://api.novaro.in` |
   | `BACKEND_URL` | `https://api.novaro.in` |
   | `NEXT_PUBLIC_SENTRY_DSN` | Sentry browser DSN (optional) |

3. Add custom domain `app.novaro.in`.
4. Redeploy after backend URL is live.

**Verify:** Login at `https://app.novaro.in/login`, dashboard loads, API calls succeed (Network tab → `/api/*` → 200).

---

## 5. Post-deploy checklist

- [ ] `ENV=prod` on backend
- [ ] `COOKIE_SECURE=true`
- [ ] Atlas IP allowlist updated
- [ ] OAuth redirect URIs updated in Meta/Google dashboards (`API_BASE_URL` + paths — see `SECRETS.md`)
- [ ] Webhook URLs registered (`SECRETS.md` checklist)
- [ ] `GET /health` → `status: ok`, `db: ok`
- [ ] `GET /health/jobs` → 10 jobs, scheduler running
- [ ] Sentry receiving test event (see §7)
- [ ] Rate limit: 11 rapid login attempts → 429 on auth routes
- [ ] CORS: browser requests from Vercel origin only (no `*`)

---

## 6. Scheduled jobs (production)

Jobs run in-process via APScheduler when `SCHEDULER_ENABLED=true`:

| Job ID | Interval | Purpose |
|--------|----------|---------|
| `metrics_sync` | 30 min | Channel metrics sync |
| `workflow_worker` | 1 min | Workflow automation |
| `social_worker` | 1 min | Scheduled social posts |
| `ads_sync` | 6 hr | Google/Meta ad sync |
| `scheduled_reports` | 1 hr | PDF report emails |
| `appointment_reminders` | 15 min | Calendar reminders |
| `invoice_overdue` | 6 hr | Mark overdue invoices |
| `review_sync` | 6 hr | GBP review sync |
| `seo_rank_job` | 24 hr | Keyword rank tracking |
| `daily_briefings` | 07:00 IST | AI daily briefings |

**Confirm in prod:**

```bash
curl https://api.novaro.in/health/jobs | jq .
```

Check backend logs for `Scheduler started (10 jobs` on boot.

---

## 7. Sentry error logging

### Backend

1. Create project at [sentry.io](https://sentry.io) → Python → FastAPI.
2. Set `SENTRY_DSN` in backend env.
3. Optional: `SENTRY_TRACES_SAMPLE_RATE=0.1` (10% performance traces).
4. Trigger test: temporarily raise in a staging deploy, or check Sentry after first 500 error.

### Frontend

1. Create JavaScript/Next.js project in Sentry (or reuse backend project).
2. Set `NEXT_PUBLIC_SENTRY_DSN` in Vercel.
3. Errors from browser and server components are captured via `instrumentation.ts`.

---

## 8. Deploy (routine release)

```bash
# 1. Merge to main via PR (CI must pass: pytest + Playwright)
git checkout main && git pull

# 2. Tag optional
git tag -a v1.2.0 -m "Release 1.2.0" && git push origin v1.2.0

# 3. Auto-deploy
#    - Render/Railway: auto on push to main (if configured)
#    - Vercel: auto on push to main

# 4. Smoke test
curl -sf https://api.novaro.in/health
curl -sf https://api.novaro.in/health/jobs
# Manual: login, dashboard, one CRM action
```

---

## 9. Rollback

### Backend (Render)

1. Render dashboard → **novaro-api** → **Events**.
2. Select previous successful deploy → **Rollback to this version**.
3. Verify `/health` and `/health/jobs`.

### Backend (Railway)

1. Railway → Deployments → select previous deployment → **Redeploy**.

### Frontend (Vercel)

1. Vercel → Deployments → previous production deployment → **Promote to Production**.

### Database rollback

Atlas does **not** auto-rollback with app deploys. Options:

- **Point-in-time restore** (Atlas M10+): Cluster → Backup → Restore to new cluster, swap `MONGODB_URI`.
- **Manual revert**: restore from nightly export if you maintain one.

Always test rollback procedure in staging first.

---

## 10. Rotate secrets

| Secret | Steps |
|--------|-------|
| **JWT secrets** | Generate new via `gen_secrets.py` → update env → redeploy → **all users must re-login** |
| **ENCRYPTION_KEY** | Generate new Fernet key → redeploy → **re-connect all OAuth integrations** (old tokens unreadable) |
| **Provider API keys** | Rotate in provider dashboard → update env → redeploy (no downtime if done before revoking old key) |
| **Webhook secrets** | Update env + provider webhook config together |
| **Atlas password** | Atlas → Database Access → Edit user → update `MONGODB_URI` → redeploy |

**JWT rotation (minimal downtime):**

1. Set new `JWT_SECRET` + `JWT_REFRESH_SECRET` in backend.
2. Redeploy backend.
3. Users with old refresh cookies get 401 → redirect to login (expected).

**Never rotate `ENCRYPTION_KEY` without planning OAuth re-auth** — stored Meta/Google tokens become undecryptable.

---

## 11. Backup and restore

### Atlas automated backups

1. Enable **Cloud Backup** on M10+ cluster.
2. Retention: 7–30 days per compliance needs.
3. Test restore quarterly to a **staging** cluster.

### Manual export (optional)

```bash
mongodump --uri="$MONGODB_URI" --out=./backup-$(date +%Y%m%d)
```

Store encrypted off-site (S3 with SSE, not in git).

### Restore

```bash
mongorestore --uri="$STAGING_MONGODB_URI" --drop ./backup-20250615/novaro
```

For production restore, prefer Atlas PITR to avoid human error.

---

## 12. Incident response

| Symptom | Check | Action |
|---------|-------|--------|
| 502/503 from API | Render/Railway logs, `/health` | Restart service; check Atlas connectivity |
| `db: error` in `/health` | Atlas status, IP allowlist, credentials | Fix `MONGODB_URI` or network access |
| Login loops | `COOKIE_SECURE`, CORS, `FRONTEND_ORIGIN` | Ensure frontend/backend HTTPS origins match |
| Duplicate emails/jobs | Multiple replicas with scheduler | Set `SCHEDULER_ENABLED=false` on all but one |
| OAuth failures | Sentry, `ENCRYPTION_KEY`, redirect URIs | Re-auth integrations; verify `API_BASE_URL` |
| Rate limit complaints | `RATE_LIMIT_*` env | Adjust limits or identify abusive IP |

**Escalation:** Check Sentry for stack traces → Render/Railway logs → Atlas metrics.

---

## 13. Environment reference

| File | Use |
|------|-----|
| `backend/.env.example` | Local development template |
| `backend/.env.production.example` | Production env checklist |
| `frontend/.env.production.example` | Vercel env checklist |
| `SECRETS.md` | OAuth + webhook URL checklist (local, git-ignored) |
| `render.yaml` | Render Blueprint |
| `railway.toml` | Railway deploy hints |
| `frontend/vercel.json` | Vercel headers + region |

---

*Last updated: Phase 6 production hardening.*
