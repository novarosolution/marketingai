"""Deterministic prediction engine — pattern scoring without LLM calls."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.predictions import (
    AdForecastItem,
    AdForecastPrediction,
    ChurnPrediction,
    DealPredictionItem,
    DealsPredictionResponse,
    DraftActionSuggestion,
    LeadScorePrediction,
    SendTimePrediction,
    SendTimeWindow,
)
from app.services.ad_pacing import compute_pacing
from app.services.analytics import get_overview
from app.services.client_health_signals import last_activity_at
from app.services.deal_pipeline import stage_probability
from app.utils.crud import get_doc_or_404, parse_object_id

IST = ZoneInfo("Asia/Kolkata")
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _as_date(raw: Any) -> date | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    if isinstance(raw, str):
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            return None
    return None


def _as_dt(raw: Any) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=UTC)
    if isinstance(raw, str):
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _days_since(raw: Any) -> int | None:
    dt = _as_dt(raw)
    if not dt:
        return None
    return max(0, (datetime.now(UTC) - dt).days)


def _confidence(sample_size: int, signal_strength: float) -> Literal["low", "medium", "high"]:
    if sample_size >= 30 and signal_strength >= 0.6:
        return "high"
    if sample_size >= 8 or signal_strength >= 0.35:
        return "medium"
    return "low"


async def predict_lead_score(
    db: AsyncIOMotorDatabase,
    contact_id: str,
) -> LeadScorePrediction:
    contact = await get_doc_or_404(db.contacts, contact_id)
    client_id = str(contact.get("clientId", ""))
    current = int(contact.get("score") or 0)
    reasons: list[str] = []
    boost = 0

    since = datetime.now(UTC) - timedelta(days=30)
    activities = await db.activities.find(
        {"contactId": contact["_id"], "createdAt": {"$gte": since}}
    ).to_list(200)
    act_count = len(activities)
    if act_count >= 5:
        boost += 12
        reasons.append(f"{act_count} activities logged in the last 30 days")
    elif act_count >= 2:
        boost += 6
        reasons.append(f"{act_count} recent touchpoints — moderate engagement")
    elif act_count == 0:
        boost -= 10
        reasons.append("No activity in the last 30 days")

    types = {a.get("type") for a in activities}
    if "meeting" in types:
        boost += 8
        reasons.append("Meeting held recently — strong buying signal")
    if "call" in types:
        boost += 5
        reasons.append("Call logged — direct engagement")
    if "whatsapp" in types:
        boost += 3
        reasons.append("WhatsApp conversation active")

    stage = contact.get("lifecycleStage", "lead")
    stage_boost = {"sql": 10, "mql": 6, "customer": 15, "lead": 0, "subscriber": -2}
    if stage in stage_boost:
        sb = stage_boost[stage]
        boost += sb
        if sb > 0:
            reasons.append(f"Lifecycle stage '{stage}' indicates qualified interest")
        elif sb < 0:
            reasons.append(f"Still at '{stage}' — early funnel")

    idle = _days_since(contact.get("lastActivityAt"))
    if idle is not None:
        if idle <= 3:
            boost += 5
            reasons.append("Very recent activity (within 3 days)")
        elif idle > 14:
            boost -= 8
            reasons.append(f"No activity for {idle} days — cooling off")

    opens = await db.email_sends.count_documents(
        {"contactId": contact["_id"], "opened": True}
    )
    sends = await db.email_sends.count_documents({"contactId": contact["_id"]})
    if sends >= 3:
        open_rate = opens / sends
        if open_rate >= 0.4:
            boost += 10
            reasons.append(f"Email open rate {open_rate:.0%} — strong inbox engagement")
        elif open_rate < 0.1:
            boost -= 5
            reasons.append(f"Low email open rate ({open_rate:.0%})")

    open_deals = await db.deals.count_documents(
        {"contactId": contact["_id"], "status": "open"}
    )
    if open_deals:
        boost += 12
        reasons.append(f"{open_deals} open deal(s) linked to this contact")

    predictive = max(0, min(100, current + boost))
    sample = act_count + sends
    conf = _confidence(sample, min(1.0, abs(boost) / 25))

    if not reasons:
        reasons.append(f"Base lead score is {current} from configured scoring rules")

    name = contact.get("name", "Contact")
    action = DraftActionSuggestion(
        proposalKind="save_task_draft",
        label=f"Follow up with {name}",
        payload={
            "title": f"Follow up: {name}",
            "description": "Predictive lead score suggests timely outreach.",
            "contactId": contact_id,
        },
    )

    return LeadScorePrediction(
        kind="lead_score",
        isEstimate=True,
        confidence=conf,
        score=float(predictive),
        currentScore=current,
        predictiveScore=predictive,
        reasons=reasons[:6],
        recommendation=_heuristic_lead_recommendation(predictive, reasons, name),
        suggestedAction=action,
        entityId=contact_id,
        entityLabel=name,
        clientId=client_id,
    )


def _heuristic_lead_recommendation(score: int, reasons: list[str], name: str) -> str:
    if score >= 60:
        return f"{name} looks sales-ready. Schedule a discovery call or advance lifecycle stage within 48 hours."
    if score >= 35:
        return f"Warm lead — send a personalised email or WhatsApp check-in referencing recent engagement."
    return f"Re-engage {name} with value-led content; activity has slowed based on: {reasons[0] if reasons else 'signals'}."


async def predict_deals(
    db: AsyncIOMotorDatabase,
    client_id: str,
) -> DealsPredictionResponse:
    client_oid = parse_object_id(client_id)
    pipeline = await db.pipelines.find_one({"clientId": client_oid})
    stages = pipeline.get("stages", []) if pipeline else []

    docs = await db.deals.find({"clientId": client_oid, "status": "open"}).sort(
        "value", -1
    ).to_list(100)
    today = date.today()
    items: list[DealPredictionItem] = []

    for d in docs:
        stage = d.get("stage", "")
        base_prob = stage_probability(stages, stage) if stages else int(d.get("probability") or 30)
        prob = base_prob
        reasons: list[str] = [f"Stage '{stage}' baseline win rate ~{base_prob}%"]
        risk_score = 0

        stale_days = _days_since(d.get("stageChangedAt") or d.get("createdAt"))
        if stale_days and stale_days > 14:
            prob -= min(15, stale_days // 7 * 3)
            risk_score += 2
            reasons.append(f"Stuck in stage for {stale_days} days")

        exp = _as_date(d.get("expectedClose"))
        if exp:
            if exp < today:
                prob -= 20
                risk_score += 4
                reasons.append("Past expected close date")
            elif (exp - today).days <= 7 and prob < 60:
                risk_score += 2
                reasons.append("Closing within 7 days with moderate probability")

        value = float(d.get("value") or 0)
        if value >= 50000 and stage in ("lead", "qualified", "proposal", "discovery"):
            risk_score += 2
            prob -= 5
            reasons.append("High value deal still early in pipeline")

        contact_id = d.get("contactId")
        if contact_id:
            contact = await db.contacts.find_one({"_id": contact_id}, {"score": 1})
            if contact and int(contact.get("score") or 0) >= 50:
                prob += 8
                reasons.append("Linked contact has strong lead score")

        prob = max(5, min(95, prob))
        at_risk = risk_score >= 3 or prob < 40
        if at_risk:
            reasons.append("Flagged at-risk by combined pipeline signals")

        title = d.get("title", "Deal")
        action = DraftActionSuggestion(
            proposalKind="save_task_draft",
            label=f"Rescue deal: {title}",
            payload={
                "title": f"Deal check-in: {title}",
                "description": f"At-risk deal ({prob}% win est.). Review blockers and next step.",
                "dealId": str(d["_id"]),
            },
        )

        items.append(
            DealPredictionItem(
                kind="deal",
                isEstimate=True,
                confidence=_confidence(1, 0.5 if stale_days else 0.3),
                score=float(prob),
                winProbability=prob,
                atRisk=at_risk,
                dealTitle=title,
                dealValue=value,
                stage=stage,
                reasons=reasons[:5],
                recommendation=_heuristic_deal_recommendation(prob, at_risk, title),
                suggestedAction=action,
                entityId=str(d["_id"]),
                entityLabel=title,
                clientId=client_id,
            )
        )

    items.sort(key=lambda x: (-int(x.at_risk), -x.win_probability))
    return DealsPredictionResponse(items=items, isEstimate=True)


def _heuristic_deal_recommendation(prob: int, at_risk: bool, title: str) -> str:
    if at_risk:
        return f"Prioritise '{title}' — confirm decision-maker, timeline, and blockers this week."
    if prob >= 70:
        return f"'{title}' is likely to close — prepare proposal/contract and set firm next step."
    return f"Nurture '{title}' with proof points and a clear milestone before expected close."


async def compute_churn_signals(
    db: AsyncIOMotorDatabase,
    client_id: str,
    *,
    range_key: str = "30d",
) -> dict[str, Any]:
    """Lightweight churn scoring for dashboards (no LLM)."""
    client_oid = parse_object_id(client_id)
    overview = await get_overview(db, client_id, range_key)  # type: ignore[arg-type]
    kpis = overview["kpis"]
    deltas = overview["deltas"]
    reasons: list[str] = []
    risk = 15

    leads_delta = deltas.get("leads")
    if leads_delta is not None and leads_delta < -15:
        risk += 25
        reasons.append(f"Leads down {abs(leads_delta):.0f}% vs prior period")
    elif leads_delta is not None and leads_delta < 0:
        risk += 10
        reasons.append("Lead volume declining")

    roas = float(kpis.get("roas") or 0)
    if roas < 1.2:
        risk += 20
        reasons.append(f"ROAS {roas:.1f}x — ads underperforming")
    elif roas < 2.0:
        risk += 8
        reasons.append(f"ROAS {roas:.1f}x — below target band")

    overdue = await db.invoices.count_documents({"clientId": client_oid, "status": "overdue"})
    if overdue:
        risk += min(25, overdue * 10)
        reasons.append(f"{overdue} overdue invoice(s)")

    last_act = await last_activity_at(db, client_id)
    idle = _days_since(_as_dt(last_act) if isinstance(last_act, str) else last_act)
    if idle is not None and idle > 21:
        risk += 20
        reasons.append(f"No team activity for {idle} days")
    elif idle is not None and idle > 10:
        risk += 10
        reasons.append(f"Limited activity in last {idle} days")

    open_deals = await db.deals.find({"clientId": client_oid, "status": "open"}).to_list(50)
    stale_deals = sum(
        1
        for d in open_deals
        if (_days_since(d.get("stageChangedAt")) or 0) > 21
    )
    if stale_deals:
        risk += min(15, stale_deals * 5)
        reasons.append(f"{stale_deals} deal(s) stale 21+ days")

    pending = await db.approval_requests.count_documents(
        {"clientId": client_oid, "status": "pending"}
    )
    if pending >= 3:
        risk += 8
        reasons.append(f"{pending} pending approvals — delivery friction")

    risk_pct = max(5, min(95, risk))
    if not reasons:
        reasons.append("No major churn signals detected from operational data")

    return {
        "churnRiskPct": risk_pct,
        "reasons": reasons[:6],
        "confidence": _confidence(len(open_deals) + (1 if leads_delta else 0), risk_pct / 100),
    }


async def predict_churn(
    db: AsyncIOMotorDatabase,
    client_id: str,
) -> ChurnPrediction:
    client = await get_doc_or_404(db.clients, client_id)
    signals = await compute_churn_signals(db, client_id)
    name = client.get("name", "Client")
    risk_pct = int(signals["churnRiskPct"])
    reasons = signals["reasons"]

    action = DraftActionSuggestion(
        proposalKind="save_email_draft",
        label=f"Retention check-in: {name}",
        payload={
            "name": f"Retention — {name}",
            "subject": f"Quick check-in — {name}",
            "bodyHtml": "<p>Hi team,</p><p>Wanted to sync on recent campaign results and next priorities.</p>",
        },
    )

    return ChurnPrediction(
        kind="churn",
        isEstimate=True,
        confidence=signals["confidence"],
        score=float(risk_pct),
        churnRiskPct=risk_pct,
        reasons=reasons,
        recommendation=_heuristic_churn_recommendation(risk_pct, name),
        suggestedAction=action,
        entityId=client_id,
        entityLabel=name,
        clientId=client_id,
    )


def _heuristic_churn_recommendation(risk_pct: int, name: str) -> str:
    if risk_pct >= 60:
        return f"Schedule a founder call with {name} this week — address ROAS, pipeline, and billing gaps."
    if risk_pct >= 35:
        return f"Proactive QBR-style update for {name} with wins, fixes, and a 30-day plan."
    return f"{name} looks stable — maintain rhythm with monthly performance recap."


def _hour_buckets(events: list[datetime]) -> dict[int, int]:
    buckets: dict[int, int] = {h: 0 for h in range(24)}
    for dt in events:
        local = dt.astimezone(IST)
        buckets[local.hour] += 1
    return buckets


def _dow_buckets(events: list[datetime]) -> dict[int, int]:
    buckets: dict[int, int] = {d: 0 for d in range(7)}
    for dt in events:
        local = dt.astimezone(IST)
        buckets[local.weekday()] += 1
    return buckets


async def predict_send_time(
    db: AsyncIOMotorDatabase,
    client_id: str,
    channel: Literal["email", "social"],
) -> SendTimePrediction:
    client_oid = parse_object_id(client_id)
    reasons: list[str] = []
    windows: list[SendTimeWindow] = []

    if channel == "email":
        sends = await db.email_sends.find(
            {"clientId": client_oid, "opened": True, "openedAt": {"$exists": True}}
        ).to_list(500)
        events = [_as_dt(s.get("openedAt")) for s in sends]
        events = [e for e in events if e]
        if len(events) < 3:
            sends_all = await db.email_sends.find({"clientId": client_oid}).to_list(200)
            events = [_as_dt(s.get("createdAt")) for s in sends_all]
            events = [e for e in events if e]
            reasons.append("Using send times — limited open data")
        else:
            reasons.append(f"Based on {len(events)} email opens")

        if not events:
            windows = [
                SendTimeWindow(dayOfWeek="Tue", hourStart=10, hourEnd=12, score=0.7, audience="all"),
                SendTimeWindow(dayOfWeek="Thu", hourStart=10, hourEnd=12, score=0.65, audience="all"),
            ]
            reasons.append("Default IST business-hours window (insufficient history)")
        else:
            hours = _hour_buckets(events)
            dows = _dow_buckets(events)
            best_hour = max(hours, key=hours.get)
            best_dow = max(dows, key=dows.get)
            peak = hours[best_hour]
            score = peak / max(len(events), 1)
            windows.append(
                SendTimeWindow(
                    dayOfWeek=DAY_NAMES[best_dow],
                    hourStart=best_hour,
                    hourEnd=min(23, best_hour + 2),
                    score=round(score, 2),
                    audience="all",
                )
            )
            second_dow = sorted(dows, key=dows.get, reverse=True)[1] if len(dows) > 1 else best_dow
            windows.append(
                SendTimeWindow(
                    dayOfWeek=DAY_NAMES[second_dow],
                    hourStart=10,
                    hourEnd=12,
                    score=round(score * 0.85, 2),
                    audience="all",
                )
            )
            reasons.append(f"Peak engagement around {DAY_NAMES[best_dow]} {best_hour}:00 IST")

        action = DraftActionSuggestion(
            proposalKind="save_email_draft",
            label="Draft email for optimal send window",
            payload={
                "name": "Send-time optimised email",
                "subject": "Quick update for you",
                "bodyHtml": "<p>Hi {{name}},</p><p>Sharing a timely update…</p>",
                "suggestedSendWindow": windows[0].model_dump(by_alias=True) if windows else {},
            },
        )
    else:
        posts = await db.social_posts.find(
            {"clientId": client_oid, "status": "published"}
        ).to_list(200)
        scored: list[tuple[datetime, float]] = []
        for p in posts:
            dt = _as_dt(p.get("publishedAt") or p.get("scheduledAt"))
            if not dt:
                continue
            stats = p.get("stats") or {}
            engagement = (
                int(stats.get("likes") or 0)
                + int(stats.get("comments") or 0) * 2
                + int(stats.get("shares") or 0) * 3
            )
            impressions = max(1, int(stats.get("impressions") or 1))
            scored.append((dt, engagement / impressions))

        if len(scored) < 2:
            windows = [
                SendTimeWindow(dayOfWeek="Wed", hourStart=11, hourEnd=13, score=0.6, audience="all"),
                SendTimeWindow(dayOfWeek="Sat", hourStart=10, hourEnd=11, score=0.55, audience="all"),
            ]
            reasons.append("Default social windows — publish more to refine")
        else:
            scored.sort(key=lambda x: x[1], reverse=True)
            top = scored[: min(5, len(scored))]
            hour_counts: dict[int, float] = {}
            dow_counts: dict[int, float] = {}
            for dt, rate in top:
                local = dt.astimezone(IST)
                hour_counts[local.hour] = hour_counts.get(local.hour, 0) + rate
                dow_counts[local.weekday()] = dow_counts.get(local.weekday(), 0) + rate
            bh = max(hour_counts, key=hour_counts.get)
            bd = max(dow_counts, key=dow_counts.get)
            windows.append(
                SendTimeWindow(
                    dayOfWeek=DAY_NAMES[bd],
                    hourStart=bh,
                    hourEnd=min(23, bh + 1),
                    score=round(hour_counts[bh] / len(top), 2),
                    audience="all",
                )
            )
            reasons.append(f"Top posts cluster on {DAY_NAMES[bd]} ~{bh}:00 IST")

        action = DraftActionSuggestion(
            proposalKind="save_social_posts_draft",
            label="Draft social post for peak window",
            payload={
                "posts": [
                    {
                        "platform": "ig",
                        "caption": "Share a timely tip aligned with your audience peak hours.",
                        "scheduledAt": None,
                    }
                ]
            },
        )

    conf = _confidence(len(windows) * 10, windows[0].score if windows else 0.3)

    return SendTimePrediction(
        kind="send_time",
        isEstimate=True,
        confidence=conf,
        channel=channel,
        windows=windows,
        timezone="Asia/Kolkata",
        reasons=reasons,
        recommendation=_heuristic_send_time_recommendation(channel, windows),
        suggestedAction=action,
        clientId=client_id,
        entityLabel=f"{channel} audience",
    )


def _heuristic_send_time_recommendation(
    channel: str, windows: list[SendTimeWindow]
) -> str:
    if not windows:
        return "Test Tue–Thu mornings IST until engagement data accumulates."
    w = windows[0]
    ch = "email" if channel == "email" else "social post"
    return f"Schedule next {ch} on {w.day_of_week} between {w.hour_start}:00–{w.hour_end}:00 IST (estimate)."


async def predict_ads(
    db: AsyncIOMotorDatabase,
    client_id: str,
) -> AdForecastPrediction:
    client_oid = parse_object_id(client_id)
    campaigns_raw = await db.ad_campaigns.find(
        {"clientId": client_oid, "status": "active"}
    ).to_list(100)

    items: list[AdForecastItem] = []
    total_forecast = 0.0
    reasons: list[str] = []

    for camp in campaigns_raw:
        spend = float(camp.get("spend") or 0)
        daily_budget = float(camp.get("dailyBudget") or 0)
        pacing = compute_pacing(
            daily_budget=daily_budget,
            spend=spend,
            start_date=camp.get("startDate"),
            end_date=camp.get("endDate"),
        )
        days_elapsed = max(1, pacing.get("daysElapsed") or 1)
        daily_rate = spend / days_elapsed
        forecast_7d = round(daily_rate * 7, 2)
        total_forecast += forecast_7d

        camp_reasons: list[str] = []
        status = pacing.get("status", "on_track")
        pct = float(pacing.get("pacingPct") or 0)
        if status == "overspending":
            camp_reasons.append(f"Pacing {pct}% — burning faster than plan")
        elif status == "underspending":
            camp_reasons.append(f"Pacing {pct}% — budget headroom this period")

        roas = float(camp.get("roas") or 0)
        if roas and roas < 1.5:
            camp_reasons.append(f"ROAS {roas:.1f}x — watch efficiency")

        items.append(
            AdForecastItem(
                entityType="campaign",
                entityId=str(camp["_id"]),
                name=camp.get("name", "Campaign"),
                pacingStatus=status,
                pacingPct=pct,
                forecastSpend7d=forecast_7d,
                dailyBudget=daily_budget,
                reasons=camp_reasons or ["On track vs daily budget"],
            )
        )

    if not items:
        reasons.append("No active campaigns — forecast assumes zero spend")
    else:
        overs = sum(1 for i in items if i.pacing_status == "overspending")
        if overs:
            reasons.append(f"{overs} campaign(s) overspending vs expected pace")
        reasons.append(f"7-day spend forecast ≈ ₹{total_forecast:,.0f} at current daily rate")

    action = DraftActionSuggestion(
        proposalKind="save_task_draft",
        label="Review ad pacing & budget",
        payload={
            "title": "Review ad pacing forecast",
            "description": f"Estimated 7-day spend ₹{total_forecast:,.0f}. Adjust budgets if off-track.",
        },
    )

    return AdForecastPrediction(
        kind="ad_forecast",
        isEstimate=True,
        confidence=_confidence(len(items) * 7, 0.5 if items else 0.2),
        campaigns=items,
        totalForecastSpend7d=round(total_forecast, 2),
        reasons=reasons,
        recommendation=_heuristic_ads_recommendation(items, total_forecast),
        suggestedAction=action,
        clientId=client_id,
    )


def _heuristic_ads_recommendation(items: list[AdForecastItem], total: float) -> str:
    if not items:
        return "Launch or activate campaigns to generate spend forecasts."
    overs = [i for i in items if i.pacing_status == "overspending"]
    if overs:
        return f"Trim budget on '{overs[0].name}' or improve creative — forecast 7-day spend ~₹{total:,.0f}."
    return f"Pacing looks manageable — projected ₹{total:,.0f} over 7 days if daily rate holds."
