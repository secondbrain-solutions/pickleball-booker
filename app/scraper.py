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
        if not time_str:
            continue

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
