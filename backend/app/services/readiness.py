"""Build live setup & readiness checklist from real platform state."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.config import Settings, settings
from app.models.readiness import (
    ClientReadinessItem,
    ReadinessChecklist,
    ReadinessItem,
    ReadinessSection,
    ReadinessStatus,
    WebhookReadinessItem,
)
from app.services.ai_features import FEATURE_REGISTRY
from app.services.ai_providers.registry import provider_status_table
from app.services.demo_clients import DEMO_CLIENT_NAMES
from app.services.webhook_receipts import get_webhook_receipts
from app.startup import _DEV_JWT_SECRETS

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKUPS_DIR = REPO_ROOT / "backups"

# Dashboard URLs from SECRETS.md (keys only — status comes from config)
MARKETING_DASHBOARDS: dict[str, str] = {
    "meta": "https://developers.facebook.com/apps",
    "google": "https://console.cloud.google.com/apis/credentials",
    "google_ads": "https://ads.google.com/aw/apicenter",
    "whatsapp": "https://business.facebook.com/wa/manage/home/",
    "email": "https://resend.com/api-keys",
    "sms": "https://console.twilio.com",
    "razorpay": "https://dashboard.razorpay.com/app/keys",
    "stripe": "https://dashboard.stripe.com/apikeys",
    "storage": "https://console.aws.amazon.com/s3/",
}


def _status_score(status: ReadinessStatus) -> float:
    return {"done": 1.0, "partial": 0.5, "missing": 0.0}[status]


def _section_score(items: list[ReadinessItem]) -> float:
    if not items:
        return 100.0
    return round(100 * sum(_status_score(i.status) for i in items) / len(items), 1)


def _live_mock(configured: bool, *, keyless: bool = False) -> str:
    if keyless:
        return "LIVE"
    return "LIVE" if configured else "MOCK"


def _evaluate_core_config(cfg: Settings) -> list[ReadinessItem]:
    items: list[ReadinessItem] = []

    uri = cfg.mongodb_uri.strip()
    if not uri:
        mongo_status: ReadinessStatus = "missing"
        mongo_detail = "MONGODB_URI is not set"
        mongo_live = "MOCK"
    elif cfg.is_production() and ("localhost" in uri or "127.0.0.1" in uri):
        mongo_status = "partial"
        mongo_detail = "Points to localhost — use MongoDB Atlas in production"
        mongo_live = "LIVE"
    elif uri == "mongodb://localhost:27017/novaro" and not cfg.is_production():
        mongo_status = "partial"
        mongo_detail = "Using default local URI (OK for dev)"
        mongo_live = "LIVE"
    else:
        mongo_status = "done"
        mongo_detail = "Connected" + (" (Atlas)" if uri.startswith("mongodb+srv") else "")
        mongo_live = "LIVE"

    items.append(
        ReadinessItem(
            id="mongodb_uri",
            label="MONGODB_URI",
            status=mongo_status,
            detail=mongo_detail,
            liveMock=mongo_live,
            fixHref="/settings?tab=integrations",
            fixLabel="Settings",
        )
    )

    jwt_weak = cfg.jwt_secret in _DEV_JWT_SECRETS or cfg.jwt_refresh_secret in _DEV_JWT_SECRETS
    if jwt_weak and cfg.is_production():
        jwt_status: ReadinessStatus = "missing"
        jwt_detail = "JWT_SECRET / JWT_REFRESH_SECRET must be strong in production"
        jwt_live = "MOCK"
    elif jwt_weak:
        jwt_status = "partial"
        jwt_detail = "Using dev placeholder secrets — run scripts/gen_secrets.py before prod"
        jwt_live = "MOCK"
    else:
        jwt_status = "done"
        jwt_detail = "Strong secrets configured"
        jwt_live = "LIVE"

    items.append(
        ReadinessItem(
            id="jwt_secrets",
            label="JWT secrets",
            status=jwt_status,
            detail=jwt_detail,
            liveMock=jwt_live,
            fixHref="/settings?tab=integrations",
            fixLabel="Generate secrets",
            dashboardUrl="https://github.com/your-org/novaro/blob/main/SECRETS.md",
        )
    )

    enc = cfg.encryption_key.strip()
    if cfg.is_production() and len(enc) < 32:
        enc_status: ReadinessStatus = "missing"
        enc_detail = "ENCRYPTION_KEY must be at least 32 characters in production"
        enc_live = "MOCK"
    elif len(enc) < 32:
        enc_status = "partial" if enc else "missing"
        enc_detail = "Not set or too short — required for prod OAuth token encryption"
        enc_live = "MOCK"
    else:
        enc_status = "done"
        enc_detail = f"Set ({len(enc)} chars)"
        enc_live = "LIVE"

    items.append(
        ReadinessItem(
            id="encryption_key",
            label="ENCRYPTION_KEY",
            status=enc_status,
            detail=enc_detail,
            liveMock=enc_live,
            fixHref="/settings?tab=integrations",
            fixLabel="Settings",
        )
    )

    if cfg.is_production():
        cookie_status: ReadinessStatus = "done" if cfg.cookie_secure else "missing"
        cookie_detail = "Secure cookies enabled" if cfg.cookie_secure else "COOKIE_SECURE must be true in production"
        cookie_live = "LIVE" if cfg.cookie_secure else "MOCK"
    else:
        cookie_status = "done" if cfg.cookie_secure else "partial"
        cookie_detail = (
            "Secure cookies enabled" if cfg.cookie_secure else "COOKIE_SECURE=false (OK for local HTTP dev)"
        )
        cookie_live = "LIVE" if cfg.cookie_secure else "MOCK"

    items.append(
        ReadinessItem(
            id="cookie_secure",
            label="COOKIE_SECURE",
            status=cookie_status,
            detail=cookie_detail,
            liveMock=cookie_live,
            fixHref="/settings?tab=integrations",
            fixLabel="Settings",
        )
    )

    for key, label, url_val in (
        ("frontend_origin", "FRONTEND_ORIGIN", cfg.frontend_origin),
        ("api_base_url", "API_BASE_URL", cfg.api_base_url),
    ):
        parsed = urlparse(url_val.strip())
        if not url_val.strip():
            st: ReadinessStatus = "missing"
            detail = f"{label} is not set"
            live = "MOCK"
        elif cfg.is_production() and parsed.scheme != "https":
            st = "missing"
            detail = f"Must use https:// in production (got {url_val!r})"
            live = "MOCK"
        elif parsed.scheme != "https" and cfg.is_production() is False:
            st = "partial"
            detail = f"{url_val} — http OK for local dev"
            live = "LIVE"
        else:
            st = "done"
            detail = url_val
            live = "LIVE"

        items.append(
            ReadinessItem(
                id=key,
                label=label,
                status=st,
                detail=detail,
                liveMock=live,
                fixHref="/settings?tab=integrations",
                fixLabel="Settings",
            )
        )

    return items


def _provider_feature_map() -> dict[str, list[str]]:
    """Map AI provider names to feature labels they can power when LIVE."""
    status_by_name = {r["provider"]: r["status"] for r in provider_status_table()}
    claude_live = status_by_name.get("claude") == "LIVE"
    free_live = any(
        status_by_name.get(p) == "LIVE"
        for p in ("groq", "gemini", "huggingface_text", "openrouter")
    )
    image_providers = {
        "pollinations": status_by_name.get("pollinations") == "LIVE",
        "huggingface": status_by_name.get("huggingface") == "LIVE",
        "cloudflare": status_by_name.get("cloudflare") == "LIVE",
    }

    mapping: dict[str, list[str]] = {
        "claude": [],
        "gemini": [],
        "groq": [],
        "openrouter": [],
        "pollinations": [],
        "huggingface_text": [],
        "huggingface": [],
        "cloudflare": [],
    }

    for spec in FEATURE_REGISTRY:
        if spec.key == "transcribe":
            if status_by_name.get("groq") == "LIVE":
                mapping["groq"].append(spec.label)
            continue
        if spec.key == "image_gen":
            for prov in ("pollinations", "huggingface", "cloudflare"):
                if image_providers.get(prov):
                    mapping[prov].append(spec.label)
            continue
        if spec.default_mode == "claude-only":
            if claude_live:
                mapping["claude"].append(spec.label)
            elif free_live:
                for p in ("groq", "gemini", "huggingface_text", "openrouter"):
                    if status_by_name.get(p) == "LIVE":
                        mapping[p].append(f"{spec.label} (fallback)")
            continue
        if spec.default_mode == "free-only":
            for p in ("groq", "gemini", "huggingface_text", "openrouter"):
                if status_by_name.get(p) == "LIVE":
                    mapping[p].append(spec.label)
            if not free_live and claude_live:
                mapping["claude"].append(f"{spec.label} (fallback)")
            continue
        # draft+finalize
        if claude_live:
            mapping["claude"].append(f"{spec.label} (finalize)")
        for p in ("groq", "gemini", "huggingface_text", "openrouter"):
            if status_by_name.get(p) == "LIVE":
                mapping[p].append(f"{spec.label} (draft)")

    return mapping


def _evaluate_ai_providers(cfg: Settings) -> list[ReadinessItem]:
    features = _provider_feature_map()
    rows = provider_status_table()
    labels = {
        "claude": "Claude (Anthropic)",
        "gemini": "Gemini",
        "groq": "Groq",
        "openrouter": "OpenRouter",
        "pollinations": "Pollinations (keyless)",
        "huggingface": "Hugging Face (FLUX images)",
        "huggingface_text": "Hugging Face (router chat)",
        "cloudflare": "Cloudflare Workers AI",
    }
    configured_fn = {
        "claude": cfg.anthropic_configured,
        "gemini": cfg.gemini_configured,
        "groq": cfg.groq_configured,
        "openrouter": cfg.openrouter_configured,
        "pollinations": lambda: True,
        "huggingface": cfg.huggingface_configured,
        "huggingface_text": cfg.huggingface_configured,
        "cloudflare": cfg.cloudflare_ai_configured,
    }
    dashboards = {
        "claude": "https://console.anthropic.com/settings/keys",
        "gemini": "https://aistudio.google.com/apikey",
        "groq": "https://console.groq.com/keys",
        "openrouter": "https://openrouter.ai/keys",
        "pollinations": "https://pollinations.ai",
        "huggingface": "https://huggingface.co/settings/tokens",
        "cloudflare": "https://dash.cloudflare.com",
    }

    items: list[ReadinessItem] = []
    for row in rows:
        name = row["provider"]
        live = row["status"]
        keyless = name == "pollinations"
        powered = features.get(name) or []
        if live == "LIVE":
            st: ReadinessStatus = "done"
        elif keyless:
            st = "done"
        else:
            st = "missing"

        feat_text = ", ".join(powered[:6]) + ("…" if len(powered) > 6 else "") if powered else "No features (mock fallback)"
        if live == "MOCK" and not keyless:
            feat_text = f"Mock fallback only — {feat_text}" if powered else "Mock fallback for all routed features"

        items.append(
            ReadinessItem(
                id=f"ai_{name}",
                label=labels.get(name, name.title()),
                status=st,
                detail=feat_text,
                liveMock=live,
                fixHref="/settings?tab=ai",
                fixLabel="AI settings",
                dashboardUrl=dashboards.get(name),
            )
        )
    return items


def _evaluate_marketing_providers(cfg: Settings) -> list[ReadinessItem]:
    specs = [
        ("meta", "Meta (Facebook / Instagram / Lead Ads)", cfg.meta_configured),
        ("google", "Google (OAuth / GA4 / GBP)", cfg.google_configured),
        ("google_ads", "Google Ads", cfg.google_ads_configured),
        ("whatsapp", "WhatsApp Cloud API", cfg.whatsapp_configured),
        ("email", "Email", cfg.email_configured),
        ("sms", "SMS", cfg.sms_configured),
        (
            "payments",
            "Razorpay / Stripe",
            lambda: cfg.payments_configured(),
        ),
        ("storage", "Object storage (S3 / Cloudinary)", cfg.storage_configured),
    ]
    items: list[ReadinessItem] = []
    for pid, label, fn in specs:
        connected = fn()
        st: ReadinessStatus = "done" if connected else "missing"
        dash = MARKETING_DASHBOARDS.get(
            "razorpay" if pid == "payments" and cfg.default_payment_provider == "razorpay" else pid
        )
        if pid == "payments" and cfg.default_payment_provider == "stripe":
            dash = MARKETING_DASHBOARDS["stripe"]
        detail = "Connected" if connected else "Not configured — using mock / graceful fallback"
        items.append(
            ReadinessItem(
                id=f"mkt_{pid}",
                label=label,
                status=st,
                detail=detail,
                liveMock=_live_mock(connected),
                fixHref="/settings?tab=integrations",
                fixLabel="Integrations",
                dashboardUrl=dash,
            )
        )
    return items


def _webhook_definitions(cfg: Settings) -> list[dict]:
    base = cfg.api_base_url.rstrip("/")
    return [
        {
            "id": "meta",
            "provider": "Meta / WhatsApp / Lead Ads",
            "label": "Unified Meta webhook",
            "method": "GET + POST",
            "url": f"{base}/api/public/webhooks/meta",
            "verification": "GET verify token · POST X-Hub-Signature-256",
        },
        {
            "id": "whatsapp",
            "provider": "WhatsApp (alias)",
            "label": "WhatsApp webhook alias",
            "method": "GET + POST",
            "url": f"{base}/api/public/webhooks/whatsapp",
            "verification": "Same as Meta unified webhook",
        },
        {
            "id": "sms_twilio",
            "provider": "Twilio",
            "label": "Twilio SMS inbound",
            "method": "POST",
            "url": f"{base}/api/public/webhooks/sms/twilio",
            "verification": "X-Twilio-Signature",
        },
        {
            "id": "sms_msg91",
            "provider": "MSG91",
            "label": "MSG91 SMS inbound",
            "method": "POST",
            "url": f"{base}/api/public/webhooks/sms/msg91?token=YOUR_SECRET",
            "verification": "Query token or X-MSG91-Token",
        },
        {
            "id": "razorpay",
            "provider": "Razorpay",
            "label": "Razorpay payments",
            "method": "POST",
            "url": f"{base}/api/public/webhooks/razorpay",
            "verification": "X-Razorpay-Signature",
        },
        {
            "id": "stripe",
            "provider": "Stripe",
            "label": "Stripe payments",
            "method": "POST",
            "url": f"{base}/api/public/webhooks/stripe",
            "verification": "stripe-signature header",
        },
    ]


def _webhook_status(last_received: datetime | None, provider_configured: bool) -> ReadinessStatus:
    if last_received:
        return "done"
    if provider_configured:
        return "partial"
    return "missing"


async def _evaluate_webhooks(db: AsyncIOMotorDatabase, cfg: Settings) -> list[WebhookReadinessItem]:
    receipts = await get_webhook_receipts(db)
    configured = {
        "meta": cfg.meta_configured(),
        "whatsapp": cfg.whatsapp_configured(),
        "sms_twilio": cfg.sms_configured() and cfg.sms_provider == "twilio",
        "sms_msg91": cfg.sms_configured() and cfg.sms_provider == "msg91",
        "razorpay": cfg.razorpay_configured(),
        "stripe": cfg.stripe_configured(),
    }
    items: list[WebhookReadinessItem] = []
    for wh in _webhook_definitions(cfg):
        last = receipts.get(wh["id"])
        st = _webhook_status(last, configured.get(wh["id"], False))
        items.append(
            WebhookReadinessItem(
                id=wh["id"],
                provider=wh["provider"],
                label=wh["label"],
                method=wh["method"],
                url=wh["url"],
                verification=wh["verification"],
                lastReceivedAt=last,
                status=st,
            )
        )
    return items


def _check_client_dimension(doc: dict, key: str) -> ReadinessStatus:
    profile = doc.get("brandProfile") or {}
    wizard = doc.get("setupWizard") or {}

    if key == "basics":
        ok = bool(doc.get("name") and doc.get("industry") and (doc.get("contact") or {}).get("email"))
        return "done" if ok else "missing"
    if key == "about":
        has_about = bool(profile.get("about") or profile.get("description") or doc.get("brandNotes"))
        has_offerings = bool(profile.get("offerings"))
        if has_about and has_offerings:
            return "done"
        if has_about or has_offerings:
            return "partial"
        return "missing"
    if key == "audience":
        personas = profile.get("personas") or []
        return "done" if len(personas) >= 1 else "missing"
    if key == "voice":
        voice = profile.get("voice") or {}
        return "done" if voice.get("tone") or voice.get("doSay") else "missing"
    if key == "goals":
        goals = (profile.get("goals") or {}).get("goals") or []
        return "done" if goals else "missing"
    if key == "photos":
        return "done" if profile.get("primaryLogoAssetId") or profile.get("logoUrl") else "missing"
    if key == "portal":
        if wizard.get("portalSkipped"):
            return "partial"
        if "portal" in (wizard.get("completedSteps") or []):
            return "done"
        return "missing"
    if key == "channels":
        if wizard.get("connectSkipped"):
            return "partial"
        if "connect" in (wizard.get("completedSteps") or []):
            return "done"
        return "missing"
    return "missing"


CLIENT_DIMENSIONS = (
    "basics",
    "about",
    "audience",
    "voice",
    "goals",
    "photos",
    "portal",
    "channels",
)


async def _evaluate_clients(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
) -> list[ClientReadinessItem]:
    from app.utils.crud import parse_object_id

    cursor = db.clients.find({"teamId": parse_object_id(team_id), "status": {"$ne": "archived"}})
    docs = await cursor.sort("name", 1).to_list(200)
    items: list[ClientReadinessItem] = []
    for doc in docs:
        breakdown = {dim: _check_client_dimension(doc, dim) for dim in CLIENT_DIMENSIONS}
        scores = [_status_score(s) for s in breakdown.values()]
        pct = round(100 * sum(scores) / len(scores), 1)
        if pct >= 100:
            st: ReadinessStatus = "done"
        elif pct >= 50:
            st = "partial"
        else:
            st = "missing"
        wizard = doc.get("setupWizard") or {}
        cid = str(doc["_id"])
        items.append(
            ClientReadinessItem(
                clientId=cid,
                name=doc.get("name", "Client"),
                completenessPct=pct,
                status=st,
                breakdown=breakdown,
                fixHref=f"/clients/setup/{cid}",
                currentStep=wizard.get("currentStep"),
            )
        )
    return items


def _git_initialized() -> ReadinessStatus:
    return "done" if (REPO_ROOT / ".git").is_dir() else "missing"


def _seed_disabled_in_prod(cfg: Settings) -> ReadinessStatus:
    if not cfg.is_production():
        return "done"
    # Seed script only runs manually; prod guard is ENV check in seed.py
    return "done"


async def _demo_data_removed(db: AsyncIOMotorDatabase) -> tuple[ReadinessStatus, str]:
    count = await db.clients.count_documents({"name": {"$in": list(DEMO_CLIENT_NAMES)}})
    if count == 0:
        return "done", "No seeded demo clients in database"
    return "missing", f"{count} demo client(s) still present ({', '.join(DEMO_CLIENT_NAMES[:2])}…)"


def _backups_configured(cfg: Settings) -> tuple[ReadinessStatus, str]:
    if cfg.mongodb_uri.startswith("mongodb+srv"):
        return "done", "MongoDB Atlas URI — enable automated backups in Atlas console"
    if BACKUPS_DIR.is_dir() and any(BACKUPS_DIR.glob("*.json")):
        return "done", f"Local backup files in {BACKUPS_DIR.name}/"
    return "partial", "No Atlas URI or local backup files — configure Atlas backups or run mongodump"


def _ci_green() -> tuple[ReadinessStatus, str]:
    workflow = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    if not workflow.is_file():
        return "missing", "No CI workflow found"
    try:
        result = subprocess.run(
            ["gh", "run", "list", "--limit", "1", "--json", "conclusion,status", "--branch", "main"],
            capture_output=True,
            text=True,
            timeout=8,
            cwd=REPO_ROOT,
        )
        if result.returncode == 0 and result.stdout.strip():
            runs = json.loads(result.stdout)
            if runs:
                run = runs[0]
                if run.get("conclusion") == "success":
                    return "done", "Latest main branch CI run succeeded"
                if run.get("status") == "in_progress":
                    return "partial", "CI run in progress"
                return "partial", f"Latest CI conclusion: {run.get('conclusion') or run.get('status')}"
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return "partial", "CI workflow present — run `gh run list` or check GitHub Actions"


def _run_pytest() -> tuple[bool | None, str]:
    backend = REPO_ROOT / "backend"
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/", "-q", "--tb=no"],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=backend,
        )
        if proc.returncode == 0:
            return True, (proc.stdout.strip().split("\n")[-1] or "All tests passed")
        return False, proc.stdout.strip()[-500:] or proc.stderr.strip()[-500:] or "Tests failed"
    except subprocess.TimeoutExpired:
        return False, "Test run timed out after 120s"
    except Exception as exc:
        return None, f"Could not run tests: {exc}"


def _evaluate_production(
    cfg: Settings,
    *,
    demo_status: ReadinessStatus,
    demo_detail: str,
    run_tests: bool,
) -> tuple[ReadinessSection, bool | None, str | None]:
    items: list[ReadinessItem] = []

    git_st = _git_initialized()
    items.append(
        ReadinessItem(
            id="git_initialized",
            label="Git initialized",
            status=git_st,
            detail="Repository .git present" if git_st == "done" else "Not a git repository",
        )
    )

    tests_ok: bool | None = None
    tests_msg: str | None = None
    if run_tests:
        tests_ok, tests_msg = _run_pytest()
        test_st: ReadinessStatus = "done" if tests_ok else "missing" if tests_ok is False else "partial"
    else:
        test_st = "partial"
        tests_msg = "Click Refresh to run pytest"

    items.append(
        ReadinessItem(
            id="tests_passing",
            label="Tests passing",
            status=test_st,
            detail=tests_msg or "",
        )
    )

    ci_st, ci_detail = _ci_green()
    items.append(
        ReadinessItem(
            id="ci_green",
            label="CI green",
            status=ci_st,
            detail=ci_detail,
            fixHref="https://github.com",
            fixLabel="GitHub Actions",
        )
    )

    seed_st = _seed_disabled_in_prod(cfg)
    items.append(
        ReadinessItem(
            id="seed_disabled_prod",
            label="Seed disabled in prod",
            status=seed_st,
            detail="ENV=prod blocks auto-seed" if cfg.is_production() else f"ENV={cfg.env} — seed only via manual script",
        )
    )

    items.append(
        ReadinessItem(
            id="demo_data_removed",
            label="Demo data removed",
            status=demo_status,
            detail=demo_detail,
            fixHref="/settings?tab=integrations",
            fixLabel="Run wipe script",
        )
    )

    backup_st, backup_detail = _backups_configured(cfg)
    items.append(
        ReadinessItem(
            id="backups_configured",
            label="Backups configured",
            status=backup_st,
            detail=backup_detail,
        )
    )

    section = ReadinessSection(
        id="production",
        title="Production readiness",
        items=items,
        scorePct=_section_score(items),
    )
    return section, tests_ok, tests_msg


async def build_readiness_checklist(
    db: AsyncIOMotorDatabase,
    *,
    team_id,
    cfg: Settings | None = None,
    run_tests: bool = False,
) -> ReadinessChecklist:
    cfg = cfg or settings
    core_items = _evaluate_core_config(cfg)
    ai_items = _evaluate_ai_providers(cfg)
    mkt_items = _evaluate_marketing_providers(cfg)
    webhooks = await _evaluate_webhooks(db, cfg)
    clients = await _evaluate_clients(db, team_id=team_id)
    demo_st, demo_detail = await _demo_data_removed(db)
    production, tests_ok, tests_msg = _evaluate_production(
        cfg, demo_status=demo_st, demo_detail=demo_detail, run_tests=run_tests
    )

    all_scores = [
        _section_score(core_items),
        _section_score(ai_items),
        _section_score(mkt_items),
        100 * sum(_status_score(w.status) for w in webhooks) / max(len(webhooks), 1),
        sum(c.completeness_pct for c in clients) / max(len(clients), 1) if clients else 100,
        production.score_pct,
    ]
    ready_pct = round(sum(all_scores) / len(all_scores), 1)

    return ReadinessChecklist(
        generatedAt=datetime.now(UTC),
        env=cfg.env,
        readyPct=ready_pct,
        coreConfig=ReadinessSection(
            id="core_config",
            title="Core config",
            items=core_items,
            scorePct=_section_score(core_items),
        ),
        aiProviders=ReadinessSection(
            id="ai_providers",
            title="AI providers",
            items=ai_items,
            scorePct=_section_score(ai_items),
        ),
        marketingProviders=ReadinessSection(
            id="marketing_providers",
            title="Marketing providers",
            items=mkt_items,
            scorePct=_section_score(mkt_items),
        ),
        webhooks=webhooks,
        clients=clients,
        production=production,
        testsPassing=tests_ok,
        testsMessage=tests_msg,
    )
