# Pickleball Booking Assistant — Implementation Plan

> **Note:** Use the `superpowers:executing-plans` skill when implementing this plan.

**Goal:** A chat-style web app where users type natural language like "Tuesday morning" and get back available pickleball court slots at Willis Park with one-tap booking links.

**Architecture:** FastAPI backend with three layers — Claude Haiku parses natural language into dates/times, an HTTP client hits the tennisvenues.com.au AJAX API to fetch availability, and a formatter returns friendly chat responses. Vanilla HTML/JS chat frontend. Hosted on Render free tier.

**Tech Stack:** Python 3.12, FastAPI, httpx, anthropic SDK (Haiku), cachetools, vanilla HTML/CSS/JS, Render

---

## Project Structure

```
pickleball-booker/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app + routes
│   ├── scraper.py            # Fetch availability from tennisvenues API
│   ├── intent.py             # Claude Haiku NLP intent parsing
│   └── formatter.py          # Format results as chat messages
├── static/
│   └── index.html            # Chat UI (single file, inline CSS/JS)
├── tests/
│   ├── __init__.py
│   ├── test_scraper.py
│   ├── test_intent.py
│   └── test_formatter.py
├── pyproject.toml
├── requirements.txt
├── render.yaml               # Render deployment config
├── .env.example
├── .gitignore
└── docs/
    └── plans/
        └── 2026-05-13-pickleball-booking-assistant.md
```

---

## Key API Discovery

The tennisvenues.com.au site exposes an AJAX endpoint that returns HTML fragments with availability data. No scraping of the full page needed.

**Endpoint:**
```
GET https://www.tennisvenues.com.au/booking/willis-park-pickleball/fetch-booking-data
```

**Parameters:**
- `client_id=willis-park-pickleball`
- `venue_id=17`
- `resource_id=` (empty = all courts)
- `date=YYYYMMDD`
- `view=v4`

**Response:** HTML table fragment. Available slots are `<a>` tags, unavailable slots are plain text.

**Booking URL pattern:**
```
https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id={court_id}&d={YYYYMMDD}&t={HHMM}&cm=true
```

**Courts:** Pickleball 1-8, each with a unique ID.

**Time slots:** 6:00am to 11:00pm in 30-minute intervals.

---

### Task 1: Project Scaffolding

**Files:**
- Create: `requirements.txt`
- Create: `pyproject.toml`
- Create: `app/__init__.py`
- Create: `app/main.py`
- Create: `.env.example`
- Create: `.gitignore`
- Create: `tests/__init__.py`

**Step 1: Initialise the project**

```bash
cd ~/Documents/pickleball-booker
git init
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
```

**Step 2: Create requirements.txt**

```
fastapi==0.115.0
uvicorn[standard]==0.30.0
httpx==0.27.0
anthropic>=0.40,<1.0
beautifulsoup4==4.12.3
cachetools==5.5.0
python-dotenv==1.0.1
pytest==8.3.0
pytest-asyncio==0.24.0
```

**Step 3: Create pyproject.toml**

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
```

**Step 4: Create .env.example**

```
ANTHROPIC_API_KEY=your-key-here
```

**Step 5: Create .gitignore**

```
__pycache__/
.env
.venv/
*.pyc
```

**Step 6: Create app/__init__.py and tests/__init__.py**

Empty files.

**Step 7: Create app/main.py (minimal)**

```python
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

app = FastAPI()

@app.get("/health")
async def health():
    return {"status": "ok"}

app.mount("/", StaticFiles(directory="static", html=True), name="static")
```

**Step 8: Verify it runs**

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
# Visit http://localhost:8000/health — expect {"status": "ok"}
```

**Step 9: Commit**

```bash
git add -A
git commit -m "chore: project scaffolding with FastAPI"
```

---

### Task 2: Scraper — Fetch Availability

**Files:**
- Create: `app/scraper.py`
- Create: `tests/test_scraper.py`

