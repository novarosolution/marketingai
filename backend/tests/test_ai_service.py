"""AI service unit tests with mocked Anthropic client."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.services.ai_service import AIServiceError, call_claude, extract_json


def _mock_response(text: str) -> MagicMock:
    block = MagicMock()
    block.text = text
    resp = MagicMock()
    resp.content = [block]
    return resp


@patch("app.services.ai_service._get_client")
def test_call_claude_returns_text(mock_get_client):
    client = MagicMock()
    client.messages.create.return_value = _mock_response("Hello from Claude")
    mock_get_client.return_value = client

    result = call_claude([{"role": "user", "content": "Hi"}])
    assert result == "Hello from Claude"
    client.messages.create.assert_called_once()


@patch("app.services.ai_service._get_client")
def test_call_claude_empty_response_raises(mock_get_client):
    client = MagicMock()
    client.messages.create.return_value = MagicMock(content=[])
    mock_get_client.return_value = client

    with pytest.raises(AIServiceError, match="empty"):
        call_claude([{"role": "user", "content": "Hi"}])


def test_extract_json_from_fence():
    text = 'Here is data:\n```json\n{"key": "value"}\n```'
    assert extract_json(text) == {"key": "value"}


def test_extract_json_raw_object():
    text = 'Some text {"a": 1, "b": 2} trailing'
    assert extract_json(text) == {"a": 1, "b": 2}


def test_extract_json_invalid_raises():
    with pytest.raises(AIServiceError, match="invalid JSON"):
        extract_json("not json at all")
