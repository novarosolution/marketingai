"""AI tool-use layer — RBAC, client access, drafts, audit."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from bson import ObjectId

from app.services.ai_tool_runner import invoke_tool
from app.services.ai_tool_registry import get_tool_definitions_for_user, role_allows
from app.services.ai_tools import ToolContext
from tests.fake_mongo import FakeDB


@pytest.fixture
def db():
    return FakeDB()


@pytest.fixture
def team_id():
    return ObjectId()


@pytest.fixture
def sub_id():
    return ObjectId()


@pytest.fixture
def client_id():
    return ObjectId()


@pytest.fixture
def member_user(team_id):
    return {"_id": ObjectId(), "teamId": team_id, "role": "member", "name": "Member"}


@pytest.fixture
def manager_user(team_id):
    return {"_id": ObjectId(), "teamId": team_id, "role": "manager", "name": "Manager"}


async def _seed_client(db, team_id, sub_id, client_id, name="Demo Client"):
    await db.sub_accounts.insert_one({"_id": sub_id, "teamId": team_id, "name": "Main"})
    await db.clients.insert_one(
        {"_id": client_id, "subAccountId": sub_id, "name": name, "status": "active"}
    )


@pytest.mark.asyncio
async def test_member_cannot_use_invoice_tool(db, member_user, team_id, sub_id, client_id):
    await _seed_client(db, team_id, sub_id, client_id)
    ctx = ToolContext(db=db, user=member_user, default_client_id=str(client_id))
    result = await invoke_tool(
        "propose_invoice",
        {
            "clientId": str(client_id),
            "amountInr": 5000,
            "description": "Retainer",
            "label": "Invoice draft",
        },
        ctx,
    )
    assert "permission" in result.lower()
    assert len(ctx.proposal_ids) == 0


@pytest.mark.asyncio
async def test_manager_invoice_creates_pending_proposal(db, manager_user, team_id, sub_id, client_id):
    await _seed_client(db, team_id, sub_id, client_id)
    ctx = ToolContext(db=db, user=manager_user, default_client_id=str(client_id))
    result = await invoke_tool(
        "propose_invoice",
        {
            "clientId": str(client_id),
            "amountInr": 12000,
            "description": "March retainer",
            "label": "AI invoice draft",
        },
        ctx,
    )
    import json

    data = json.loads(result)
    assert data["status"] == "pending"
    assert len(ctx.proposal_ids) == 1
    doc = await db.ai_proposals.find_one({"_id": ObjectId(ctx.proposal_ids[0])})
    assert doc["status"] == "pending"
    assert doc["action"]["risk"] == "draft"


@pytest.mark.asyncio
async def test_client_access_denied_for_other_team(db, member_user):
    other_client = ObjectId()
    await db.clients.insert_one({"_id": other_client, "subAccountId": ObjectId(), "name": "Other"})
    ctx = ToolContext(db=db, user=member_user)
    result = await invoke_tool(
        "list_crm_deals",
        {"clientId": str(other_client)},
        ctx,
    )
    import json

    assert "denied" in json.loads(result)["error"].lower()


@pytest.mark.asyncio
async def test_get_deals_at_risk_scores_overdue(db, member_user, team_id, sub_id, client_id):
    await _seed_client(db, team_id, sub_id, client_id)
    await db.deals.insert_one(
        {
            "clientId": client_id,
            "title": "Big Gym Contract",
            "value": 80000,
            "stage": "proposal",
            "probability": 30,
            "expectedClose": date.today() - timedelta(days=3),
            "status": "open",
        }
    )
    ctx = ToolContext(db=db, user=member_user, default_client_id=str(client_id))
    import json

    result = json.loads(
        await invoke_tool("get_deals_at_risk", {"clientId": str(client_id), "limit": 5}, ctx)
    )
    assert result["atRiskDeals"]
    assert result["atRiskDeals"][0]["title"] == "Big Gym Contract"


@pytest.mark.asyncio
async def test_propose_email_never_auto_sends(db, member_user, team_id, sub_id, client_id):
    await _seed_client(db, team_id, sub_id, client_id)
    ctx = ToolContext(db=db, user=member_user, default_client_id=str(client_id))
    import json

    result = json.loads(
        await invoke_tool(
            "propose_email_campaign",
            {
                "clientId": str(client_id),
                "subject": "Re-engagement",
                "bodyHtml": "<p>Hi — checking in on your proposal.</p>",
                "label": "Re-engage Acme",
            },
            ctx,
        )
    )
    assert result["status"] == "pending"
    assert "NOT execute" in result["message"]
    assert await db.email_campaigns.count_documents({}) == 0


@pytest.mark.asyncio
async def test_audit_log_written(db, member_user, team_id, sub_id, client_id):
    await _seed_client(db, team_id, sub_id, client_id)
    ctx = ToolContext(db=db, user=member_user, default_client_id=str(client_id))
    await invoke_tool("list_crm_contacts", {"clientId": str(client_id)}, ctx)
    logs = list(db.audit_logs.docs.values())
    assert any(l.get("resource") == "ai_tool_call" for l in logs)
    assert any(l.get("meta", {}).get("tool") == "list_crm_contacts" for l in logs)


def test_classify_intent_data_for_multi_tool_deals_request():
    from app.services.orchestrator.classify import classify_intent

    q = "Find my 5 at-risk deals and draft a re-engagement email for each"
    assert classify_intent(q) == "needs_data"


def test_tool_definitions_respect_role():
    member_tools = {t["name"] for t in get_tool_definitions_for_user({"role": "member"})}
    manager_tools = {t["name"] for t in get_tool_definitions_for_user({"role": "manager"})}
    assert "propose_invoice" not in member_tools
    assert "propose_invoice" in manager_tools
    assert role_allows({"role": "manager"}, "member")


@pytest.mark.asyncio
async def test_list_clients_team_scoped(db, member_user, team_id, sub_id, client_id):
    await _seed_client(db, team_id, sub_id, client_id)
    other = ObjectId()
    await db.clients.insert_one({"_id": other, "subAccountId": ObjectId(), "name": "Outside"})
    ctx = ToolContext(db=db, user=member_user)
    import json

    result = json.loads(await invoke_tool("list_clients", {}, ctx))
    ids = {c["id"] for c in result["clients"]}
    assert str(client_id) in ids
    assert str(other) not in ids


@pytest.mark.asyncio
async def test_multi_tool_deals_at_risk_and_email_drafts(db, member_user, team_id, sub_id, client_id):
    """Multi-tool flow: read at-risk deals → draft re-engagement emails (approval-gated)."""
    await _seed_client(db, team_id, sub_id, client_id)
    today = date.today()
    for i in range(5):
        await db.deals.insert_one(
            {
                "clientId": client_id,
                "title": f"Deal {i + 1} — wellness package",
                "value": 40000 + i * 5000,
                "stage": "proposal",
                "probability": 20 + i,
                "expectedClose": today - timedelta(days=i + 1),
                "status": "open",
            }
        )

    ctx = ToolContext(db=db, user=member_user, default_client_id=str(client_id))
    import json

    risk = json.loads(
        await invoke_tool("get_deals_at_risk", {"clientId": str(client_id), "limit": 5}, ctx)
    )
    deals = risk["atRiskDeals"]
    assert len(deals) == 5

    tools_used = ["get_deals_at_risk"]
    for d in deals:
        prop = json.loads(
            await invoke_tool(
                "propose_email_campaign",
                {
                    "clientId": str(client_id),
                    "subject": f"Re-engagement: {d['title']}",
                    "bodyHtml": f"<p>Following up on {d['title']}.</p>",
                    "label": f"Re-engage {d['title'][:30]}",
                    "dealId": d["dealId"],
                },
                ctx,
            )
        )
        assert prop["status"] == "pending"
        tools_used.append("propose_email_campaign")

    assert len(ctx.proposal_ids) == 5
    logs = [l for l in db.audit_logs.docs.values() if l.get("resource") == "ai_tool_call"]
    assert len(logs) == 6  # 1 read + 5 drafts
    assert all(l.get("meta", {}).get("ok") for l in logs)
    assert set(tools_used) == {"get_deals_at_risk", "propose_email_campaign"}