**Step 1: Write the failing test**

Create `tests/test_scraper.py`:

```python
import pytest
from app.scraper import parse_availability_html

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
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/test_scraper.py -v
```
Expected: FAIL — `cannot import name 'parse_availability_html'`

**Step 3: Write minimal implementation**

Create `app/scraper.py`:

```python
import httpx
from bs4 import BeautifulSoup
from cachetools import TTLCache

BASE_URL = "https://www.tennisvenues.com.au"
FETCH_URL = f"{BASE_URL}/booking/willis-park-pickleball/fetch-booking-data"

_cache: TTLCache = TTLCache(maxsize=64, ttl=60)


def parse_availability_html(html: str) -> list[dict]:
    """Parse the booking grid HTML and return available slots."""
    soup = BeautifulSoup(html, "html.parser")

    headers = soup.select("th.v4-court-col")
    court_names = [h.get_text(strip=True) for h in headers]

    slots = []
    for row in soup.select("tbody tr"):
        time_cell = row.select_one("td.v4-time-col")
        if not time_cell:
            continue
        time_str = time_cell.get_text(strip=True)

        court_cells = row.select("td.v4-court-col")
        for i, cell in enumerate(court_cells):
            link = cell.find("a")
            if not link:
                continue
            href = link.get("href", "")
            court_name = court_names[i] if i < len(court_names) else f"Court {i+1}"
            slots.append({
                "court": court_name,
                "time": time_str,
                "booking_url": f"{BASE_URL}{href}" if href.startswith("/") else href,
            })

    return slots


async def fetch_availability(date_str: str) -> list[dict]:
    """Fetch availability from the tennisvenues API for a given date (YYYYMMDD)."""
    if date_str in _cache:
        return _cache[date_str]

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(10.0, connect=5.0),
        headers={"User-Agent": "PickleballBooker/1.0"},
    ) as client:
        resp = await client.get(FETCH_URL, params={
            "client_id": "willis-park-pickleball",
            "venue_id": "17",
            "resource_id": "",
            "date": date_str,
            "view": "v4",
        })
        resp.raise_for_status()

    slots = parse_availability_html(resp.text)
    _cache[date_str] = slots
    return slots
```

**Step 4: Run tests to verify they pass**

```bash
pytest tests/test_scraper.py -v
```
Expected: All 4 tests PASS

**Step 5: Write test for fetch_availability HTTP layer**

Add to `tests/test_scraper.py`:

```python
import httpx
from app.scraper import fetch_availability, _cache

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
    # Patch httpx.AsyncClient to use mock transport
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
```

**Step 6: Run all scraper tests**

```bash
pytest tests/test_scraper.py -v
```
Expected: All 5 tests PASS

**Step 7: Commit**

```bash
git add app/scraper.py tests/test_scraper.py
git commit -m "feat: scraper to parse tennisvenues availability grid"
```

---

### Task 3: Intent Parser — Natural Language to Search Params

**Files:**
- Create: `app/intent.py`
- Create: `tests/test_intent.py`

**Step 1: Write the failing test**

Create `tests/test_intent.py`:

```python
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
        content=[SimpleNamespace(text=json.dumps(MOCK_RESPONSE_TUESDAY))]
    )

    with patch("app.intent.client") as mock_client:
        mock_client.messages.create = AsyncMock(return_value=mock_msg)
        await parse_intent("Tuesday morning")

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
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/test_intent.py -v
```
Expected: FAIL — `cannot import name 'parse_intent'`

**Step 3: Write minimal implementation**

Create `app/intent.py`:

