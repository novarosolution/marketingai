from contextlib import asynccontextmanager
import logging
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db import close_db, connect_db, get_client, ping_db
from app.startup import log_integration_status
from app.routers import (
    activities,
    ai,
    analytics,
    auth,
    campaigns,
    client_setup_wizard,
    clients,
    contacts,
    contact_fields,
    content,
    conversations,
    deals,
    forms,
    funnels,
    insights,
    integrations,
    landing_pages,
    lead_scoring,
    metrics,
    messages,
    pipelines,
    public,
    reports,
    search,
    segments,
    email_templates,
    email_campaigns,
    workflows,
    strategies,
)
from app.routers import social_accounts, social_posts, social_inbox, assets, brand_kits, seo, ads, dashboards, reviews, appointments, availability, invoices, estimates, portal, portal_auth, portal_team, sub_accounts, tasks, notifications, comments, approvals, team_feed, ai_assistant, ai_proposals, growth_opportunities, readiness, settings as settings_router, billing, audit_logs, studio, ai_compare, brain, ai_prompts, predictions, ai_guardrails, strategist, memory, personal_chat, command_center, push
from app.middleware.rate_limit import RateLimitMiddleware
from app.services.sync import sync_all
from app.services.ad_sync import sync_all_ads
from app.services.ad_pacing import create_pacing_insights
from app.services.scheduled_reports import run_scheduled_reports_worker
from app.services.review_sync import sync_all_reviews
from app.services.appointment_reminders import run_appointment_reminders
from app.services.invoice_helpers import mark_overdue_invoices
from app.services.workflow_engine import run_workflow_worker
from app.services.social_publish import run_social_worker
from app.services.ai_briefing import run_daily_briefings_for_all_clients
from app.services.opportunity_engine import run_weekly_opportunity_scans
from app.services.seo_rank_tracker import run_seo_rank_job

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()


async def _scheduled_sync() -> None:
    try:
        db = get_client().get_default_database()
        result = await sync_all(db)
        logger.info("Scheduled metrics sync: %s", result)
    except Exception:
        logger.exception("Scheduled metrics sync failed")


async def _scheduled_workflows() -> None:
    try:
        db = get_client().get_default_database()
        result = await run_workflow_worker(db)
        if result["resumed"] or result["scheduled"]:
            logger.info("Workflow worker: %s", result)
    except Exception:
        logger.exception("Workflow worker failed")


async def _scheduled_social() -> None:
    try:
        db = get_client().get_default_database()
        result = await run_social_worker(db)
        if result["published"]:
            logger.info("Social publish worker: %s", result)
    except Exception:
        logger.exception("Social worker failed")


async def _scheduled_ads() -> None:
    try:
        db = get_client().get_default_database()
        sync_result = await sync_all_ads(db)
        pacing_created = 0
        for cid in await db.clients.distinct("_id"):
            pacing_created += await create_pacing_insights(db, str(cid))
        logger.info("Ad sync: %s, pacing insights: %s", sync_result, pacing_created)
    except Exception:
        logger.exception("Scheduled ad sync failed")


async def _scheduled_appointments() -> None:
    try:
        db = get_client().get_default_database()
        result = await run_appointment_reminders(db)
        if result["sent"]:
            logger.info("Appointment reminders: %s", result)
    except Exception:
        logger.exception("Appointment reminders failed")


async def _scheduled_reviews() -> None:
    try:
        db = get_client().get_default_database()
        result = await sync_all_reviews(db)
        if result["reviewsUpserted"]:
            logger.info("Review sync: %s", result)
    except Exception:
        logger.exception("Review sync failed")


async def _scheduled_reports() -> None:
    try:
        db = get_client().get_default_database()
        result = await run_scheduled_reports_worker(db)
        if result["due"]:
            logger.info("Scheduled reports: %s", result)
    except Exception:
        logger.exception("Scheduled reports worker failed")


async def _scheduled_invoices() -> None:
    try:
        db = get_client().get_default_database()
        count = await mark_overdue_invoices(db)
        if count:
            logger.info("Marked %s invoices overdue", count)
    except Exception:
        logger.exception("Invoice overdue job failed")


async def _scheduled_opportunity_scans() -> None:
    try:
        db = get_client().get_default_database()
        result = await run_weekly_opportunity_scans(db)
        if result.get("scanned"):
            logger.info("Weekly opportunity scans: %s", result)
    except Exception:
        logger.exception("Weekly opportunity scan job failed")


async def _scheduled_briefings() -> None:
    try:
        db = get_client().get_default_database()
        result = await run_daily_briefings_for_all_clients(db)
        from app.services.command_center.briefing import run_agency_briefings_for_team

        agency = await run_agency_briefings_for_team(db)
        result = {**result, **agency}
        if result.get("generated") or result.get("agencyBriefings"):
            logger.info("Daily AI briefings: %s", result)
    except Exception:
        logger.exception("Daily briefing job failed")


