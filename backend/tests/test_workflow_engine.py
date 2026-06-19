"""Unit tests for workflow engine helpers and step execution."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.workflow_engine import (
    parse_delay,
    trigger_matches,
    _eval_condition,
    _personalize,
)


def test_parse_delay_hours():
    assert parse_delay("2h") == timedelta(hours=2)


def test_parse_delay_minutes():
    assert parse_delay("30m") == timedelta(minutes=30)


def test_parse_delay_days():
    assert parse_delay("1d") == timedelta(days=1)


def test_parse_delay_fallback():
    assert parse_delay("invalid") == timedelta(hours=1)


def test_trigger_new_contact():
    assert trigger_matches({"type": "new_contact", "config": {}}, {}) is True


def test_trigger_tag_added():
    t = {"type": "tag_added", "config": {"tag": "vip"}}
    assert trigger_matches(t, {"tags": ["vip"]}) is True
    assert trigger_matches(t, {"tags": ["other"]}) is False


def test_trigger_form_submit():
    t = {"type": "form_submit", "config": {"formId": "abc"}}
    assert trigger_matches(t, {"formId": "abc"}) is True
    assert trigger_matches(t, {"formId": "xyz"}) is False


def test_eval_condition_field_equals():
    contact = {"stage": "lead", "score": 10}
    assert _eval_condition(contact, {"field": "stage", "op": "eq", "value": "lead"}) is True
    assert _eval_condition(contact, {"field": "stage", "op": "eq", "value": "won"}) is False


def test_personalize_tokens():
    text = "Hi {{first_name}}, email {{email}}"
    out = _personalize(text, {"name": "Priya Sharma", "email": "p@test.in"})
    assert "Priya" in out
    assert "p@test.in" in out


@pytest.mark.asyncio
async def test_execute_action_add_tag():
    from app.services.workflow_engine import execute_action

    db = MagicMock()
    db.contacts = MagicMock()
    db.contacts.update_one = AsyncMock()
    db.workflow_enrollments = MagicMock()
    db.workflow_enrollments.update_one = AsyncMock()
    contact_id = "507f1f77bcf86cd799439011"
    with patch(
        "app.services.workflow_engine.get_doc_or_404",
        new_callable=AsyncMock,
        return_value={"_id": contact_id, "tags": []},
    ):
        await execute_action(
            db,
            client_id="507f1f77bcf86cd799439012",
            contact_id=contact_id,
            config={"action": "add_tag", "tag": "nurture"},
            enrollment_id="507f1f77bcf86cd799439013",
        )
    db.contacts.update_one.assert_called_once()


@pytest.mark.asyncio
async def test_run_workflow_worker_empty():
    from app.services.workflow_engine import run_workflow_worker

    with (
        patch(
            "app.services.workflow_engine.process_due_enrollments",
            new_callable=AsyncMock,
            return_value=0,
        ),
        patch(
            "app.services.workflow_engine.process_datetime_triggers",
            new_callable=AsyncMock,
            return_value=0,
        ),
    ):
        db = MagicMock()
        result = await run_workflow_worker(db)
    assert result == {"resumed": 0, "scheduled": 0}