```python
import json
import logging
from datetime import date
from anthropic import AsyncAnthropic

logger = logging.getLogger(__name__)

client = AsyncAnthropic()

SYSTEM_PROMPT = """You convert natural language booking requests into structured search parameters.

Today's date: {today} ({weekday})

Return ONLY valid JSON with this structure:
{{
  "dates": ["YYYYMMDD", ...],
  "time_range": {{"start": "HHMM", "end": "HHMM"}}
}}

Rules:
- "morning" = 0600-1200
- "afternoon" or "arvo" = 1200-1700
- "evening" = 1700-2200
- "any time" = 0600-2200
- If a specific time like "6pm" is given, use a 2-hour window: 1700-1900
- "this weekend" = the coming Saturday and Sunday
- "next week" = Monday to Friday of next week
- If the named weekday is today, assume the user means today unless they say "next"
- Always return future dates (never past)
- Maximum 7 dates in a single query
- Return ONLY the JSON, no other text
"""


async def parse_intent(user_message: str) -> dict:
    """Use Claude Haiku to parse natural language into search params."""
    today_dt = date.today()
    today = today_dt.isoformat()
    weekday = today_dt.strftime("%A")

    response = await client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=512,
        system=SYSTEM_PROMPT.format(today=today, weekday=weekday),
        messages=[
            {
                "role": "user",
                "content": f"Today is {weekday}, {today}. Parse this booking request: {user_message}",
            },
            {
                "role": "assistant",
                "content": "{",
            },
        ],
    )

    text = "{" + response.content[0].text
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        logger.warning("intent parser returned non-JSON: %r", text[:200])
        return {"dates": [], "time_range": {"start": "0600", "end": "2200"}, "_parse_failed": True}
```

**Step 4: Run tests to verify they pass**

```bash
pytest tests/test_intent.py -v
```
Expected: All 2 tests PASS

**Step 5: Commit**

```bash
git add app/intent.py tests/test_intent.py
git commit -m "feat: intent parser using Claude Haiku for NLP"
```

---

### Task 4: Formatter — Friendly Chat Responses

**Files:**
- Create: `app/formatter.py`
- Create: `tests/test_formatter.py`

**Step 1: Write the failing test**

Create `tests/test_formatter.py`:

```python
from app.formatter import format_results


def test_format_with_results():
    slots = [
        {"court": "Pickleball 1", "time": "8:00am",
         "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=abc&d=20260519&t=0800&cm=true"},
        {"court": "Pickleball 2", "time": "8:00am",
         "booking_url": "https://www.tennisvenues.com.au/booking/request?v=willis-park-pickleball&id=def&d=20260519&t=0800&cm=true"},
    ]
    result = format_results(slots, "Tuesday 19 May")
    assert "Pickleball 1" in result
    assert "8:00am" in result
    assert "https://" in result


def test_format_no_results():
    result = format_results([], "Tuesday 19 May")
    assert "nothing available" in result.lower()


def test_format_groups_by_time():
    slots = [
        {"court": "Pickleball 1", "time": "8:00am",
         "booking_url": "https://example.com/1"},
        {"court": "Pickleball 2", "time": "8:00am",
         "booking_url": "https://example.com/2"},
        {"court": "Pickleball 1", "time": "9:00am",
         "booking_url": "https://example.com/3"},
    ]
    result = format_results(slots, "Tuesday 19 May")
    pos_8 = result.index("8:00am")
    pos_9 = result.index("9:00am")
    assert pos_8 < pos_9
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/test_formatter.py -v
```
Expected: FAIL — `cannot import name 'format_results'`

**Step 3: Write minimal implementation**

Create `app/formatter.py`:

```python
from itertools import groupby


def format_results(slots: list[dict], date_label: str) -> str:
    """Format availability slots into a friendly chat message."""
    if not slots:
        return f"Nothing available for {date_label}. Try a different day or time?"

    lines = [f"Here's what's available for **{date_label}**:\n"]

    sorted_slots = sorted(slots, key=lambda s: s["time"])
    for time_str, group in groupby(sorted_slots, key=lambda s: s["time"]):
        courts = list(group)
        lines.append(f"**{time_str}**")
        for slot in courts:
            lines.append(
                f"  - {slot['court']} "
                f"[Book now]({slot['booking_url']})"
            )
        lines.append("")

    lines.append("Tap a link to complete your booking on the venue site.")
    return "\n".join(lines)
```