async def _scheduled_seo() -> None:
    try:
        db = get_client().get_default_database()
        result = await run_seo_rank_job(db)
        if result["keywordsUpdated"]:
            logger.info("SEO rank job: %s", result)
    except Exception:
        logger.exception("SEO rank job failed")


async def _scheduled_prompt_auto_improve() -> None:
    try:
        db = get_client().get_default_database()
        from app.services.ai_prompts import run_auto_improve_job

        results = await run_auto_improve_job(db)
        if results:
            logger.info("Prompt auto-improve: %d proposals created", len(results))
    except Exception:
        logger.exception("Prompt auto-improve job failed")


def _register_scheduler_jobs() -> None:
    tz = ZoneInfo(settings.scheduler_timezone)
    scheduler.add_job(_scheduled_sync, "interval", minutes=30, id="metrics_sync")
    scheduler.add_job(_scheduled_workflows, "interval", minutes=1, id="workflow_worker")
    scheduler.add_job(_scheduled_social, "interval", minutes=1, id="social_worker")
    scheduler.add_job(_scheduled_ads, "interval", hours=6, id="ads_sync")
    scheduler.add_job(_scheduled_reports, "interval", hours=1, id="scheduled_reports")
    scheduler.add_job(_scheduled_appointments, "interval", minutes=15, id="appointment_reminders")
    scheduler.add_job(_scheduled_invoices, "interval", hours=6, id="invoice_overdue")
    scheduler.add_job(_scheduled_reviews, "interval", hours=6, id="review_sync")
    scheduler.add_job(_scheduled_seo, "interval", hours=24, id="seo_rank_job")
    scheduler.add_job(
        _scheduled_briefings,
        "cron",
        hour=7,
        minute=0,
        id="daily_briefings",
        timezone=tz,
    )
    scheduler.add_job(
        _scheduled_opportunity_scans,
        "cron",
        day_of_week="mon",
        hour=8,
        minute=0,
        id="weekly_opportunity_scans",
        timezone=tz,
    )
    scheduler.add_job(
        _scheduled_prompt_auto_improve,
        "cron",
        hour=3,
        minute=30,
        id="prompt_auto_improve",
        timezone=tz,
    )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    log_integration_status()
    await connect_db()
    if settings.scheduler_enabled:
        _register_scheduler_jobs()
        scheduler.start()
        logger.info(
            "Scheduler started (%d jobs, tz=%s)",
            len(scheduler.get_jobs()),
            settings.scheduler_timezone,
        )
    else:
        logger.info("Scheduler disabled (SCHEDULER_ENABLED=false)")
    yield
    if settings.scheduler_enabled:
        scheduler.shutdown(wait=False)
    await close_db()


app = FastAPI(
    title="Novaro AI — Marketing Command Center API",
    description="Backend API for Novaro AI marketing agency platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Api-Key"],
)
app.add_middleware(
    RateLimitMiddleware,
    default_limit=settings.rate_limit_per_minute,
    auth_limit=settings.auth_rate_limit_per_minute,
)

for router in (
    auth,
    clients,
    client_setup_wizard,
    campaigns,
    content,
    metrics,
    strategies,
    insights,
    conversations,
    contacts,
    contact_fields,
    activities,
    deals,
    pipelines,
    forms,
    funnels,
    landing_pages,
    public,
    segments,
    email_templates,
    email_campaigns,
    messages,
    workflows,
    social_accounts,
    social_posts,
    social_inbox,
    assets,
    brand_kits,
    seo,
    ads,
    dashboards,
    reviews,
    appointments,
    availability,
    invoices,
    estimates,
    portal_auth,
    portal,
    portal_team,
    sub_accounts,
    tasks,
    notifications,
    comments,
    approvals,
    team_feed,
    lead_scoring,
    ai,
    ai_assistant,
    ai_proposals,
    growth_opportunities,
    readiness,
    settings_router,
    billing,
    audit_logs,
    studio,
    ai_compare,
    brain,
    ai_prompts,
    predictions,
    ai_guardrails,
    strategist,
    memory,
    personal_chat,
    command_center,
    push,
    integrations,
    analytics,
    reports,
    search,
):
    app.include_router(router.router, prefix="/api")


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    db_ok = await ping_db()
    status = "ok" if db_ok else "degraded"
    return {"status": status, "db": "ok" if db_ok else "error", "env": settings.env}


@app.get("/health/integrations", tags=["system"])
async def health_integrations() -> dict[str, str]:
    """LIVE vs MOCK status for each external integration."""
    return settings.integration_status()


@app.get("/health/jobs", tags=["system"])
async def health_jobs() -> dict:
    """Confirm scheduled jobs are registered (scheduler leader only)."""
    jobs = [
        {"id": job.id, "next_run": job.next_run_time.isoformat() if job.next_run_time else None}
        for job in scheduler.get_jobs()
    ]
    return {
        "scheduler_enabled": settings.scheduler_enabled,
        "scheduler_running": scheduler.running,
        "job_count": len(jobs),
        "jobs": jobs,
    }
