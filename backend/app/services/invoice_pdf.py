"""Invoice PDF generation."""

from __future__ import annotations

from datetime import datetime
from html import escape

from app.services.report import html_to_pdf


def _inr(value: float, currency: str = "INR") -> str:
    sym = "₹" if currency == "INR" else currency + " "
    return f"{sym}{value:,.2f}"


def build_invoice_html(
    *,
    doc_type: str,
    number: str,
    business_name: str,
    contact_name: str,
    items: list[dict],
    subtotal: float,
    tax: float,
    tax_rate: float,
    amount: float,
    currency: str,
    due_or_valid: datetime,
    notes: str = "",
    status: str = "",
    logo_url: str = "",
    accent_color: str = "#2a6bff",
    footer_product: str = "",
    footer_support: str = "",
) -> str:
    rows = ""
    for item in items:
        rows += f"""
        <tr>
          <td>{escape(str(item.get('description', '')))}</td>
          <td style="text-align:right">{item.get('quantity', 1)}</td>
          <td style="text-align:right">{_inr(float(item.get('rate', 0)), currency)}</td>
          <td style="text-align:right">{_inr(float(item.get('amount', 0)), currency)}</td>
        </tr>"""

    date_label = "Due date" if doc_type == "Invoice" else "Valid until"
    date_str = due_or_valid.strftime("%d %b %Y") if due_or_valid else "—"
    accent = escape(accent_color)
    logo_block = ""
    if logo_url:
        logo_block = f'<img src="{escape(logo_url)}" alt="" style="max-height:48px;margin-bottom:12px;" />'

    footer = ""
    if footer_product or footer_support:
        parts = [escape(footer_product)] if footer_product else []
        if footer_support:
            parts.append(f"Support: {escape(footer_support)}")
        footer = f'<p class="meta" style="margin-top:32px;text-align:center;">{" · ".join(parts)}</p>'

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
  body {{ font-family: Helvetica, Arial, sans-serif; color: #1a1a2e; margin: 40px; }}
  h1 {{ color: {accent}; margin-bottom: 4px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 24px; }}
  th, td {{ border-bottom: 1px solid #e0e0e0; padding: 8px; text-align: left; }}
  th {{ background: #f5f7ff; font-size: 12px; text-transform: uppercase; }}
  .totals {{ margin-top: 16px; width: 280px; margin-left: auto; }}
  .totals td {{ border: none; padding: 4px 8px; }}
  .total-row {{ font-weight: bold; font-size: 16px; }}
  .meta {{ color: #666; font-size: 13px; }}
</style></head><body>
  {logo_block}
  <h1>{escape(doc_type)}</h1>
  <p class="meta">{escape(number)} · {escape(status.title()) if status else ''}</p>
  <p><strong>{escape(business_name)}</strong><br/>Bill to: {escape(contact_name)}</p>
  <p class="meta">{date_label}: {date_str}</p>
  <table>
    <thead><tr><th>Description</th><th>Qty</th><th>Rate</th><th>Amount</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  <table class="totals">
    <tr><td>Subtotal</td><td style="text-align:right">{_inr(subtotal, currency)}</td></tr>
    <tr><td>GST ({tax_rate:g}%)</td><td style="text-align:right">{_inr(tax, currency)}</td></tr>
    <tr class="total-row"><td>Total</td><td style="text-align:right">{_inr(amount, currency)}</td></tr>
  </table>
  {f'<p class="meta" style="margin-top:24px">{escape(notes)}</p>' if notes else ''}
  {footer}
</body></html>"""


def invoice_to_pdf(**kwargs) -> bytes:
    return html_to_pdf(build_invoice_html(**kwargs))