**Step 4: Run tests to verify they pass**

```bash
pytest tests/test_formatter.py -v
```
Expected: All 3 tests PASS

**Step 5: Commit**

```bash
git add app/formatter.py tests/test_formatter.py
git commit -m "feat: chat formatter for availability results"
```

---

### Task 5: API Endpoint — Wire It All Together

**Files:**
- Modify: `app/main.py`
- Create: `tests/test_main.py`

**Step 1: Write the failing test**

Create `tests/test_main.py`:

```python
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
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/test_main.py -v
```
Expected: FAIL — no `/chat` endpoint

**Step 3: Update app/main.py**

```python
import logging
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from app.intent import parse_intent
from app.scraper import fetch_availability
from app.formatter import format_results

logger = logging.getLogger(__name__)

app = FastAPI()


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    response: str


def _filter_by_time_range(slots: list[dict], start: str, end: str) -> list[dict]:
    """Filter slots to only those within the requested time range."""
    start_int = int(start)
    end_int = int(end)

    def in_range(slot: dict) -> bool:
        time_str = slot["time"].strip().lower()
        is_pm = "pm" in time_str
        time_str = time_str.replace("am", "").replace("pm", "")
        parts = time_str.split(":")
        hour = int(parts[0])
        minute = int(parts[1]) if len(parts) > 1 else 0
        if hour == 12:
            hour = 0 if not is_pm else 12
        elif is_pm:
            hour += 12
        slot_time = hour * 100 + minute
        return start_int <= slot_time < end_int

    return [s for s in slots if in_range(s)]


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    intent = await parse_intent(req.message)

    if intent.get("_parse_failed"):
        return ChatResponse(
            response="I didn't quite catch that. Try something like 'Tuesday morning' or 'this weekend arvo'."
        )

    logger.info("Intent parsed: dates=%s, time_range=%s", intent["dates"], intent["time_range"])

    all_slots = []
    for date_str in intent["dates"]:
        slots = await fetch_availability(date_str)
        filtered = _filter_by_time_range(
            slots,
            intent["time_range"]["start"],
            intent["time_range"]["end"],
        )
        if filtered:
            dt = datetime.strptime(date_str, "%Y%m%d")
            label = dt.strftime("%A %d %B")
            all_slots.append(format_results(filtered, label))

    logger.info("Found %d date(s) with availability", len(all_slots))

    if all_slots:
        response = "\n\n---\n\n".join(all_slots)
    else:
        response = "No courts available for those times. Try different days or a wider time range?"

    return ChatResponse(response=response)


@app.get("/health")
async def health():
    return {"status": "ok"}


app.mount("/", StaticFiles(directory="static", html=True), name="static")
```

**Step 4: Run tests to verify they pass**

```bash
pytest tests/test_main.py -v
```
Expected: All 3 tests PASS

**Step 5: Commit**

```bash
git add app/main.py tests/test_main.py
git commit -m "feat: /chat endpoint wiring intent + scraper + formatter"
```

---

### Task 6: Chat Frontend

**Files:**
- Create: `static/index.html`

**Step 1: Create the chat UI**

