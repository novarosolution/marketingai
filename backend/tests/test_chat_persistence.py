"""Chat persistence — user messages saved even when AI fails."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId

from app.models.ai import ChatRequest
from app.services.ai_service import AIServiceError
from tests.conftest import TEST_CLIENT_ID


@pytest.mark.asyncio
async def test_chat_stream_saves_user_message_before_ai():
    from app.routers.ai import chat

    conv_id = ObjectId()
    mock_db = MagicMock()
    mock_db.conversations.insert_one = AsyncMock(
        return_value=MagicMock(inserted_id=conv_id)
    )
    mock_db.conversations.find_one = AsyncMock(
        side_effect=[
            {"_id": conv_id, "userId": TEST_CLIENT_ID, "messages": [], "title": "hi"},
            {"_id": conv_id, "userId": TEST_CLIENT_ID, "messages": [], "title": "hi"},
        ]
    )
    persist_calls: list[list] = []

    async def capture_update(filter_doc, update_doc, **kwargs):
        persist_calls.append(update_doc.get("$set", {}).get("messages", []))

    mock_db.conversations.update_one = AsyncMock(side_effect=capture_update)

    user = {"_id": TEST_CLIENT_ID, "teamId": TEST_CLIENT_ID, "role": "founder"}

    with patch("app.services.ai_usage.enforce_ai_limits", new_callable=AsyncMock), patch(
        "app.services.ai_settings_service.get_team_ai_settings",
        new_callable=AsyncMock,
    ) as settings_mock, patch(
        "app.routers.ai._prepare_chat_memory",
        new_callable=AsyncMock,
        return_value=("", [], None, []),
    ), patch(
        "app.services.ai_client_context.prepare_client_ai", new_callable=AsyncMock
    ), patch(
        "app.services.ai_providers.bedrock.BedrockProvider"
    ) as bedrock_cls, patch(
        "app.services.ai_service.stream_claude"
    ) as stream_mock, patch(
        "app.services.ai_providers.registry.generate_chat_text", new_callable=AsyncMock
    ) as chat_mock, patch(
        "app.services.ai_usage.log_ai_call", new_callable=AsyncMock
    ), patch(
        "app.services.orchestrator.stream_orchestrator",
    ) as orch_mock:
        from app.models.ai_settings import AISettings

        async def fake_orch(*args, **kwargs):
            yield {"text": "Groq reply"}
            yield {"aiTrace": {"finalProvider": "groq", "finalModel": "llama"}}
            yield {
                "result": MagicMock(
                    trace={}, tools_used=[], proposed_actions=[], retrieval_items=[]
                )
            }

        orch_mock.side_effect = fake_orch
        settings_mock.return_value = AISettings()
        bedrock_cls.return_value.is_available.return_value = False
        stream_mock.side_effect = AIServiceError("invalid key", status_code=401)

        from app.services.ai_providers.base import TextGenerateResult

        chat_mock.return_value = TextGenerateResult(
            text="Groq reply",
            provider="groq",
            model="llama",
            input_tokens=1,
            output_tokens=2,
        )

        payload = ChatRequest(message="hello there", stream=True)
        response = await chat(payload, _user=user, db=mock_db)

        body = b""
        async for chunk in response.body_iterator:
            body += chunk.encode() if isinstance(chunk, str) else chunk

    assert mock_db.conversations.update_one.await_count >= 2
    first_save = persist_calls[0]
    assert any(m.get("role") == "user" and m.get("content") == "hello there" for m in first_save)
    assert b"Groq reply" in body or b"groq" in body.lower()
