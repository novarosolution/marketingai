#!/usr/bin/env python3
"""Run predictive intelligence against live MongoDB data."""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.db import close_db, connect_db, get_client
from app.services.predictions.engine import (
    compute_churn_signals,
    predict_ads,
    predict_deals,
    predict_lead_score,
    predict_send_time,
)
from app.services.predictions.narrative import enrich_prediction_narrative


async def main() -> None:
    await connect_db()
    db = get_client().get_default_database()

    team = await db.teams.find_one({})
    if not team:
        print("No team in DB.")
        await close_db()
        return

    team_id = team["_id"]
    client = await db.clients.find_one({"status": "active"})
    if not client:
        print("No active client.")
        await close_db()
        return

    client_id = str(client["_id"])
    print(f"=== Predictions demo — {client.get('name')} ({client_id}) ===\n")

    contact = await db.contacts.find_one({"clientId": client["_id"]})
    if contact:
        lead = await predict_lead_score(db, str(contact["_id"]))
        lead = await enrich_prediction_narrative(
            db,
            team_id=team_id,
            client_id=client_id,
            user_id=None,
            prediction=lead,
            skip_llm=False,
        )
        print("--- Lead score ---")
        print(f"  {contact.get('name')}: current {lead.current_score} → est. {lead.predictive_score}")
        for r in lead.reasons[:4]:
            print(f"    • {r}")
        print(f"  Recommend: {lead.recommendation[:200]}")
        print(f"  [Estimate — {lead.confidence} confidence]\n")

    deals = await predict_deals(db, client_id)
    print("--- Deals (top signals) ---")
    for d in deals.items[:3]:
        flag = "AT-RISK" if d.at_risk else "ok"
        print(f"  {d.deal_title}: {d.win_probability}% win ({flag})")
        for r in d.reasons[:2]:
            print(f"    • {r}")
    print(f"  [All estimates — {len(deals.items)} open deals]\n")

    churn_sig = await compute_churn_signals(db, client_id)
    print("--- Churn risk ---")
    print(f"  {churn_sig['churnRiskPct']}% estimated churn risk")
    for r in churn_sig["reasons"][:4]:
        print(f"    • {r}")
    print()

    email_time = await predict_send_time(db, client_id, "email")
    print("--- Best send time (email) ---")
    for w in email_time.windows[:2]:
        print(f"  {w.day_of_week} {w.hour_start}:00–{w.hour_end}:00 IST (score {w.score})")
    print(f"  [Estimate — {email_time.confidence} confidence]\n")

    social_time = await predict_send_time(db, client_id, "social")
    print("--- Best send time (social) ---")
    for w in social_time.windows[:2]:
        print(f"  {w.day_of_week} {w.hour_start}:00–{w.hour_end}:00 IST")
    print()

    ads = await predict_ads(db, client_id)
    print("--- Ads forecast (7d) ---")
    print(f"  Total forecast spend: ₹{ads.total_forecast_spend_7d:,.0f}")
    for c in ads.campaigns[:3]:
        print(f"  {c.name}: ~₹{c.forecast_spend_7d:,.0f} ({c.pacing_status}, {c.pacing_pct}%)")
    print(f"  Recommend: {ads.recommendation}")
    print("\nDone — all values are estimates, not guarantees.")

    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