Create `static/index.html`:

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Pickleball Booker</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #f0f2f5;
    height: 100dvh;
    display: flex;
    flex-direction: column;
  }
  header {
    background: #1a7f37;
    color: white;
    padding: 16px;
    text-align: center;
    font-size: 18px;
    font-weight: 600;
  }
  #messages {
    flex: 1;
    overflow-y: auto;
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .msg {
    max-width: 85%;
    padding: 12px 16px;
    border-radius: 16px;
    line-height: 1.5;
    word-wrap: break-word;
  }
  .msg a {
    color: #1a7f37;
    font-weight: 600;
  }
  .user {
    align-self: flex-end;
    background: #1a7f37;
    color: white;
    border-bottom-right-radius: 4px;
  }
  .bot {
    align-self: flex-start;
    background: white;
    color: #1a1a1a;
    border-bottom-left-radius: 4px;
    box-shadow: 0 1px 2px rgba(0,0,0,0.1);
  }
  .bot.loading { color: #888; font-style: italic; }
  #input-area {
    padding: 12px 16px;
    background: white;
    border-top: 1px solid #ddd;
    display: flex;
    gap: 8px;
  }
  #input-area input {
    flex: 1;
    padding: 12px;
    border: 1px solid #ddd;
    border-radius: 24px;
    font-size: 16px;
    outline: none;
  }
  #input-area input:focus { border-color: #1a7f37; }
  #input-area button {
    padding: 12px 20px;
    background: #1a7f37;
    color: white;
    border: none;
    border-radius: 24px;
    font-size: 16px;
    cursor: pointer;
  }
  #input-area button:disabled { opacity: 0.5; cursor: not-allowed; }
</style>
</head>
<body>
<header>Pickleball Booker</header>
<div id="messages">
  <div class="msg bot">Hi! Tell me when you'd like to play and I'll find available courts. Try "Tuesday morning" or "this weekend arvo".</div>
</div>
<div id="input-area">
  <input type="text" id="msg-input" placeholder="When do you want to play?" autofocus>
  <button id="send-btn" onclick="send()">Send</button>
</div>
<script>
  const messages = document.getElementById('messages');
  const input = document.getElementById('msg-input');
  const btn = document.getElementById('send-btn');

  input.addEventListener('keydown', e => { if (e.key === 'Enter') send(); });

  function escapeHtml(s) {
    return s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  }

  function addMsg(text, cls) {
    const div = document.createElement('div');
    div.className = 'msg ' + cls;
    let html = escapeHtml(text)
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/\[(.+?)\]\((.+?)\)/g, (m, txt, url) =>
        `<a href="${url}" target="_blank" rel="noopener">${txt}</a>`)
      .replace(/\n/g, '<br>');
    div.innerHTML = html;
    messages.appendChild(div);
    messages.scrollTop = messages.scrollHeight;
    return div;
  }

  async function send() {
    const text = input.value.trim();
    if (!text) return;
    input.value = '';
    addMsg(text, 'user');
    btn.disabled = true;
    const loader = addMsg('Checking availability...', 'bot loading');
    try {
      const resp = await fetch('/chat', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({message: text})
      });
      const data = await resp.json();
      loader.remove();
      if (resp.ok) {
        addMsg(data.response, 'bot');
      } else {
        addMsg('Sorry, something went wrong. Try again?', 'bot');
      }
    } catch (err) {
      addMsg('Connection error. Please try again.', 'bot');
    } finally {
      loader.remove();
      btn.disabled = false;
      input.focus();
    }
  }
</script>
</body>
</html>
```

**Step 2: Manual test**

```bash
uvicorn app.main:app --reload
# Open http://localhost:8000 — verify chat UI loads
# Type "Tuesday morning" — verify response appears (needs ANTHROPIC_API_KEY in .env)
```

**Step 3: Commit**

```bash
git add static/index.html
git commit -m "feat: chat frontend UI"
```

---

### Task 7: Render Deployment

**Files:**
- Create: `render.yaml`

**Step 1: Create render.yaml**

```yaml
services:
  - type: web
    name: pickleball-booker
    runtime: python
    plan: free
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT
    envVars:
      - key: ANTHROPIC_API_KEY
        sync: false
