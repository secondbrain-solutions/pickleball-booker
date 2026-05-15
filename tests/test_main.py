import pytest
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient, ASGITransport
from app.main import app

MOCK_INTENT = {
    "dates": ["20260519"],
    "time_range": {"start": "0600", "end": "1200"},
    "specific_time": False,
    "specific_court": None,
}

MOCK_INTENT_FAILED = {
    "dates": [],
    "time_range": {"start": "0600", "end": "2200"},
    "_parse_failed": True
}

MOCK_INTENT_SPECIFIC = {
    "dates": ["20260519"],
    "time_range": {"start": "0800", "end": "0900"},
    "specific_time": True,
    "specific_court": 3,
}

MOCK_SLOTS = [
    {"court": "Pickleball 1", "time": "8:00am",
     "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=abc&d=20260519&t=0800&cm=true"},
]

MOCK_SLOTS_MULTI = [
    {"court": "Pickleball 1", "time": "8:00am",
     "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=aaa&d=20260519&t=0800&cm=true"},
    {"court": "Pickleball 3", "time": "8:00am",
     "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=ccc&d=20260519&t=0800&cm=true"},
]

# Court 3 NOT free at 8am, but free at 9am and 10am. Other courts free at 8am.
MOCK_SLOTS_COURT3_OTHER_TIMES = [
    {"court": "Pickleball 1", "time": "8:00am",
     "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=p1-0800&d=20260519&t=0800&cm=true"},
    {"court": "Pickleball 3", "time": "9:00am",
     "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=p3-0900&d=20260519&t=0900&cm=true"},
    {"court": "Pickleball 3", "time": "10:00am",
     "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=p3-1000&d=20260519&t=1000&cm=true"},
]

# Court 3 fully absent; other courts free near 8am, plus one far away (5pm).
MOCK_SLOTS_COURT3_ABSENT = [
    {"court": "Pickleball 1", "time": "7:00am",
     "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=p1-0700&d=20260519&t=0700&cm=true"},
    {"court": "Pickleball 2", "time": "9:00am",
     "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=p2-0900&d=20260519&t=0900&cm=true"},
    {"court": "Pickleball 5", "time": "10:00am",
     "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=p5-1000&d=20260519&t=1000&cm=true"},
    {"court": "Pickleball 1", "time": "5:00pm",
     "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=p1-1700&d=20260519&t=1700&cm=true"},
]


@pytest.mark.asyncio
async def test_chat_returns_message():
    with patch("app.main.parse_intent", return_value=MOCK_INTENT), \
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
    with patch("app.main.parse_intent", return_value=MOCK_INTENT_FAILED):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await ac.post("/chat", json={"message": "asdfghjkl"})
        assert resp.status_code == 200
        data = resp.json()
        assert "didn't quite catch" in data["response"].lower() or "try something like" in data["response"].lower()


@pytest.mark.asyncio
async def test_chat_direct_booking_single_match():
    """When user is fully specific and exactly one slot matches, return booking_url for auto-redirect."""
    with patch("app.main.parse_intent", return_value=MOCK_INTENT_SPECIFIC), \
         patch("app.main.fetch_availability", new_callable=AsyncMock, return_value=MOCK_SLOTS_MULTI):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await ac.post("/chat", json={"message": "Tuesday 8am court 3"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["booking_url"] is not None
        assert "id=ccc" in data["booking_url"]
        assert "Pickleball 3" in data["response"]
        assert "Pickleball 1" not in data["response"]


@pytest.mark.asyncio
async def test_chat_specific_request_no_match_shows_alternatives():
    """When specific court+time not available, show all courts around the requested time."""
    with patch("app.main.parse_intent", return_value=MOCK_INTENT_SPECIFIC), \
         patch("app.main.fetch_availability", new_callable=AsyncMock, return_value=MOCK_SLOTS_COURT3_OTHER_TIMES):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await ac.post("/chat", json={"message": "Tuesday 8am court 3"})
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("booking_url") is None
        # All nearby slots shown — including other courts at 8am and court 3 at other times
        assert "Pickleball 1" in data["response"]
        assert "9:00am" in data["response"]
        assert "10:00am" in data["response"]


@pytest.mark.asyncio
async def test_chat_specific_court_absent_shows_other_courts_around_time():
    """When specific court has zero slots that day, show all courts near requested time."""
    with patch("app.main.parse_intent", return_value=MOCK_INTENT_SPECIFIC), \
         patch("app.main.fetch_availability", new_callable=AsyncMock, return_value=MOCK_SLOTS_COURT3_ABSENT):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await ac.post("/chat", json={"message": "Tuesday 8am court 3"})
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("booking_url") is None
        # Other courts within ±2 hours of 8am show up
        assert "Pickleball 1" in data["response"]
        assert "Pickleball 2" in data["response"]
        assert "Pickleball 5" in data["response"]
        # The 5pm slot is too far away to be included
        assert "5:00pm" not in data["response"]
        # Mentions that court 3 isn't free
        assert "court 3" in data["response"].lower()


@pytest.mark.asyncio
async def test_chat_specific_nothing_available_anywhere():
    """When literally nothing is available, fall through to a polite no-result message."""
    with patch("app.main.parse_intent", return_value=MOCK_INTENT_SPECIFIC), \
         patch("app.main.fetch_availability", new_callable=AsyncMock, return_value=[]):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await ac.post("/chat", json={"message": "Tuesday 8am court 3"})
        assert resp.status_code == 200
        data = resp.json()
        assert "no courts available" in data["response"].lower() or "different day" in data["response"].lower()
