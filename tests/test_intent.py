import pytest
import json
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from app.intent import parse_intent

MOCK_RESPONSE_TUESDAY = {
    "dates": ["20260519"],
    "time_range": {"start": "0600", "end": "1200"}
}


@pytest.mark.asyncio
async def test_parse_intent_sends_correct_contract():
    mock_msg = SimpleNamespace(
        # parse_intent prepends "{" to the response, so mock text omits the leading "{"
        content=[SimpleNamespace(text=json.dumps(MOCK_RESPONSE_TUESDAY)[1:])]
    )

    with patch("app.intent.client") as mock_client:
        mock_client.messages.create = AsyncMock(return_value=mock_msg)
        result = await parse_intent("Tuesday morning")

        assert result["dates"] == ["20260519"]
        assert result["time_range"]["start"] == "0600"
        assert "_parse_failed" not in result

        call_args = mock_client.messages.create.call_args
        assert call_args.kwargs["model"] == "claude-haiku-4-5-20251001"
        assert call_args.kwargs["max_tokens"] == 512
        system_prompt = call_args.kwargs["system"]
        assert "YYYYMMDD" in system_prompt
        assert date.today().isoformat() in system_prompt
        user_msg = call_args.kwargs["messages"][0]["content"]
        assert "Tuesday morning" in user_msg
        assert date.today().strftime("%A") in user_msg


@pytest.mark.asyncio
async def test_parse_intent_handles_json_error():
    mock_msg = SimpleNamespace(
        content=[SimpleNamespace(text="Here is the JSON: {invalid}")]
    )

    with patch("app.intent.client") as mock_client:
        mock_client.messages.create = AsyncMock(return_value=mock_msg)
        result = await parse_intent("Tuesday morning")

    assert result["_parse_failed"] is True
    assert result["dates"] == []
