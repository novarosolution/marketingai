"""Built-in marketing knowledge base entries."""

MARKETING_KB_ENTRIES: list[dict] = [
    {
        "question": "What is a good Instagram posting frequency for a local service business in India?",
        "answer": (
            "Post 4–5 Reels per week plus 2–3 static posts. Consistency beats volume. "
            "Use WhatsApp click-to-chat in bio. Best times: 7–9 AM and 7–10 PM IST."
        ),
        "taskType": "social",
        "tags": ["instagram", "frequency", "india"],
    },
    {
        "question": "How should I structure a Meta Ads campaign for lead generation in Gujarat?",
        "answer": (
            "Use Lead Gen or WhatsApp objective. Budget ₹500–1500/day to start. "
            "3 ad sets: lookalike 1%, interest stack (local + category), retargeting 7-day visitors. "
            "Track CPL and pause ad sets above 2× target CPL after 3 days."
        ),
        "taskType": "ads",
        "tags": ["meta", "leads", "gujarat"],
    },
    {
        "question": "What KPIs matter most for a small clinic marketing dashboard?",
        "answer": (
            "Primary: cost per lead (CPL), booking rate, Google Business Profile calls. "
            "Secondary: ROAS if running ads, review count/rating, organic reach. "
            "Review weekly; monthly deep-dive on channel mix."
        ),
        "taskType": "analytics",
        "tags": ["kpis", "clinic"],
    },
    {
        "question": "How do I write a WhatsApp broadcast that doesn't get blocked?",
        "answer": (
            "Only message opted-in contacts (DPDP consent). Max 1 promotional broadcast/week. "
            "Personalize with name + one concrete offer. Include opt-out. "
            "Use approved WhatsApp templates for cold outreach."
        ),
        "taskType": "email",
        "tags": ["whatsapp", "compliance", "dpdp"],
    },
    {
        "question": "What makes a strong Google Business Profile for local SEO?",
        "answer": (
            "Complete NAP, 10+ photos, weekly posts, respond to all reviews within 24h. "
            "Add services with descriptions, Q&A seeded with FAQs, booking link. "
            "Target city + neighborhood keywords in description naturally."
        ),
        "taskType": "seo",
        "tags": ["gbp", "local-seo"],
    },
]
