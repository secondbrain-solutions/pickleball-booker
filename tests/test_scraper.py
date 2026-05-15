import pytest
import httpx
from app.scraper import parse_availability_html, fetch_availability, _cache

SAMPLE_HTML = """
<table>
<thead><tr>
<th class="v4-time-col">Time</th>
<th class="v4-court-col">Pickleball 1</th>
<th class="v4-court-col">Pickleball 2</th>
</tr></thead>
<tbody>
<tr>
<td class="v4-time-col">6:00am</td>
<td class="v4-court-col">
<a href="/booking/request?v=willis-park-pickleball&id=abc123&d=20260514&t=0600&cm=true">6:00am</a>
</td>
<td class="v4-court-col">Booked</td>
</tr>
<tr>
<td class="v4-time-col">6:30am</td>
<td class="v4-court-col">
<a href="/booking/request?v=willis-park-pickleball&id=abc123&d=20260514&t=0630&cm=true">6:30am</a>
</td>
<td class="v4-court-col">
<a href="/booking/request?v=willis-park-pickleball&id=def456&d=20260514&t=0630&cm=true">6:30am</a>
</td>
</tr>
</tbody>
</table>
"""


def test_parse_finds_available_slots():
    slots = parse_availability_html(SAMPLE_HTML)
    assert len(slots) == 3


def test_parse_extracts_court_name():
    slots = parse_availability_html(SAMPLE_HTML)
    assert slots[0]["court"] == "Pickleball 1"


def test_parse_extracts_time():
    slots = parse_availability_html(SAMPLE_HTML)
    assert slots[0]["time"] == "6:00am"


def test_parse_extracts_booking_url():
    slots = parse_availability_html(SAMPLE_HTML)
    assert "booking/request" in slots[0]["booking_url"]
    assert slots[0]["booking_url"].startswith("https://www.tennisvenues.com.au")


EMPTY_TIME_HTML = """
<table>
<thead><tr><th class="v4-time-col">Time</th><th class="v4-court-col">Pickleball 1</th></tr></thead>
<tbody>
<tr>
<td class="v4-time-col">7:00am</td>
<td class="v4-court-col"><a href="/booking/request?v=test&id=real&t=0700">7:00am</a></td>
</tr>
<tr>
<td class="v4-time-col"></td>
<td class="v4-court-col"><a href="/booking/request?v=test&id=mystery&t=0730">junk</a></td>
</tr>
</tbody>
</table>
"""


def test_parse_skips_slots_with_empty_time():
    slots = parse_availability_html(EMPTY_TIME_HTML)
    assert len(slots) == 1
    assert slots[0]["time"] == "7:00am"


MINIMAL_HTML = """
<table>
<thead><tr><th class="v4-time-col">Time</th><th class="v4-court-col">Court 1</th></tr></thead>
<tbody><tr>
<td class="v4-time-col">8:00am</td>
<td class="v4-court-col"><a href="/booking/request?v=test&id=x&d=20260519&t=0800&cm=true">8:00am</a></td>
</tr></tbody>
</table>
"""


@pytest.mark.asyncio
async def test_fetch_availability_sends_correct_params():
    async def mock_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["date"] == "20260519"
        assert request.url.params["client_id"] == "willis-park-pickleball"
        assert request.url.params["venue_id"] == "17"
        assert request.url.params["view"] == "v4"
        return httpx.Response(200, text=MINIMAL_HTML)

    _cache.clear()
    transport = httpx.MockTransport(mock_handler)
    import app.scraper as scraper_mod
    original = httpx.AsyncClient

    class MockClient(httpx.AsyncClient):
        def __init__(self, **kwargs):
            kwargs["transport"] = transport
            super().__init__(**kwargs)

    httpx.AsyncClient = MockClient
    try:
        slots = await fetch_availability("20260519")
        assert len(slots) == 1
        assert slots[0]["court"] == "Court 1"
    finally:
        httpx.AsyncClient = original
        _cache.clear()
