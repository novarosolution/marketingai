"""Branded PDF report generation via WeasyPrint."""

from __future__ import annotations

import re
from datetime import date
from html import escape
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services import analytics as analytics_service
from app.utils.crud import get_doc_or_404, parse_object_id


def _inr(value: float) -> str:
    return f"₹{value:,.0f}"


def _pct(value: float) -> str:
    return f"{value:.1f}%"


def _build_html(
    *,
    client_name: str,
    industry: str,
    report_date: date,
    overview: dict[str, Any],
    channels: dict[str, Any],
    funnel: dict[str, Any],
    sources: dict[str, Any],
    timeseries: dict[str, Any],
    insights: list[dict[str, Any]],
    attribution: dict[str, Any] | None = None,
    white_label: dict[str, Any] | None = None,
) -> str:
    kpis = overview["kpis"]
    deltas = overview["deltas"]
    wl = white_label or {}
    from app.services.agency_branding_service import default_product_name

    brand_name = wl.get("brandName") or default_product_name()
    accent = wl.get("accentColor") or "#2a6bff"

    def delta_cell(key: str) -> str:
        d = deltas.get(key)
        if d is None:
            return "—"
        sign = "+" if d >= 0 else ""
        color = "#28e07a" if d >= 0 else "#ff6b6b"
        return f'<span style="color:{color}">{sign}{d:.1f}%</span>'

    channel_rows = "".join(
        f"<tr><td>{escape(c['channel'])}</td>"
        f"<td>{_inr(c['spend'])}</td>"
        f"<td>{_inr(c['revenue'])}</td>"
        f"<td>{c['roas']:.2f}x</td>"
        f"<td>{c['leads']:,}</td></tr>"
        for c in channels.get("channels", [])
    )

    funnel_rows = "".join(
        f"<tr><td>{escape(s['stage'].title())}</td>"
        f"<td>{s['value']:,}</td>"
        f"<td>{s['rate']:.1f}%</td></tr>"
        for s in funnel.get("funnel", [])
    )

    source_rows = "".join(
        f"<tr><td>{escape(s['source'].title())}</td>"
        f"<td>{s['clicks']:,}</td>"
        f"<td>{s['share']:.1f}%</td></tr>"
        for s in sources.get("sources", [])
    )

    ts_rows = "".join(
        f"<tr><td>{escape(p['date'])}</td><td>{_inr(p['value'])}</td></tr>"
        for p in (timeseries.get("series") or [])[-14:]
    )

    insight_items = "".join(
        f'<li><strong>[{escape(i.get("type", "info").upper())}]</strong> '
        f"{escape(i.get('text', ''))}</li>"
        for i in insights[:8]
    )

    attr_rows = ""
    if attribution and attribution.get("credits"):
        attr_rows = "".join(
            f"<tr><td>{escape(c['channel'])}</td>"
            f"<td>{escape(c.get('source', ''))}</td>"
            f"<td>{c['credit']:.2f}</td>"
            f"<td>{c.get('conversions', 0):.1f}</td>"
            f"<td>{_inr(c.get('revenue', 0))}</td></tr>"
            for c in attribution["credits"]
        )

    ai_summary = (
        insights[0]["text"]
        if insights
        else "Run AI Analyze from the dashboard to populate insights."
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>{escape(brand_name)} Report — {escape(client_name)}</title>
  <style>
    @page {{ size: A4; margin: 2cm; }}
    body {{ font-family: Helvetica, Arial, sans-serif; color: #0b1426; font-size: 11pt; }}
    h1 {{ color: {accent}; font-size: 22pt; margin: 0 0 4px; }}
    h2 {{ color: {accent}; font-size: 14pt; margin: 24px 0 8px; border-bottom: 2px solid #22d3ff; padding-bottom: 4px; }}
    .meta {{ color: #75889f; font-size: 10pt; margin-bottom: 20px; }}
    .brand {{ font-size: 9pt; color: #75889f; text-transform: uppercase; letter-spacing: 0.15em; }}
    table {{ width: 100%; border-collapse: collapse; margin: 8px 0; }}
    th, td {{ border: 1px solid #d0d8e8; padding: 6px 10px; text-align: left; }}
    th {{ background: #0b1426; color: #eef4ff; font-size: 9pt; text-transform: uppercase; }}
    tr:nth-child(even) {{ background: #f4f7fc; }}
    .kpi-grid {{ display: flex; flex-wrap: wrap; gap: 12px; }}
    .kpi {{ flex: 1 1 120px; background: linear-gradient(135deg, {accent}15, #22d3ff15);
            border: 1px solid {accent}40; border-radius: 8px; padding: 12px; }}
    .kpi-label {{ font-size: 8pt; text-transform: uppercase; color: #75889f; }}
    .kpi-value {{ font-size: 18pt; font-weight: bold; color: #0b1426; }}
    .summary {{ background: #f4f7fc; border-left: 4px solid {accent}; padding: 12px 16px; }}
    footer {{ margin-top: 32px; font-size: 8pt; color: #75889f; text-align: center; }}
  </style>
</head>
<body>
  <p class="brand">{escape(brand_name)} · Performance Report</p>
  <h1>{escape(client_name)}</h1>
  <p class="meta">{escape(industry)} · Performance Report · {report_date.strftime("%d %b %Y")} · 30-day window</p>

  <h2>Key Performance Indicators</h2>
  <div class="kpi-grid">
    <div class="kpi"><div class="kpi-label">ROAS</div><div class="kpi-value">{kpis['roas']:.2f}x</div>{delta_cell('roas')}</div>
    <div class="kpi"><div class="kpi-label">Leads</div><div class="kpi-value">{kpis['leads']:,}</div>{delta_cell('leads')}</div>
    <div class="kpi"><div class="kpi-label">Conversion</div><div class="kpi-value">{_pct(kpis['conversionRate'])}</div>{delta_cell('conversionRate')}</div>
    <div class="kpi"><div class="kpi-label">Revenue</div><div class="kpi-value">{_inr(kpis['revenue'])}</div>{delta_cell('revenue')}</div>
    <div class="kpi"><div class="kpi-label">Spend</div><div class="kpi-value">{_inr(kpis['spend'])}</div>{delta_cell('spend')}</div>
  </div>

  <h2>Channel ROI</h2>
  <table>
    <thead><tr><th>Channel</th><th>Spend</th><th>Revenue</th><th>ROAS</th><th>Leads</th></tr></thead>
    <tbody>{channel_rows or '<tr><td colspan="5">No channel data</td></tr>'}</tbody>
  </table>

  <h2>Conversion Funnel</h2>
  <table>
    <thead><tr><th>Stage</th><th>Volume</th><th>Rate</th></tr></thead>
    <tbody>{funnel_rows or '<tr><td colspan="3">No funnel data</td></tr>'}</tbody>
  </table>

  <h2>Traffic Sources</h2>
  <table>
    <thead><tr><th>Source</th><th>Clicks</th><th>Share</th></tr></thead>
    <tbody>{source_rows or '<tr><td colspan="3">No source data</td></tr>'}</tbody>
  </table>

  <h2>Revenue Trend (last 14 days)</h2>
  <table>
    <thead><tr><th>Date</th><th>Revenue</th></tr></thead>
    <tbody>{ts_rows or '<tr><td colspan="2">No timeseries data</td></tr>'}</tbody>
  </table>

  <h2>Multi-Touch Attribution (Linear)</h2>
  <table>
    <thead><tr><th>Channel</th><th>Source</th><th>Credit</th><th>Conversions</th><th>Revenue</th></tr></thead>
    <tbody>{attr_rows or '<tr><td colspan="5">No attribution data</td></tr>'}</tbody>
  </table>

  <h2>AI Summary</h2>
  <div class="summary"><p>{escape(ai_summary)}</p></div>
  <ul>{insight_items}</ul>

  <footer>Generated by {escape(brand_name)} · Confidential</footer>
</body>
</html>"""


async def gather_report_data(
    db: AsyncIOMotorDatabase,
    client_id: str,
    range_key: str = "30d",
) -> dict[str, Any]:
    from app.services.attribution import compute_attribution

    client = await get_doc_or_404(db.clients, client_id)
    client_oid = parse_object_id(client_id, "clientId")

    overview = await analytics_service.get_overview(db, client_id, range_key)  # type: ignore[arg-type]
    channels = await analytics_service.get_channels(db, client_id, range_key)  # type: ignore[arg-type]
    funnel = await analytics_service.get_funnel(db, client_id, range_key)  # type: ignore[arg-type]
    sources = await analytics_service.get_sources(db, client_id, range_key)  # type: ignore[arg-type]
    timeseries = await analytics_service.get_timeseries(
        db, client_id, "revenue", range_key  # type: ignore[arg-type]
    )
    days_map = {"7d": 7, "30d": 30, "90d": 90, "6m": 180}
    attribution = await compute_attribution(
        db, client_id, model="linear", days=days_map.get(range_key, 30)
    )

    cursor = db.insights.find({"clientId": client_oid}).sort("createdAt", -1).limit(8)
    insights = await cursor.to_list(8)

    return {
        "client": client,
        "overview": overview,
        "channels": channels,
        "funnel": funnel,
        "sources": sources,
        "timeseries": timeseries,
        "insights": insights,
        "attribution": attribution,
    }


async def build_report_html(
    db: AsyncIOMotorDatabase,
    client_id: str,
    range_key: str = "30d",
    *,
    white_label: dict[str, Any] | None = None,
) -> str:
    data = await gather_report_data(db, client_id, range_key)
    client = data["client"]
    return _build_html(
        client_name=client["name"],
        industry=client.get("industry", ""),
        report_date=date.today(),
        overview=data["overview"],
        channels=data["channels"],
        funnel=data["funnel"],
        sources=data["sources"],
        timeseries=data["timeseries"],
        insights=data["insights"],
        attribution=data.get("attribution"),
        white_label=white_label,
    )


def html_to_pdf(html: str) -> bytes:
    try:
        from weasyprint import HTML  # noqa: PLC0415

        return HTML(string=html).write_pdf()
    except ImportError as exc:
        raise RuntimeError(
            "WeasyPrint is not installed. Run: pip install weasyprint"
        ) from exc
    except OSError:
        return _minimal_text_pdf(_strip_html(html))


def _strip_html(html: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>[\s\S]*?</\1>", "", html, flags=re.I)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</?(p|div|h[1-6]|li|tr)[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _minimal_text_pdf(text: str, *, max_lines: int = 80) -> bytes:
    """Fallback PDF when WeasyPrint system libraries are unavailable."""
    lines = text.split("\n")[:max_lines]
    content_lines = ["BT", "/F1 10 Tf", "50 750 Td", "14 TL"]
    for i, line in enumerate(lines):
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if len(safe) > 100:
            safe = safe[:97] + "..."
        prefix = "T* " if i else ""
        content_lines.append(f"{prefix}({safe}) Tj")
    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1", errors="replace")
    objects: list[bytes] = []
    objects.append(b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n")
    objects.append(b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n")
    objects.append(
        b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n"
    )
    objects.append(
        f"4 0 obj<< /Length {len(stream)} >>stream\n".encode()
        + stream
        + b"\nendstream\nendobj\n"
    )
    objects.append(
        b"5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n"
    )
    header = b"%PDF-1.4\n"
    body = b""
    offsets = [0]
    for obj in objects:
        offsets.append(len(header) + len(body))
        body += obj
    xref_offset = len(header) + len(body)
    xref = f"xref\n0 {len(offsets)}\n0000000000 65535 f \n"
    for off in offsets[1:]:
        xref += f"{off:010d} 00000 n \n"
    trailer = (
        f"trailer<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF"
    )
    return header + body + xref.encode() + trailer.encode()