```

**Step 2: Push to GitHub**

```bash
# Create repo on GitHub first (via browser or gh cli)
gh repo create pickleball-booker --public --source=. --remote=origin
git push -u origin main
```

**Step 3: Deploy on Render**

1. Go to render.com, sign up / log in
2. New > Web Service > Connect your `pickleball-booker` repo
3. Render auto-detects `render.yaml`
4. Add `ANTHROPIC_API_KEY` in the environment variables
5. Deploy

**Step 4: Verify**

- Visit the Render URL (e.g. `https://pickleball-booker.onrender.com`)
- Type "Saturday morning" — verify results appear
- Tap a booking link — verify it opens tennisvenues.com.au at the right slot

**Step 5: Share with mum**

Send her the URL. She bookmarks it on her phone. Done.

**Step 6: Commit**

```bash
git add render.yaml
git commit -m "chore: add Render deployment config"
git push
```

---

## Summary

| Task | What | Steps |
|------|------|-------|
| 1 | Project scaffolding (venv, FastAPI, deps) | 9 |
| 2 | Scraper (parse availability + HTTP test) | 7 |
| 3 | Intent parser (Claude Haiku NLP + error handling) | 5 |
| 4 | Formatter (chat-friendly output, no pricing) | 5 |
| 5 | API endpoint (wire together + parse-fail handling) | 5 |
| 6 | Chat frontend (XSS-safe, mobile-first) | 3 |
| 7 | Render deployment | 6 |

Total: 7 tasks, 40 steps. Each task is independently testable and committable.

**Cost note:** Each chat request costs ~1 Claude Haiku call (fractions of a cent). No rate limiting is implemented — this is a personal app shared by URL. If usage grows beyond family, add rate limiting via `slowapi`.

---

## Review Summary

**Reviewed**: 2026-05-13
**Reviewer**: External (no codebase access)
**Method**: /challenge-review adversarial argument

### Accepted Changes
- **B1**: Rewrote intent tests to verify the contract (model, max_tokens, system prompt, user message) instead of round-tripping mock data
- **B2**: Replaced AsyncMock with SimpleNamespace for sync attribute mocking
- **B3**: Added assistant prefill `{` to force JSON output + try/except fallback with `_parse_failed` flag
- **B4**: Added `load_dotenv()` at top of `app/main.py`
- **H5**: Dropped peak/off-peak classification and pricing entirely — venue's responsibility
- **H6**: Added explicit httpx timeout (10s read, 5s connect) and User-Agent header
- **H7 (partial)**: Added TTL cache (60s) on `fetch_availability`. Skipped rate limiting (single-user personal app)
- **H8**: Added `_parse_failed` check in `/chat` with distinct user-facing message
- **H9**: Added `escapeHtml()` before markdown regex processing in frontend
- **H10**: Updated anthropic SDK pin to `>=0.40,<1.0`
- **H11**: Added weekday name to intent prompt + disambiguation rule
- **M12**: Added httpx.MockTransport test for `fetch_availability` URL params
- **M15**: Added `asyncio_mode = "auto"` in `pyproject.toml`
- **M18**: Strengthened date assertion (covered by B1 rewrite)
- **L20**: Added basic logging on `/chat` (intent output + slot counts)
- **L21**: Bumped max_tokens to 512
- **L22**: Added venv creation step to Task 1
- **L23**: Wrapped loader cleanup in `finally` block

### Rejected Feedback
- **Injection concern**: The "For Claude" header is a legitimate skill handoff note, not injection. Reworded to be informational rather than directive.
- **M13 (court/header alignment)**: HTML tables naturally align columns; defensive assertions add complexity for a scenario that would mean the venue's own site is broken
- **M14 (retry on 5xx)**: YAGNI for a personal interactive app — user can retry manually
- **M16 (start < end assumption)**: Overnight bookings don't exist at this venue (closes 11pm)
- **M17 (mount order comment)**: Over-documenting a 3-endpoint app
- **L19 (hardcoded venue_id)**: Single-venue personal app by design
- **L24 (locale-dependent date)**: Render runs en_US.UTF-8, not an issue

### User Overrides
None.
