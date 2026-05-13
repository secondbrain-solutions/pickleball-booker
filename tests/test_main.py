import pytest
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient, ASGITransport
from app.main import app

MOCK_INTENT = {
    "dates": ["20260519"],
    "time_range": {"start": "0600", "end": "1200"}
}

MOCK_INTENT_FAILED = {
    "dates": [],
    "time_range": {"start": "0600", "end": "2200"},
    "_parse_failed": True
}

MOCK_SLOTS = [
    {"court": "Pickleball 1", "time": "8:00am",
     "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=abc&d=20260519&t=0800&cm=true"},
]


@pytest.mark.asyncio
async def test_chat_returns_message():
    with patch("app.main.parse_intent", new_callable=AsyncMock, return_value=MOCK_INTENT), \
         patch("app.main.fetch_availability", new_callable=AsyncMock, return_value=MOCK_SLOTS):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await ac.post("/chat", json={"message": "Tuesday morning"})
        assert resp.status_code == 200
        data = resp.json()
        assert "response" in data
        assert "Pickleball 1" in data["response"]


@pytest.mark.asyncio
async def test_chat_empty_message():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.post("/chat", json={"message": ""})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_chat_parse_failure_returns_helpful_message():
    with patch("app.main.parse_intent", new_callable=AsyncMock, return_value=MOCK_INTENT_FAILED):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await ac.post("/chat", json={"message": "asdfghjkl"})
        assert resp.status_code == 200
        data = resp.json()
        assert "didn't quite catch" in data["response"].lower() or "try something like" in data["response"].lower()
