"""Report service tests."""

import sys
from unittest.mock import MagicMock, patch

import pytest

from app.services.agency_branding_service import default_product_name
from app.services.report import _build_html, html_to_pdf


def test_build_html_contains_client_name():
    html = _build_html(
        client_name="Sahaj Clinic",
        industry="Healthcare",
        report_date=__import__("datetime").date(2026, 6, 15),
        overview={
            "kpis": {
                "roas": 2.5,
                "leads": 50,
                "conversionRate": 15.0,
                "revenue": 100000,
                "spend": 40000,
            },
            "deltas": {
                "roas": 1.0,
                "leads": 5.0,
                "conversionRate": 0.5,
                "revenue": 8.0,
                "spend": -2.0,
            },
        },
        channels={
            "channels": [
                {
                    "channel": "meta",
                    "spend": 20000,
                    "revenue": 60000,
                    "roas": 3.0,
                    "leads": 30,
                }
            ]
        },
        funnel={"funnel": [{"stage": "reach", "value": 5000, "rate": 100.0}]},
        sources={"sources": [{"source": "instagram", "clicks": 200, "share": 50.0}]},
        timeseries={"series": [{"date": "2026-06-01", "value": 5000}]},
        insights=[{"type": "good", "text": "ROAS is trending up."}],
    )
    assert "Sahaj Clinic" in html
    assert "ROAS is trending up" in html
    assert default_product_name() in html


def test_html_to_pdf():
    mock_html_cls = MagicMock()
    mock_html_cls.return_value.write_pdf.return_value = b"%PDF-fake"
    fake_module = MagicMock()
    fake_module.HTML = mock_html_cls
    with patch.dict(sys.modules, {"weasyprint": fake_module}):
        result = html_to_pdf("<html><body>test</body></html>")
    assert result == b"%PDF-fake"
    mock_html_cls.assert_called_once()
