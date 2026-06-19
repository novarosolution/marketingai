"""Agency subscription and usage billing."""

from __future__ import annotations

from datetime import timedelta

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.billing import ClientUsageRow, PlanLimits, SubscriptionRead
from app.models.common import utc_now
from app.services.sub_account_usage import compute_usage

PLAN_CATALOG: dict[str, dict] = {
    "starter": {
        "amountInr": 4999,
        "limits": PlanLimits(
            maxClients=5,
            maxWorkflows=10,
            maxFunnels=5,
            maxAiCallsMonthly=500,
            maxTeamMembers=3,
        ),
    },
    "growth": {
        "amountInr": 14999,
        "limits": PlanLimits(
            maxClients=15,
            maxWorkflows=50,
            maxFunnels=20,
            maxAiCallsMonthly=2500,
            maxTeamMembers=8,
        ),
    },
    "agency": {
        "amountInr": 39999,
        "limits": PlanLimits(
            maxClients=50,
            maxWorkflows=200,
            maxFunnels=100,
            maxAiCallsMonthly=10000,
            maxTeamMembers=25,
        ),
    },
    "enterprise": {
        "amountInr": 0,
        "limits": PlanLimits(
            maxClients=999,
            maxWorkflows=999,
            maxFunnels=999,
            maxAiCallsMonthly=99999,
            maxTeamMembers=999,
        ),
    },
}


async def get_or_create_subscription(
    db: AsyncIOMotorDatabase, team_id
) -> SubscriptionRead:
    doc = await db.billing_subscriptions.find_one({"teamId": team_id})
    now = utc_now()
    if doc is None:
        plan = "growth"
        catalog = PLAN_CATALOG[plan]
        doc = {
            "teamId": team_id,
            "plan": plan,
            "status": "active",
            "currentPeriodStart": now,
            "currentPeriodEnd": now + timedelta(days=30),
            "limits": catalog["limits"].model_dump(by_alias=True),
            "amountInr": catalog["amountInr"],
            "currency": "INR",
            "createdAt": now,
        }
        await db.billing_subscriptions.insert_one(doc)
    return SubscriptionRead.model_validate(doc)


async def compute_team_usage(
    db: AsyncIOMotorDatabase, team_id
) -> dict[str, int]:
    client_ids = await db.clients.distinct("_id", {"teamId": team_id})
    if not client_ids:
        return {"clients": 0, "workflows": 0, "funnels": 0, "aiCallsMonth": 0}

    workflows = await db.workflows.count_documents({"clientId": {"$in": client_ids}})
    funnels = await db.funnels.count_documents({"clientId": {"$in": client_ids}})
    month_start = utc_now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    ai_calls = await db.audit_logs.count_documents(
        {
            "clientId": {"$in": client_ids},
            "resource": "ai",
            "at": {"$gte": month_start},
        }
    )
    return {
        "clients": len(client_ids),
        "workflows": workflows,
        "funnels": funnels,
        "aiCallsMonth": ai_calls,
    }


async def compute_client_usage_rows(
    db: AsyncIOMotorDatabase, team_id
) -> list[ClientUsageRow]:
    rows: list[ClientUsageRow] = []
    cursor = db.clients.find({"teamId": team_id}).sort("name", 1)
    month_start = utc_now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    async for client in cursor:
        cid = client["_id"]
        workflows = await db.workflows.count_documents({"clientId": cid})
        funnels = await db.funnels.count_documents({"clientId": cid})
        ai_calls = await db.audit_logs.count_documents(
            {"clientId": cid, "resource": "ai", "at": {"$gte": month_start}}
        )
        integrations = await db.integrations.count_documents(
            {"clientId": cid, "status": "connected"}
        )
        rows.append(
            ClientUsageRow(
                clientId=str(cid),
                clientName=client.get("name", ""),
                workflows=workflows,
                funnels=funnels,
                aiCallsMonth=ai_calls,
                integrationsConnected=integrations,
            )
        )
    return rows


async def check_usage_limits(
    db: AsyncIOMotorDatabase,
    team_id,
    *,
    resource: str,
) -> None:
    from fastapi import HTTPException

    sub = await get_or_create_subscription(db, team_id)
    usage = await compute_team_usage(db, team_id)
    limits = sub.limits

    checks = {
        "clients": (usage["clients"], limits.max_clients, "clients"),
        "workflows": (usage["workflows"], limits.max_workflows, "workflows"),
        "funnels": (usage["funnels"], limits.max_funnels, "funnels"),
        "ai": (usage["aiCallsMonth"], limits.max_ai_calls_monthly, "AI calls"),
    }
    if resource not in checks:
        return
    current, maximum, label = checks[resource]
    if current >= maximum:
        raise HTTPException(
            status_code=403,
            detail=f"{label} limit reached ({maximum}). Upgrade your plan.",
        )
