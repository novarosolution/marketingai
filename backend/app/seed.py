"""Seed the database with realistic demo data for Novaro AI."""

from __future__ import annotations

import asyncio
import random
import re
from datetime import UTC, date, datetime, timedelta

from bson import ObjectId
from pymongo.errors import ServerSelectionTimeoutError

from app.db import close_db, connect_db, get_client
from app.models.common import utc_now
from app.services.auth import hash_password

DAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
PLATFORMS = ("ig", "fb", "wa", "google")
METRIC_SOURCES = ("meta", "google", "ga4")


async def seed() -> None:
    await connect_db()
    db = get_client().get_default_database()

    print("Clearing existing collections…")
    for name in (
        "teams",
        "users",
        "clients",
        "campaigns",
        "content",
        "metrics",
        "strategies",
        "insights",
        "conversations",
        "integrations",
        "contacts",
        "activities",
        "deals",
        "pipelines",
        "forms",
        "landing_pages",
        "funnels",
        "funnel_events",
        "segments",
        "email_templates",
        "email_campaigns",
        "email_sends",
        "email_suppressions",
        "audit_logs",
        "lead_scoring_config",
        "messages",
        "whatsapp_templates",
        "messaging_settings",
        "workflows",
        "workflow_enrollments",
        "social_accounts",
        "social_posts",
        "social_interactions",
        "assets",
        "brand_kits",
        "seo_keywords",
        "gbp_profiles",
        "ad_accounts",
        "ad_campaigns",
        "ad_sets",
        "ad_creatives",
        "attribution_touches",
        "attribution_conversions",
        "custom_dashboards",
        "scheduled_reports",
        "report_shares",
        "reviews",
        "review_requests",
        "appointments",
        "availability",
        "invoices",
        "estimates",
        "client_users",
        "portal_messages",
        "sub_accounts",
        "tasks",
        "notifications",
        "record_comments",
        "approval_requests",
        "flow_logs",
        "referrals",
        "briefings",
    ):
        await db[name].delete_many({})

    now = utc_now()

    team_id = (await db.teams.insert_one({"name": "Novaro", "createdAt": now})).inserted_id
    print(f"  Team: Novaro ({team_id})")

    users = [
        {
            "name": "Kuldip Chaudhary",
            "email": "chaudharykuldip453@gmail.com",
            "passwordHash": hash_password("Kuldip@1027"),
            "role": "founder",
            "teamId": team_id,
            "createdAt": now,
        },
        {
            "name": "Arjun Mehta",
            "email": "arjun@novaro.in",
            "passwordHash": hash_password("novaro123"),
            "role": "manager",
            "teamId": team_id,
            "createdAt": now,
        },
        {
            "name": "Sneha Reddy",
            "email": "sneha@novaro.in",
            "passwordHash": hash_password("novaro123"),
            "role": "member",
            "teamId": team_id,
            "createdAt": now,
        },
    ]
    user_ids = (await db.users.insert_many(users)).inserted_ids
    founder_id = user_ids[0]
    print(f"  Users: {len(user_ids)}")

    default_sub_id = (
        await db.sub_accounts.insert_one(
            {
                "teamId": team_id,
                "name": "Novaro India",
                "slug": "novaro-india",
                "status": "active",
                "branding": {
                    "brandName": "Novaro AI",
                    "logoUrl": "",
                    "accentColor": "#2a6bff",
                    "secondaryColor": "#22d3ff",
                },
                "usageLimits": {
                    "maxClients": 25,
                    "maxWorkflows": 100,
                    "maxFunnels": 50,
                    "maxAiCallsMonthly": 2000,
                },
                "createdAt": now,
            }
        )
    ).inserted_id
    print(f"  Sub-accounts: 1 ({default_sub_id})")

    client_specs = [
        {
            "name": "Sahaj Clinic",
            "industry": "Healthcare",
            "type": "service",
            "status": "active",
            "contact": {
                "email": "hello@sahajclinic.in",
                "phone": "+91 98765 43210",
                "whatsapp": "+91 98765 43210",
            },
            "brandNotes": "Ayurvedic wellness clinic in Pune. Focus on trust, patient stories, and seasonal detox programs.",
            "brandProfile": {
                "legalName": "Sahaj Ayurveda Pvt Ltd",
                "brandName": "Sahaj Clinic",
                "city": "Pune",
                "website": "https://sahajclinic.in",
                "languages": ["English", "Hindi", "Marathi"],
                "oneLiner": "Trusted Ayurvedic wellness for modern Pune families.",
                "description": "Outpatient clinic offering Panchakarma, detox programs, and chronic care with a warm, clinical-trust tone.",
                "mission": "Make authentic Ayurveda accessible without fear or jargon.",
                "foundingYear": 2018,
                "teamSize": "12",
                "offerings": [
                    {
                        "name": "Seasonal Detox Program",
                        "description": "14-day supervised cleanse",
                        "priceMin": 8999,
                        "priceMax": 14999,
                        "currency": "INR",
                    }
                ],
                "personas": [
                    {
                        "name": "Urban professional 30-45",
                        "ageMin": 30,
                        "ageMax": 45,
                        "location": "Pune",
                        "painPoints": ["stress", "gut health", "skepticism of Ayurveda"],
                    }
                ],
                "usps": ["Licensed doctors", "Transparent pricing", "WhatsApp care follow-ups"],
                "competitors": ["Local Ayurveda chains", "Wellness apps"],
                "differentiator": "Doctor-led care with vernacular content and patient story proof.",
                "voice": {
                    "tone": "warm, trustworthy, premium-clinical",
                    "doSay": ["doctor-led", "evidence-informed Ayurveda"],
                    "dontSay": ["miracle cure", "guaranteed results"],
                },
                "goals": {
                    "goals": ["Grow detox program leads", "Improve Google reviews"],
                    "monthlyBudgetInr": 75000,
                    "priorityChannels": ["Instagram Reels", "Google Business Profile", "WhatsApp"],
                },
            },
        },
        {
            "name": "Spice&Co",
            "industry": "Food & Beverage",
            "type": "product",
            "status": "active",
            "contact": {
                "email": "team@spiceandco.in",
                "phone": "+91 91234 56789",
                "whatsapp": "+91 91234 56789",
            },
            "brandNotes": "Premium spice blends D2C brand. Bold visuals, recipe content, festival gifting campaigns.",
        },
        {
            "name": "FitCore",
            "industry": "Fitness",
            "type": "service",
            "status": "active",
            "contact": {
                "email": "join@fitcore.in",
                "phone": "+91 99887 76655",
                "whatsapp": "+91 99887 76655",
            },
            "brandNotes": "Boutique gym chain in Bangalore. Transformation reels, free trial offers, local SEO.",
        },
        {
            "name": "UrbanThread",
            "industry": "Fashion",
            "type": "product",
            "status": "onboarding",
            "contact": {
                "email": "hello@urbanthread.in",
                "phone": "+91 90001 12233",
                "whatsapp": "+91 90001 12233",
            },
            "brandNotes": "Sustainable streetwear label. UGC, influencer collabs, drop-based launches.",
        },
    ]

    client_ids: list[ObjectId] = []
    for idx, spec in enumerate(client_specs):
        doc = {**spec, "teamId": team_id, "subAccountId": default_sub_id, "createdAt": now}
        if idx < 2:
            slug = re.sub(r"[^a-z0-9]+", "-", spec["name"].lower()).strip("-")[:40]
            doc["portalSettings"] = {
                "enabled": True,
                "slug": slug,
                "customDomain": "",
                "customDomainVerified": False,
                "branding": {
                    "brandName": spec["name"],
                    "logoUrl": "",
                    "accentColor": "#2a6bff" if idx == 0 else "#e85d04",
                    "secondaryColor": "#22d3ff",
                },
                "features": {
                    "dashboards": True,
                    "reports": True,
                    "approvals": True,
                    "invoices": True,
                    "messaging": True,
                },
            }
        client_ids.append((await db.clients.insert_one(doc)).inserted_id)
    print(f"  Clients: {len(client_ids)}")

    campaign_templates = [
        ("Lead Gen — Meta", "meta", "leads", "live", 80000, 54200),
        ("Brand Awareness — IG Reels", "instagram", "awareness", "live", 45000, 31800),
        ("Google Search — High Intent", "google", "conversions", "optimizing", 120000, 98500),
        ("WhatsApp Retargeting", "whatsapp", "retention", "draft", 25000, 0),
        ("Festive Sale Push", "meta", "sales", "ended", 60000, 60000),
    ]

    campaign_count = 0
    for idx, client_id in enumerate(client_ids):
        for j, (name, channel, objective, status, budget, spend) in enumerate(
            campaign_templates[: 3 + idx % 2]
        ):
            start = date.today() - timedelta(days=90 - j * 15)
            end = date.today() + timedelta(days=30) if status != "ended" else date.today() - timedelta(days=5)
            kpis = {
                "leads": random.randint(40, 320),
                "orders": random.randint(10, 180),
                "roas": round(random.uniform(1.8, 5.2), 2),
                "conversionRate": round(random.uniform(1.2, 8.5), 2),
                "cpl": round(random.uniform(80, 450), 2),
            }
            await db.campaigns.insert_one(
                {
                    "clientId": client_id,
                    "name": f"{name.split('—')[0].strip()} — {client_specs[idx]['name']}",
                    "channel": channel,
                    "objective": objective,
                    "status": status,
                    "budget": budget,
                    "spend": spend,
                    "startDate": start.isoformat(),
                    "endDate": end.isoformat(),
                    "kpis": kpis,
                    "createdAt": now - timedelta(days=60 - j * 10),
                }
            )
            campaign_count += 1
    print(f"  Campaigns: {campaign_count}")

    content_count = 0
    content_ideas = [
        "Patient success story reel",
        "Doctor tips carousel",
        "Monsoon immunity offer",
        "Recipe hack with masala kit",
        "Behind-the-scenes packing",
        "Festival hamper unboxing",
        "60-second HIIT challenge",
        "Member transformation spotlight",
        "New drop teaser — limited run",
        "Styling guide for monsoon",
    ]

    for idx, client_id in enumerate(client_ids):
        for week_offset in range(4):
            week_of = date.today() - timedelta(weeks=week_offset)
            week_of = week_of - timedelta(days=week_of.weekday())
            for day_i, day in enumerate(DAYS[:5]):
                platform = PLATFORMS[(idx + day_i + week_offset) % len(PLATFORMS)]
                status = ["posted", "scheduled", "idea"][(week_offset + day_i) % 3]
                scheduled_at = None
                if status == "scheduled":
                    scheduled_at = datetime.combine(
                        week_of + timedelta(days=day_i),
                        datetime.min.time(),
                        tzinfo=UTC,
                    ) + timedelta(hours=10)

                await db.content.insert_one(
                    {
                        "clientId": client_id,
                        "weekOf": week_of.isoformat(),
                        "day": day,
                        "platform": platform,
                        "idea": content_ideas[(idx * 3 + week_offset + day_i) % len(content_ideas)],
                        "caption": f"Engaging {platform.upper()} post for {client_specs[idx]['name']}.",
                        "status": status,
                        "scheduledAt": scheduled_at,
                    }
                )
                content_count += 1
    print(f"  Content items: {content_count}")

    metric_count = 0
    metric_id_samples: list[ObjectId] = []
    end_date = date.today()
    start_date = end_date - timedelta(days=180)

    client_multipliers = [
        {"reach": 1.0, "spend": 1.0, "revenue": 1.0},
        {"reach": 1.3, "spend": 1.1, "revenue": 1.4},
        {"reach": 0.9, "spend": 0.85, "revenue": 0.95},
        {"reach": 0.6, "spend": 0.5, "revenue": 0.4},
    ]

    current = start_date
    while current <= end_date:
        for idx, client_id in enumerate(client_ids):
            mult = client_multipliers[idx]
            for source in METRIC_SOURCES:
                base = random.randint(800, 4000)
                spend = round(random.uniform(400, 2200) * mult["spend"], 2)
                revenue = round(spend * random.uniform(2.0, 4.5) * mult["revenue"], 2)
                doc = {
                    "clientId": client_id,
                    "date": current.isoformat(),
                    "source": source,
                    "reach": int(base * mult["reach"]),
                    "impressions": int(base * mult["reach"] * random.uniform(1.2, 2.1)),
                    "clicks": int(base * random.uniform(0.04, 0.12)),
                    "leads": random.randint(2, 28),
                    "conversions": random.randint(1, 14),
                    "spend": spend,
                    "revenue": revenue,
                }
                inserted = (await db.metrics.insert_one(doc)).inserted_id
                if current == end_date and source == "meta":
                    metric_id_samples.append(inserted)
                metric_count += 1
        current += timedelta(days=1)
    print(f"  Metrics: {metric_count}")

    strategy_count = 0
    strategy_goals = [
        "Grow qualified appointment bookings by 35% in Q2",
        "Scale D2C orders with 3.5x ROAS on Meta + Google",
        "Fill 120 new gym memberships via local digital funnel",
        "Launch UrbanThread with 10K waitlist sign-ups pre-drop",
    ]
    for idx, client_id in enumerate(client_ids):
        await db.strategies.insert_one(
            {
                "clientId": client_id,
                "version": 1,
                "goal": strategy_goals[idx],
                "planMarkdown": (
                    f"## Strategy for {client_specs[idx]['name']}\n\n"
                    "### Phase 1 — Foundation\n"
                    "- Audit existing channels and pixel/GA4 setup\n"
                    "- Define ICP personas and messaging pillars\n\n"
                    "### Phase 2 — Acquisition\n"
                    "- Launch paid campaigns on primary channels\n"
                    "- Weekly content cadence with UGC hooks\n\n"
                    "### Phase 3 — Optimise\n"
                    "- A/B test creatives and landing pages\n"
                    "- Shift budget to top-performing ad sets\n"
                ),
                "channels": ["instagram", "facebook", "google", "whatsapp"][: 2 + idx],
                "kpis": ["leads", "roas", "cpl", "conversionRate"][: 3 + idx % 2],
                "status": "active",
                "createdBy": founder_id,
                "createdAt": now - timedelta(days=45),
            }
        )
        strategy_count += 1
    print(f"  Strategies: {strategy_count}")

    insight_specs = [
        ("good", "ROAS crossed 4.2x on Meta lead-gen — scale budget 15%."),
        ("warn", "CPL rising 22% week-over-week on Google Search. Review keywords."),
        ("act", "WhatsApp retargeting campaign still in draft — launch before weekend."),
        ("good", "Instagram Reels driving 38% of total reach this month."),
        ("warn", "UrbanThread onboarding incomplete — missing GA4 integration."),
        ("act", "FitCore free-trial landing page bounce rate at 68%. Test new hero."),
        ("good", "Spice&Co festive hamper ads outperforming catalog ads by 2.1x."),
        ("warn", "Sahaj Clinic weekend slots filling slower — boost local awareness."),
    ]

    for idx, (itype, text) in enumerate(insight_specs):
        client_id = client_ids[idx % len(client_ids)]
        source_ids = metric_id_samples[:2] if metric_id_samples else []
        await db.insights.insert_one(
            {
                "clientId": client_id,
                "type": itype,
                "text": text,
                "sourceMetricIds": source_ids,
                "category": "general",
                "approval": {"status": "none"},
                "execution": {"status": "none"},
                "createdAt": now - timedelta(days=idx * 2),
            }
        )
    print(f"  Insights: {len(insight_specs)}")

    from app.services.lead_scoring import ensure_default_config

    await ensure_default_config(db)
    print("  Lead scoring config: default rules")

    contact_names = [
        ("Rajesh Patel", "rajesh.p@gmail.com", "9876543210", "lead", ["meta-ads"], "Meta Lead Form"),
        ("Priya Shah", "priya.shah@email.com", "9825123456", "mql", ["google", "high-intent"], "Google Search"),
        ("Amit Desai", "amit.d@gmail.com", "9012345678", "sql", ["referral"], "Referral"),
        ("Neha Gupta", "neha.g@clinic.in", "9898765432", "customer", ["whatsapp", "repeat"], "WhatsApp"),
        ("Kiran Joshi", "kiran.j@yahoo.com", "9765432109", "lead", ["organic"], "Instagram DM"),
        ("Meera Iyer", "meera.i@gmail.com", "9988776655", "lost", ["cold"], "Website Form"),
    ]
    contact_count = 0
    activity_count = 0
    contacts_by_client: dict[ObjectId, list[ObjectId]] = {}
    for cidx, client_id in enumerate(client_ids):
        owner = user_ids[cidx % len(user_ids)]
        contacts_by_client[client_id] = []
        for nidx, (name, email, phone, stage, tags, source) in enumerate(contact_names):
            if (cidx + nidx) % 3 == 2 and nidx > 3:
                continue
            score = random.randint(5, 85)
            last_at = now - timedelta(days=random.randint(0, 14), hours=random.randint(0, 12))
            cid = (
                await db.contacts.insert_one(
                    {
                        "clientId": client_id,
                        "name": f"{name.split()[0]} ({client_specs[cidx]['name'][:8]})",
                        "email": email,
                        "phone": phone,
                        "whatsapp": phone,
                        "source": source,
                        "tags": tags,
                        "lifecycleStage": stage,
                        "score": score,
                        "ownerId": owner,
                        "lastActivityAt": last_at,
                        "customFields": {},
                        "createdAt": now - timedelta(days=random.randint(10, 90)),
                    }
                )
            ).inserted_id
            contact_count += 1
            contacts_by_client[client_id].append(cid)
            acts = [
                ("note", "Initial inquiry about services"),
                ("call", "Discovery call — budget ₹15-25k/month discussed"),
                ("whatsapp", "Sent brochure and case study PDF"),
                ("email", "Follow-up email with proposal"),
                ("status", f"Stage updated to {stage}"),
            ]
            for j, (atype, body) in enumerate(acts[: random.randint(2, 4)]):
                await db.activities.insert_one(
                    {
                        "contactId": cid,
                        "type": atype,
                        "body": body,
                        "by": users[j % len(users)]["name"],
                        "at": last_at - timedelta(days=4 - j, hours=j * 3),
                    }
                )
                activity_count += 1
    print(f"  Contacts: {contact_count}")
    print(f"  Activities: {activity_count}")

    # Dedup demo pair on first client (same email, different names)
    if client_ids:
        demo_client = client_ids[0]
        dup_email = "rajesh.p@gmail.com"
        for dup_name in ("Rajesh Patel (duplicate A)", "Rajesh Patel (duplicate B)"):
            await db.contacts.insert_one(
                {
                    "clientId": demo_client,
                    "name": dup_name,
                    "email": dup_email,
                    "phone": "9876543210",
                    "whatsapp": "9876543210",
                    "source": "csv_import",
                    "tags": ["dedup-demo"],
                    "lifecycleStage": "lead",
                    "score": 12,
                    "ownerId": user_ids[0],
                    "lastActivityAt": now,
                    "customFields": {},
                    "createdAt": now,
                }
            )
            contact_count += 1
        await db.contact_field_definitions.insert_many(
            [
                {
                    "clientId": demo_client,
                    "key": "budget_range",
                    "label": "Budget range",
                    "fieldType": "select",
                    "options": ["Under ₹25k", "₹25k–₹1L", "₹1L+"],
                    "required": False,
                },
                {
                    "clientId": demo_client,
                    "key": "industry",
                    "label": "Industry",
                    "fieldType": "text",
                    "options": [],
                    "required": False,
                },
            ]
        )
        print("  CRM dedup demo + custom field definitions on client 0")

    pipeline_stages = ["Qualified", "Proposal", "Negotiation", "Verbal Yes"]
    deal_templates = [
        ("Meta ads retainer — Q3", 85000, "Proposal", "open", 14),
        ("Google Search + LP build", 120000, "Negotiation", "open", 7),
        ("WhatsApp automation setup", 45000, "Qualified", "open", 30),
        ("Festive campaign bundle", 200000, "Verbal Yes", "open", 5),
        ("SEO + content — 6 months", 180000, "Proposal", "won", None),
        ("Brand refresh + social", 95000, "Negotiation", "lost", None),
        ("Clinic lead-gen package", 65000, "Qualified", "open", 21),
    ]
    pipeline_count = 0
    deal_count = 0
    for cidx, client_id in enumerate(client_ids):
        owner = user_ids[cidx % len(user_ids)]
        pipeline_id = (
            await db.pipelines.insert_one(
                {
                    "clientId": client_id,
                    "name": f"{client_specs[cidx]['name']} Sales",
                    "stages": pipeline_stages,
                    "createdAt": now,
                }
            )
        ).inserted_id
        pipeline_count += 1
        client_contacts = contacts_by_client.get(client_id, [])
        for tidx, (title, value, stage, status, days_close) in enumerate(deal_templates):
            if (cidx + tidx) % 4 == 3 and status == "open":
                continue
            stage_idx = pipeline_stages.index(stage) if stage in pipeline_stages else 0
            probs = [20, 40, 60, 80]
            prob = 100 if status == "won" else (0 if status == "lost" else probs[stage_idx])
            exp = (now + timedelta(days=days_close)) if days_close else None
            contact_id = client_contacts[tidx % len(client_contacts)] if client_contacts else None
            await db.deals.insert_one(
                {
                    "clientId": client_id,
                    "contactId": contact_id,
                    "title": f"{title} ({client_specs[cidx]['name'][:10]})",
                    "value": value + random.randint(-5000, 15000),
                    "currency": "INR",
                    "stage": stage,
                    "pipelineId": pipeline_id,
                    "probability": prob,
                    "expectedClose": exp,
                    "status": status,
                    "ownerId": owner,
                    "createdAt": now - timedelta(days=random.randint(5, 60)),
                }
            )
            deal_count += 1
    print(f"  Pipelines: {pipeline_count}")
    print(f"  Deals: {deal_count}")

    form_count = 0
    page_count = 0
    default_fields = [
        {
            "id": "f_name",
            "type": "text",
            "label": "Full name",
            "name": "name",
            "required": True,
            "placeholder": "Your name",
            "options": [],
        },
        {
            "id": "f_email",
            "type": "email",
            "label": "Email",
            "name": "email",
            "required": True,
            "placeholder": "you@company.com",
            "options": [],
        },
        {
            "id": "f_phone",
            "type": "phone",
            "label": "Phone / WhatsApp",
            "name": "phone",
            "required": True,
            "placeholder": "98XXXXXXXX",
            "options": [],
        },
        {
            "id": "f_consent",
            "type": "consent",
            "label": "DPDP consent",
            "name": "consent",
            "required": True,
            "placeholder": "",
            "options": [],
        },
    ]
    for cidx, client_id in enumerate(client_ids):
        slug_base = client_specs[cidx]["name"].lower().replace(" ", "-").replace("&", "")[:20]
        form_id = (
            await db.forms.insert_one(
                {
                    "clientId": client_id,
                    "name": f"{client_specs[cidx]['name']} Lead Form",
                    "fields": default_fields,
                    "settings": {
                        "submitMessage": "Thank you! We'll WhatsApp you within 24 hours.",
                        "tags": ["website-lead", "form-lead"],
                        "automationRules": [
                            {"action": "add_tag", "value": "form-lead"},
                            {"action": "set_lifecycle_stage", "value": "lead"},
                        ],
                        "exitIntentEnabled": True,
                        "exitIntentTitle": "Before you go — free audit?",
                        "exitIntentBody": "Leave your details for a complimentary marketing audit.",
                        "consentText": default_fields[3]["label"],
                        "dpdpConsentRequired": True,
                        "honeypotField": "_hp",
                    },
                    "embedCode": "",
                    "createdAt": now,
                }
            )
        ).inserted_id
        form_count += 1
        from app.config import settings

        embed = (
            f'<div id="novaro-form-{form_id}"></div>\n'
            f'<script src="{settings.frontend_origin.rstrip("/")}/embed/form.js" '
            f'data-form-id="{form_id}" async></script>'
        )
        await db.forms.update_one({"_id": form_id}, {"$set": {"embedCode": embed}})

        await db.landing_pages.insert_one(
            {
                "clientId": client_id,
                "name": f"{client_specs[cidx]['name']} Landing Page",
                "slug": f"{slug_base}-offer",
                "published": True,
                "formId": form_id,
                "theme": {
                    "primaryColor": "#2A6BFF",
                    "background": "#060B18",
                    "accent": "#22D3FF",
                    "font": "sans",
                },
                "blocks": [
                    {
                        "id": "b_hero",
                        "type": "hero",
                        "props": {
                            "headline": f"Grow {client_specs[cidx]['name']} with Novaro",
                            "subheadline": "Meta + Google ads, content, and WhatsApp automation for Gujarat SMBs.",
                            "ctaText": "Get a free strategy call",
                        },
                    },
                    {
                        "id": "b_text",
                        "type": "text",
                        "props": {
                            "content": "We help local businesses generate qualified leads at ₹300–800 CPL with full-funnel tracking.",
                        },
                    },
                    {
                        "id": "b_form",
                        "type": "form",
                        "props": {
                            "formId": str(form_id),
                            "headline": "Request your free audit",
                        },
                    },
                    {
                        "id": "b_cta",
                        "type": "cta",
                        "props": {
                            "headline": "Prefer WhatsApp?",
                            "buttonText": "Chat on WhatsApp",
                            "buttonUrl": "https://wa.me/919876543210",
                        },
                    },
                ],
                "createdAt": now,
            }
        )
        page_count += 1
    print(f"  Forms: {form_count}")
    print(f"  Landing pages: {page_count}")

    funnel_count = 0
    event_count = 0
    for cidx, client_id in enumerate(client_ids):
        slug_base = (
            client_specs[cidx]["name"].lower().replace(" ", "-").replace("&", "")[:20]
        )
        page = await db.landing_pages.find_one({"clientId": client_id})
        form = await db.forms.find_one({"clientId": client_id})
        if not page or not form:
            continue
        slug = page.get("slug", f"{slug_base}-offer")
        form_id_str = str(form["_id"])
        steps = [
            {
                "id": "s1",
                "type": "page",
                "ref": slug,
                "label": "Landing page visit",
            },
            {
                "id": "s2",
                "type": "form",
                "ref": form_id_str,
                "label": "Lead form submit",
            },
            {"id": "s3", "type": "wait", "ref": "1d", "label": "Wait 24 hours"},
            {
                "id": "s4",
                "type": "email",
                "ref": "welcome-nurture",
                "label": "Welcome email",
            },
            {
                "id": "s5",
                "type": "condition",
                "ref": "has_tag:form-lead",
                "label": "Has form-lead tag",
            },
        ]
        funnel_id = (
            await db.funnels.insert_one(
                {
                    "clientId": client_id,
                    "name": f"{client_specs[cidx]['name']} Lead Funnel",
                    "steps": steps,
                    "createdAt": now,
                }
            )
        ).inserted_id
        funnel_count += 1
        volumes = [500, 180, 150, 120, 95]
        for step_idx, vol in enumerate(volumes):
            for s in range(vol):
                sid = f"seed-{cidx}-{step_idx}-{s}"
                ev = "view" if step_idx == 0 else "complete"
                if step_idx > 0 and s % 3 == 0:
                    ev = "view"
                await db.funnel_events.insert_one(
                    {
                        "funnelId": funnel_id,
                        "clientId": client_id,
                        "stepIndex": step_idx,
                        "sessionId": sid,
                        "event": ev,
                        "at": now - timedelta(hours=random.randint(1, 720)),
                    }
                )
                event_count += 1
    print(f"  Funnels: {funnel_count}")
    print(f"  Funnel events: {event_count}")

    segment_count = 0
    template_count = 0
    ecampaign_count = 0
    default_blocks = [
        {"id": "h1", "type": "header", "props": {"text": "Grow with Novaro"}},
        {
            "id": "t1",
            "type": "text",
            "props": {
                "content": "Hi {{name}},\n\nWe help Gujarat SMBs scale with Meta + Google ads and WhatsApp follow-ups.",
            },
        },
        {
            "id": "b1",
            "type": "button",
            "props": {"label": "Book a free call", "url": "https://novaro.in"},
        },
        {"id": "d1", "type": "divider", "props": {}},
    ]
    from app.services.email_html import compile_blocks_to_html

    for cidx, client_id in enumerate(client_ids):
        seg_id = (
            await db.segments.insert_one(
                {
                    "clientId": client_id,
                    "name": "All leads with email",
                    "rules": [{"field": "lifecycleStage", "op": "in", "value": "lead,mql,sql"}],
                    "createdAt": now,
                }
            )
        ).inserted_id
        segment_count += 1
        html = compile_blocks_to_html(default_blocks)
        await db.email_templates.insert_one(
            {
                "clientId": client_id,
                "name": f"{client_specs[cidx]['name']} Welcome",
                "subject": f"Quick win for {client_specs[cidx]['name']}",
                "blocks": default_blocks,
                "html": html,
                "createdAt": now,
            }
        )
        template_count += 1
        await db.contacts.update_many(
            {"clientId": client_id},
            {
                "$set": {
                    "marketingConsent": True,
                    "emailOptOut": False,
                    "whatsappConsent": True,
                    "smsConsent": True,
                }
            },
        )
        await db.email_campaigns.insert_one(
            {
                "clientId": client_id,
                "name": f"{client_specs[cidx]['name']} Nurture #1",
                "subject": f"3 ways to lower your CPL — {client_specs[cidx]['name']}",
                "blocks": default_blocks,
                "html": html,
                "segmentId": seg_id,
                "status": "draft",
                "scheduledAt": None,
                "stats": {"sent": 0, "opens": 0, "clicks": 0, "unsub": 0},
                "createdAt": now,
            }
        )
        ecampaign_count += 1
    print(f"  Segments: {segment_count}")
    print(f"  Email templates: {template_count}")
    print(f"  Email campaigns: {ecampaign_count}")

    wa_tpl_count = 0
    msg_count = 0
    for cidx, client_id in enumerate(client_ids):
        wa_tpl_id = (
            await db.whatsapp_templates.insert_one(
                {
                    "clientId": client_id,
                    "name": f"{client_specs[cidx]['name']} Promo",
                    "waTemplateName": "novaro_promo_offer",
                    "language": "en",
                    "category": "MARKETING",
                    "status": "approved",
                    "body": "Hi {{1}}, exclusive offer on {{2}} — reply YES to learn more.",
                    "variables": ["name", "offer"],
                    "createdAt": now,
                }
            )
        ).inserted_id
        wa_tpl_count += 1
        await db.messaging_settings.update_one(
            {"clientId": client_id},
            {
                "$set": {
                    "autoReplies": [
                        {
                            "keyword": "price",
                            "reply": "Our packages start at ₹15,000/month. Reply CALL for a free audit.",
                            "enabled": True,
                        },
                        {
                            "keyword": "yes",
                            "reply": "Great! A team member will WhatsApp you within 2 hours.",
                            "enabled": True,
                        },
                    ],
                    "defaultWhatsappReply": "Thanks for messaging Novaro! We'll reply shortly.",
                }
            },
            upsert=True,
        )
        client_contacts = contacts_by_client.get(client_id, [])
        for tidx, cid in enumerate(client_contacts[:3]):
            channel = "whatsapp" if tidx % 2 == 0 else "sms"
            await db.messages.insert_one(
                {
                    "clientId": client_id,
                    "contactId": cid,
                    "channel": channel,
                    "direction": "inbound",
                    "body": "Hi, what's your pricing for Meta ads?",
                    "status": "received" if tidx == 0 else "read",
                    "createdAt": now - timedelta(hours=6 - tidx),
                }
            )
            msg_count += 1
            await db.messages.insert_one(
                {
                    "clientId": client_id,
                    "contactId": cid,
                    "channel": channel,
                    "direction": "outbound",
                    "body": "Hi! Packages start at ₹15k/month. Want a free audit?",
                    "status": "delivered",
                    "createdAt": now - timedelta(hours=5 - tidx),
                }
            )
            msg_count += 1
    print(f"  WhatsApp templates: {wa_tpl_count}")
    print(f"  Messages: {msg_count}")

    wf_count = 0
    for cidx, client_id in enumerate(client_ids):
        form = await db.forms.find_one({"clientId": client_id})
        form_id = str(form["_id"]) if form else ""
        seg = await db.segments.find_one({"clientId": client_id})
        seg_id = str(seg["_id"]) if seg else ""
        await db.workflows.insert_one(
            {
                "clientId": client_id,
                "name": f"{client_specs[cidx]['name']} Lead Nurture",
                "trigger": {"type": "form_submit", "config": {"formId": form_id}},
                "steps": [
                    {
                        "id": "s1",
                        "type": "action",
                        "label": "Tag as form-lead",
                        "config": {"action": "add_tag", "tag": "form-lead"},
                    },
                    {
                        "id": "s2",
                        "type": "delay",
                        "label": "Wait 1 hour",
                        "config": {"duration": "1h"},
                    },
                    {
                        "id": "s3",
                        "type": "action",
                        "label": "WhatsApp follow-up",
                        "config": {
                            "action": "send_whatsapp",
                            "body": "Hi {{name}}, thanks for your interest! Ready for a free marketing audit?",
                        },
                    },
                ],
                "active": True,
                "createdAt": now,
            }
        )
        wf_count += 1
        await db.workflows.insert_one(
            {
                "clientId": client_id,
                "name": f"{client_specs[cidx]['name']} MQL Handoff",
                "trigger": {"type": "stage_change", "config": {"toStage": "mql"}},
                "steps": [
                    {
                        "id": "s1",
                        "type": "action",
                        "label": "Notify team",
                        "config": {
                            "action": "notify_team",
                            "message": "{{name}} moved to MQL — assign owner",
                        },
                    },
                    {
                        "id": "s2",
                        "type": "action",
                        "label": "Create follow-up task",
                        "config": {
                            "action": "create_task",
                            "title": "Call MQL",
                            "body": "Schedule discovery call within 24h",
                        },
                    },
                ],
                "active": cidx == 0,
                "createdAt": now,
            }
        )
        wf_count += 1
        if seg_id:
            await db.workflows.insert_one(
                {
                    "clientId": client_id,
                    "name": f"{client_specs[cidx]['name']} Daily Check-in",
                    "trigger": {
                        "type": "datetime",
                        "config": {"repeat": "daily", "at": "09:00", "segmentId": seg_id},
                    },
                    "steps": [
                        {
                            "id": "s1",
                            "type": "action",
                            "label": "Morning email",
                            "config": {
                                "action": "send_email",
                                "subject": "Quick tip for {{first_name}}",
                                "body": "<p>Hi {{name}},</p><p>One Meta ads tip for Gujarat SMBs today.</p>",
                            },
                        }
                    ],
                    "active": False,
                    "createdAt": now,
                }
            )
            wf_count += 1
    print(f"  Workflows: {wf_count}")

    from app.services.crypto import encrypt_token

    mock_token = encrypt_token("mock-social-token")
    sa_count = 0
    sp_count = 0
    si_count = 0
    for cidx, client_id in enumerate(client_ids):
        account_ids: list[ObjectId] = []
        for platform, name in [
            ("ig", f"{client_specs[cidx]['name']} Instagram"),
            ("fb", f"{client_specs[cidx]['name']} Facebook"),
            ("linkedin", f"{client_specs[cidx]['name']} LinkedIn"),
        ]:
            aid = (
                await db.social_accounts.insert_one(
                    {
                        "clientId": client_id,
                        "platform": platform,
                        "displayName": name,
                        "externalId": f"{platform}-demo-{cidx}",
                        "pageId": f"page-{cidx}" if platform == "fb" else "",
                        "igBusinessId": f"ig-{cidx}" if platform == "ig" else "",
                        "accessToken": mock_token,
                        "status": "connected",
                        "connectedAt": now,
                    }
                )
            ).inserted_id
            account_ids.append(aid)
            sa_count += 1

        for day_offset in range(7):
            sched = now + timedelta(days=day_offset, hours=10)
            pid = (
                await db.social_posts.insert_one(
                    {
                        "clientId": client_id,
                        "accountIds": account_ids[:2],
                        "content": f"📣 {client_specs[cidx]['name']} tip #{day_offset + 1}: Meta ads work best with Gujarati-first creatives. DM us for a free audit!",
                        "media": [{"url": "", "type": "image", "alt": "Brand"}],
                        "scheduledAt": sched,
                        "status": "scheduled" if day_offset > 1 else "published",
                        "stats": {
                            "likes": random.randint(20, 200),
                            "comments": random.randint(2, 25),
                            "shares": random.randint(0, 10),
                            "impressions": random.randint(500, 5000),
                            "reach": random.randint(400, 4000),
                        },
                        "approval": {"status": "approved" if day_offset > 0 else "none"},
                        "externalIds": {str(account_ids[0]): f"mock-post-{cidx}-{day_offset}"},
                        "publishedAt": now - timedelta(days=1) if day_offset == 0 else None,
                        "createdAt": now - timedelta(days=2),
                    }
                )
            ).inserted_id
            sp_count += 1
            if day_offset == 0:
                await db.social_interactions.insert_many(
                    [
                        {
                            "clientId": client_id,
                            "accountId": account_ids[0],
                            "platform": "ig",
                            "type": "comment",
                            "externalId": f"comment-{cidx}-1",
                            "postId": str(pid),
                            "authorName": "Rajesh P.",
                            "authorHandle": "rajesh_p",
                            "body": "What's your pricing for small clinics?",
                            "direction": "inbound",
                            "status": "unread",
                            "createdAt": now - timedelta(hours=3),
                        },
                        {
                            "clientId": client_id,
                            "accountId": account_ids[1],
                            "platform": "fb",
                            "type": "dm",
                            "externalId": f"dm-{cidx}-1",
                            "authorName": "Priya S.",
                            "authorHandle": "priya.shah",
                            "body": "Do you manage Google Ads too?",
                            "direction": "inbound",
                            "status": "unread",
                            "createdAt": now - timedelta(hours=1),
                        },
                    ]
                )
                si_count += 2

        await db.social_posts.insert_one(
            {
                "clientId": client_id,
                "accountIds": account_ids,
                "content": "🚀 Festive offer — 20% off Meta ads management. Reply YES on WhatsApp!",
                "media": [],
                "scheduledAt": now + timedelta(days=3, hours=14),
                "status": "pending_approval",
                "stats": {},
                "approval": {"status": "pending", "reviewerType": "client"},
                "externalIds": {},
                "createdAt": now,
            }
        )
        sp_count += 1

    print(f"  Social accounts: {sa_count}")
    print(f"  Social posts: {sp_count}")
    print(f"  Social interactions: {si_count}")

    bk_count = 0
    asset_count = 0
    for cidx, client_id in enumerate(client_ids):
        await db.brand_kits.insert_one(
            {
                "clientId": client_id,
                "logos": [
                    {"url": "https://placehold.co/200x80/2A6BFF/white?text=Novaro", "label": "Primary", "variant": "primary"},
                ],
                "colors": [
                    {"name": "Royal Blue", "hex": "#2A6BFF"},
                    {"name": "Cyan", "hex": "#00D4FF"},
                    {"name": "Navy", "hex": "#0A1628"},
                ],
                "fonts": [
                    {"name": "Heading", "family": "Space Grotesk", "role": "heading"},
                    {"name": "Body", "family": "Inter", "role": "body"},
                ],
                "voice": f"{client_specs[cidx]['name']} voice: confident, helpful, Gujarat SMB expert. Use ₹. WhatsApp-friendly CTAs.",
                "updatedAt": now,
            }
        )
        bk_count += 1
        for folder, tags, atype in [
            ("campaigns", ["meta", "ads"], "image"),
            ("social", ["instagram", "reels"], "image"),
            ("docs", ["proposal", "pdf"], "doc"),
        ]:
            await db.assets.insert_one(
                {
                    "clientId": client_id,
                    "type": atype,
                    "url": f"https://placehold.co/800x600/0A1628/2A6BFF?text={client_specs[cidx]['name'][:12]}+{folder}",
                    "name": f"{folder}-hero-{cidx}.png",
                    "tags": tags,
                    "folder": folder,
                    "mimeType": "image/png" if atype == "image" else "application/pdf",
                    "sizeBytes": 120000,
                    "createdAt": now - timedelta(days=random.randint(1, 30)),
                }
            )
            asset_count += 1
    print(f"  Brand kits: {bk_count}")
    print(f"  Assets: {asset_count}")

    seo_kw = [
        "digital marketing agency mumbai",
        "seo services india",
        "social media marketing",
        "content marketing strategy",
        "google ads management",
        "brand strategy consultant",
        "performance marketing agency",
        "influencer marketing india",
    ]
    for kw in seo_kw:
        base = random.randint(3, 45)
        history = []
        for d in range(14, 0, -1):
            r = max(1, base + random.randint(-4, 4))
            history.append(
                {
                    "date": (now - timedelta(days=d)).strftime("%Y-%m-%d"),
                    "rank": r,
                }
            )
        rank = history[-1]["rank"]
        prev = history[-2]["rank"] if len(history) > 1 else rank
        await db.seo_keywords.insert_one(
            {
                "clientId": client_id,
                "keyword": kw,
                "rank": rank,
                "change": prev - rank,
                "volume": random.randint(500, 12000),
                "history": history,
                "updatedAt": now,
            }
        )
    print(f"  SEO keywords: {len(seo_kw)}")

    await db.gbp_profiles.insert_one(
        {
            "clientId": client_id,
            "gbpAccountId": "gbp-novaro-demo",
            "locationName": "Novaro Digital — Bandra West",
            "posts": [
                {
                    "id": "post-1",
                    "summary": "New case study: 3x ROAS for D2C skincare brand.",
                    "callToAction": "LEARN_MORE",
                    "state": "LIVE",
                    "createdAt": (now - timedelta(days=5)).isoformat(),
                },
                {
                    "id": "post-2",
                    "summary": "We're hiring! Join our growth team in Mumbai.",
                    "callToAction": "SIGN_UP",
                    "state": "LIVE",
                    "createdAt": (now - timedelta(days=12)).isoformat(),
                },
            ],
            "reviews": [
                {
                    "id": "rev-1",
                    "author": "Ananya S.",
                    "rating": 5,
                    "comment": "Excellent strategy and execution. Our leads doubled in 90 days.",
                    "createTime": (now - timedelta(days=8)).isoformat(),
                    "reply": "Thank you Ananya! Proud of what we built together.",
                },
                {
                    "id": "rev-2",
                    "author": "Rahul M.",
                    "rating": 4,
                    "comment": "Strong paid media team. Reporting could be faster.",
                    "createTime": (now - timedelta(days=20)).isoformat(),
                    "reply": "",
                },
            ],
            "insights": {
                "views": 4820,
                "searches": 2150,
                "actions": 340,
                "period": "28d",
            },
            "updatedAt": now,
        }
    )
    print("  GBP profiles: 1")

    from app.services.ad_sync import sync_client_ads

    ad_totals = {"campaigns": 0, "adSets": 0}
    for client_id in client_ids:
        result = await sync_client_ads(db, str(client_id))
        ad_totals["campaigns"] += result.get("campaigns", 0)
        ad_totals["adSets"] += result.get("adSets", 0)

        # Demo pending optimization insight for first client
        if client_id == client_ids[0]:
            weak_set = await db.ad_sets.find_one({"clientId": client_id}, sort=[("roas", 1)])
            if weak_set:
                await db.insights.insert_one(
                    {
                        "clientId": client_id,
                        "type": "act",
                        "text": (
                            f"Pause or reduce budget on '{weak_set.get('name')}' — "
                            f"ROAS {weak_set.get('roas', 0):.1f}x with overspend vs pacing."
                        ),
                        "category": "ads_optimizer",
                        "sourceMetricIds": [],
                        "action": {
                            "kind": "pause",
                            "targetType": "ad_set",
                            "targetId": str(weak_set["_id"]),
                            "payload": {},
                        },
                        "approval": {"status": "pending"},
                        "execution": {"status": "none"},
                        "createdAt": now,
                    }
                )
    print(f"  Ad campaigns: {ad_totals['campaigns']}, ad sets: {ad_totals['adSets']}")

    # Multi-touch attribution demo
    attr_channels = [
        ("meta", "facebook-ads"),
        ("google", "google-search"),
        ("email", "newsletter"),
        ("organic", "instagram"),
    ]
    touch_count = 0
    for idx, client_id in enumerate(client_ids[:2]):
        contacts = await db.contacts.find({"clientId": client_id}).limit(5).to_list(5)
        for ci, contact in enumerate(contacts):
            session = f"sess-{idx}-{ci}"
            touch_ids = []
            for ti, (ch, src) in enumerate(attr_channels[: random.randint(2, 4)]):
                t = await db.attribution_touches.insert_one(
                    {
                        "clientId": client_id,
                        "contactId": contact["_id"],
                        "sessionId": session,
                        "channel": ch,
                        "source": src,
                        "medium": "cpc" if ch in ("meta", "google") else "organic",
                        "campaign": f"campaign-{idx}",
                        "touchType": "click",
                        "at": now - timedelta(days=random.randint(1, 25), hours=ti),
                    }
                )
                touch_ids.append(t.inserted_id)
                touch_count += 1
            await db.attribution_conversions.insert_one(
                {
                    "clientId": client_id,
                    "contactId": contact["_id"],
                    "sessionId": session,
                    "value": random.randint(500, 8000),
                    "touchIds": touch_ids,
                    "convertedAt": now - timedelta(days=random.randint(0, 5)),
                }
            )
    print(f"  Attribution touches: {touch_count}")

    for idx, client_id in enumerate(client_ids[:2]):
        await db.custom_dashboards.insert_one(
            {
                "clientId": client_id,
                "name": "Executive Overview",
                "defaultRange": "30d",
                "visibleToClient": True,
                "widgets": [
                    {"id": "w1", "type": "kpi", "title": "ROAS", "config": {"metric": "roas"}},
                    {"id": "w2", "type": "kpi", "title": "Leads", "config": {"metric": "leads"}},
                    {"id": "w3", "type": "chart", "title": "Revenue trend", "config": {"metric": "revenue"}},
                    {"id": "w4", "type": "table", "title": "Channel ROI", "config": {"source": "channels"}},
                    {"id": "w5", "type": "funnel", "title": "Conversion funnel", "config": {}},
                ],
                "layout": [
                    {"i": "w1", "x": 0, "y": 0, "w": 3, "h": 2},
                    {"i": "w2", "x": 3, "y": 0, "w": 3, "h": 2},
                    {"i": "w3", "x": 0, "y": 2, "w": 6, "h": 3},
                    {"i": "w4", "x": 0, "y": 5, "w": 6, "h": 3},
                    {"i": "w5", "x": 0, "y": 8, "w": 6, "h": 3},
                ],
                "createdAt": now,
                "updatedAt": now,
            }
        )
        contact_email = client_specs[idx].get("contact", {}).get("email", "client@example.com")
        await db.scheduled_reports.insert_one(
            {
                "clientId": client_id,
                "name": "Monthly Client Report",
                "frequency": "monthly",
                "dayOfMonth": 1,
                "dayOfWeek": 1,
                "recipients": [contact_email],
                "range": "30d",
                "enabled": True,
                "whiteLabel": {"brandName": "Novaro AI", "logoUrl": "", "accentColor": "#2a6bff"},
                "lastSentAt": None,
                "nextRunAt": now + timedelta(days=7),
                "createdAt": now,
            }
        )
    print("  Custom dashboards: 2, scheduled reports: 2")

    review_count = 0
    for idx, client_id in enumerate(client_ids[:2]):
        samples = [
            ("google", "Ananya S.", 5, "Excellent strategy and execution. Our leads doubled in 90 days.", True),
            ("google", "Rahul M.", 4, "Strong paid media team. Reporting could be faster.", False),
            ("google", "Kiran P.", 5, "Best agency we've worked with in Ahmedabad.", True),
            ("fb", "Neha T.", 5, "Great Meta ads performance for our D2C brand.", False),
            ("fb", "Arjun V.", 3, "Good results but onboarding took longer than expected.", False),
        ]
        for si, (src, author, rating, text, replied) in enumerate(samples):
            await db.reviews.insert_one(
                {
                    "clientId": client_id,
                    "source": src,
                    "externalId": f"seed-{idx}-{si}",
                    "author": author,
                    "rating": rating,
                    "text": text,
                    "replyText": "Thank you for sharing your experience!" if replied else "",
                    "repliedAt": now - timedelta(days=random.randint(0, 3)) if replied else None,
                    "createdAt": now - timedelta(days=random.randint(1, 60)),
                    "syncedAt": now,
                }
            )
            review_count += 1
    print(f"  Reviews: {review_count}")

    appt_count = 0
    for idx, client_id in enumerate(client_ids[:2]):
        spec = client_specs[idx]
        slug = re.sub(r"[^a-z0-9]+", "-", spec["name"].lower()).strip("-")[:30]
        await db.availability.insert_one(
            {
                "clientId": client_id,
                "bookingSlug": slug,
                "timezone": "Asia/Kolkata",
                "slotDurationMinutes": 30,
                "bufferMinutes": 15,
                "reminderHoursBefore": 24,
                "reminderChannels": ["whatsapp", "sms"],
                "services": [
                    {"name": "Consultation", "durationMinutes": 30},
                    {"name": "Follow-up", "durationMinutes": 20},
                ],
                "weeklyHours": {
                    "mon": [{"start": "09:00", "end": "17:00"}],
                    "tue": [{"start": "09:00", "end": "17:00"}],
                    "wed": [{"start": "09:00", "end": "17:00"}],
                    "thu": [{"start": "09:00", "end": "17:00"}],
                    "fri": [{"start": "09:00", "end": "15:00"}],
                    "sat": [],
                    "sun": [],
                },
                "enabled": True,
                "googleCalendarId": "primary",
                "updatedAt": now,
            }
        )
        contacts = await db.contacts.find({"clientId": client_id}).limit(3).to_list(3)
        for ci, contact in enumerate(contacts):
            start = now + timedelta(days=random.randint(1, 10), hours=9 + ci * 2)
            end = start + timedelta(minutes=30)
            await db.appointments.insert_one(
                {
                    "clientId": client_id,
                    "contactId": contact["_id"],
                    "service": "Consultation" if ci == 0 else "Follow-up",
                    "start": start,
                    "end": end,
                    "status": "confirmed",
                    "reminderSent": ci == 0,
                    "googleEventId": f"mock-seed-{idx}-{ci}",
                    "contactName": contact.get("name", ""),
                    "createdAt": now,
                }
            )
            appt_count += 1
    print(f"  Availability: {min(2, len(client_ids))}, appointments: {appt_count}")

    invoice_count = 0
    estimate_count = 0
    for idx, client_id in enumerate(client_ids[:2]):
        contacts = await db.contacts.find({"clientId": client_id}).limit(4).to_list(4)
        for ci, contact in enumerate(contacts[:3]):
            items = [
                {
                    "description": "Digital marketing retainer",
                    "quantity": 1,
                    "rate": 25000 + ci * 5000,
                    "amount": 25000 + ci * 5000,
                },
                {
                    "description": "Meta ads management",
                    "quantity": 1,
                    "rate": 8000,
                    "amount": 8000,
                },
            ]
            subtotal = sum(i["amount"] for i in items)
            tax_rate = 18
            tax = round(subtotal * tax_rate / 100, 2)
            amount = round(subtotal + tax, 2)
            statuses = ["draft", "sent", "paid", "overdue"]
            status = statuses[ci % len(statuses)]
            due = now + timedelta(days=7 - ci * 3)
            await db.invoices.insert_one(
                {
                    "clientId": client_id,
                    "contactId": contact["_id"],
                    "invoiceNumber": f"INV-{str(client_id)[-4:].upper()}-{ci + 1:04d}",
                    "items": items,
                    "subtotal": subtotal,
                    "tax": tax,
                    "taxRate": tax_rate,
                    "amount": amount,
                    "currency": "INR",
                    "status": status,
                    "dueDate": due,
                    "paymentLink": (
                        f"https://rzp.io/i/mock-{idx}-{ci}" if status in ("sent", "overdue") else ""
                    ),
                    "paymentProvider": "mock",
                    "providerPaymentId": f"mock_pl_{idx}_{ci}",
                    "contactName": contact.get("name", ""),
                    "notes": "Payment due within 7 days.",
                    "sentAt": now - timedelta(days=2) if status != "draft" else None,
                    "paidAt": now - timedelta(days=1) if status == "paid" else None,
                    "createdAt": now - timedelta(days=5),
                    "updatedAt": now,
                }
            )
            invoice_count += 1

        for ci, contact in enumerate(contacts[:2]):
            items = [
                {
                    "description": "SEO audit + implementation",
                    "quantity": 1,
                    "rate": 45000,
                    "amount": 45000,
                }
            ]
            subtotal = 45000
            tax = round(subtotal * 0.18, 2)
            amount = round(subtotal + tax, 2)
            est_status = "sent" if ci == 0 else "draft"
            await db.estimates.insert_one(
                {
                    "clientId": client_id,
                    "contactId": contact["_id"],
                    "estimateNumber": f"EST-{str(client_id)[-4:].upper()}-{ci + 1:04d}",
                    "items": items,
                    "subtotal": subtotal,
                    "tax": tax,
                    "taxRate": 18,
                    "amount": amount,
                    "currency": "INR",
                    "status": est_status,
                    "validUntil": now + timedelta(days=30),
                    "contactName": contact.get("name", ""),
                    "notes": "Estimate valid for 30 days.",
                    "invoiceId": "",
                    "sentAt": now - timedelta(days=1) if est_status == "sent" else None,
                    "createdAt": now - timedelta(days=3),
                    "updatedAt": now,
                }
            )
            estimate_count += 1
    print(f"  Invoices: {invoice_count}, estimates: {estimate_count}")

    await db.client_users.insert_one(
        {
            "name": "Dr. Ananya Shah",
            "email": "portal@sahajclinic.in",
            "passwordHash": hash_password("client123"),
            "clientId": client_ids[0],
            "status": "active",
            "createdAt": now,
        }
    )
    await db.portal_messages.insert_many(
        [
            {
                "clientId": client_ids[0],
                "senderType": "agency",
                "senderName": "Priya Sharma",
                "body": "Hi! Your February report is ready — let us know if you have questions.",
                "createdAt": now - timedelta(days=2),
            },
            {
                "clientId": client_ids[0],
                "senderType": "client",
                "senderName": "Dr. Ananya Shah",
                "body": "Thanks! Can we review the Meta ads plan this week?",
                "createdAt": now - timedelta(days=1),
            },
        ]
    )
    print("  Client portal users: 1, portal messages: 2")

    task_count = 0
    for idx, client_id in enumerate(client_ids[:2]):
        assignee = str(founder_id) if idx == 0 else str(user_ids[2])
        assignee_name = "Priya Sharma" if idx == 0 else "Sneha Reddy"
        samples = [
            ("Review Q1 ad creatives", "todo", "high", 2),
            ("Send monthly report to client", "in_progress", "medium", 5),
            ("Follow up on WhatsApp leads", "todo", "urgent", 1),
            ("Update landing page copy", "done", "low", -3),
        ]
        for si, (title, status, priority, due_days) in enumerate(samples):
            await db.tasks.insert_one(
                {
                    "clientId": client_id,
                    "title": title,
                    "assigneeId": assignee,
                    "assigneeName": assignee_name,
                    "due": now + timedelta(days=due_days),
                    "status": status,
                    "priority": priority,
                    "relatedTo": {"type": "contact", "id": ""},
                    "createdBy": str(founder_id),
                    "createdAt": now - timedelta(days=3 - si),
                    "updatedAt": now,
                }
            )
            task_count += 1

        await db.record_comments.insert_many(
            [
                {
                    "clientId": client_id,
                    "resourceType": "task",
                    "resourceId": "seed",
                    "body": f"@{assignee_name.split()[0]} please prioritize the Meta campaign review.",
                    "authorId": str(user_ids[1]),
                    "authorName": "Arjun Mehta",
                    "mentions": [assignee],
                    "createdAt": now - timedelta(hours=6),
                },
                {
                    "clientId": client_id,
                    "resourceType": "deal",
                    "resourceId": "seed-deal",
                    "body": "Client asked for revised proposal — looping in @priya",
                    "authorId": str(user_ids[2]),
                    "authorName": "Sneha Reddy",
                    "mentions": [str(founder_id)],
                    "createdAt": now - timedelta(hours=2),
                },
            ]
        )

        await db.approval_requests.insert_one(
            {
                "clientId": client_id,
                "resourceType": "social_post",
                "resourceId": f"seed-post-{idx}",
                "resourceLabel": "Festive offer post",
                "requestedBy": str(user_ids[2]),
                "requestedByName": "Sneha Reddy",
                "assigneeId": str(user_ids[1]),
                "assigneeName": "Arjun Mehta",
                "status": "pending",
                "note": "Please approve before scheduling",
                "reviewNote": "",
                "createdAt": now - timedelta(hours=4),
            }
        )

    await db.notifications.insert_many(
        [
            {
                "userId": founder_id,
                "clientId": str(client_ids[0]),
                "type": "approval",
                "title": "Approval needed: Festive offer post",
                "body": "AI draft ready — review before scheduling",
                "link": "/approvals",
                "read": False,
                "emailSent": False,
                "createdAt": now - timedelta(minutes=12),
            },
            {
                "userId": founder_id,
                "clientId": str(client_ids[0]),
                "type": "deal_at_risk",
                "title": "Deal at risk: Acme Corp retainer",
                "body": "No activity in 14 days · ₹2.4L weighted",
                "link": "/deals",
                "read": False,
                "emailSent": False,
                "createdAt": now - timedelta(hours=1),
            },
            {
                "userId": founder_id,
                "clientId": str(client_ids[0]),
                "type": "message",
                "title": "New WhatsApp from Rajesh Kumar",
                "body": "Can you share the revised proposal today?",
                "link": "/inbox",
                "read": False,
                "emailSent": False,
                "createdAt": now - timedelta(hours=2),
            },
            {
                "userId": founder_id,
                "clientId": str(client_ids[0]),
                "type": "reminder",
                "title": "Reminder: Client call in 30 min",
                "body": "GreenLeaf Organics — quarterly review",
                "link": "/appointments",
                "read": False,
                "emailSent": False,
                "createdAt": now - timedelta(hours=3),
            },
            {
                "userId": founder_id,
                "clientId": str(client_ids[0]),
                "type": "system",
                "title": "Meta Ads sync completed",
                "body": "Campaign data refreshed for all connected accounts",
                "link": "/settings?tab=integrations",
                "read": False,
                "emailSent": False,
                "createdAt": now - timedelta(hours=5),
            },
            {
                "userId": founder_id,
                "clientId": str(client_ids[0]),
                "type": "mention",
                "title": "Sneha Reddy mentioned you",
                "body": "Client asked for revised proposal",
                "link": "/tasks",
                "read": True,
                "emailSent": False,
                "createdAt": now - timedelta(days=1),
            },
            {
                "userId": user_ids[1],
                "clientId": str(client_ids[0]),
                "type": "approval",
                "title": "Approval needed: Festive offer post",
                "body": "Please approve before scheduling",
                "link": "/approvals",
                "read": False,
                "emailSent": False,
                "createdAt": now - timedelta(hours=4),
            },
            {
                "userId": user_ids[2],
                "clientId": str(client_ids[0]),
                "type": "task_assigned",
                "title": "Task assigned: Follow up on WhatsApp leads",
                "body": "Priya Sharma assigned you a task",
                "link": "/tasks",
                "read": True,
                "emailSent": False,
                "createdAt": now - timedelta(days=1),
            },
        ]
    )
    print(f"  Tasks: {task_count}, comments: 4, approvals: 2, notifications: 8")

    from app.services.lead_scoring import ensure_default_config

    await ensure_default_config(db)
    existing_cfg = await db.lead_scoring_config.find_one({"clientId": client_ids[0]})
    flow_thresholds = [
        {"minScore": 15, "lifecycleStage": "mql", "createDeal": False},
        {"minScore": 30, "lifecycleStage": "sql", "createDeal": True, "dealValue": 50000},
    ]
    if existing_cfg:
        await db.lead_scoring_config.update_one(
            {"clientId": client_ids[0]},
            {"$set": {"thresholds": flow_thresholds}},
        )
    else:
        await db.lead_scoring_config.insert_one(
            {"clientId": client_ids[0], "rules": [], "thresholds": flow_thresholds}
        )
    print("  Flow thresholds configured for demo client 0")

    await close_db()
    print("\nSeed complete.")


def main() -> None:
    from app.config import settings

    if settings.is_production():
        raise SystemExit(
            "Refusing to run seed when ENV=prod. "
            "Set ENV=dev in backend/.env to load demo data."
        )

    try:
        asyncio.run(seed())
    except ServerSelectionTimeoutError as exc:
        raise SystemExit(
            "Could not connect to MongoDB. Start MongoDB locally or set MONGODB_URI."
        ) from exc


if __name__ == "__main__":
    main()
