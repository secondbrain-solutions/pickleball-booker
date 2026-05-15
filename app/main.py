import logging
import re
from datetime import datetime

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
    booking_url: str | None = None


def _filter_by_time_range(slots: list[dict], start: str, end: str) -> list[dict]:
    """Filter slots to only those within the requested time range."""
    start_int = int(start)
    end_int = int(end)

    def parse_time(time_str: str) -> int | None:
        """Parse '6:00am' or '2:30pm' to HHMM int. Returns None if unparseable."""
        import re
        m = re.search(r'(\d{1,2}):(\d{2})\s*(am|pm)', time_str.strip().lower())
        if not m:
            m = re.search(r'(\d{1,2})\s*(am|pm)', time_str.strip().lower())
            if not m:
                return None
            hour, minute = int(m.group(1)), 0
            period = m.group(2)
        else:
            hour, minute = int(m.group(1)), int(m.group(2))
            period = m.group(3)
        if hour == 12:
            hour = 0 if period == "am" else 12
        elif period == "pm":
            hour += 12
        return hour * 100 + minute

    def in_range(slot: dict) -> bool:
        slot_time = parse_time(slot["time"])
        if slot_time is None:
            return False
        return start_int <= slot_time < end_int

    return [s for s in slots if in_range(s)]


def _filter_by_court(slots: list[dict], court_num: int) -> list[dict]:
    """Filter slots to only those for the given court number."""
    pattern = re.compile(rf'\b{court_num}\b')
    return [s for s in slots if pattern.search(s["court"])]


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    intent = parse_intent(req.message)

    if intent.get("_parse_failed"):
        return ChatResponse(
            response="I didn't quite catch that. Try something like 'Tuesday morning' or 'this weekend arvo'."
        )

    specific_court = intent.get("specific_court")
    specific_time = intent.get("specific_time", False)

    logger.info(
        "Intent parsed: dates=%s, time_range=%s, court=%s, specific_time=%s",
        intent["dates"], intent["time_range"], specific_court, specific_time,
    )

    by_date: dict[str, list[dict]] = {}
    for date_str in intent["dates"]:
        by_date[date_str] = await fetch_availability(date_str)

    formatted_sections = []
    matched_slots: list[tuple[str, dict]] = []
    for date_str, slots in by_date.items():
        filtered = _filter_by_time_range(
            slots,
            intent["time_range"]["start"],
            intent["time_range"]["end"],
        )
        if specific_court is not None:
            filtered = _filter_by_court(filtered, specific_court)

        if filtered:
            dt = datetime.strptime(date_str, "%Y%m%d")
            label = dt.strftime("%A %d %B")
            for slot in filtered:
                matched_slots.append((label, slot))
            formatted_sections.append(format_results(filtered, label))

    logger.info("Found %d slot(s) across %d date(s)", len(matched_slots), len(formatted_sections))

    # Direct-booking response: user was fully specific and we have exactly one match
    if specific_court is not None and specific_time and len(matched_slots) == 1:
        label, slot = matched_slots[0]
        response = f"✓ Opening booking for **{label} at {slot['time']} — {slot['court']}**..."
        return ChatResponse(response=response, booking_url=slot["booking_url"])

    # Specific court+time but no exact match — show all courts around the requested time (±2h)
    if specific_court is not None and specific_time and not matched_slots:
        req_start = int(intent["time_range"]["start"][:2])
        req_end = int(intent["time_range"]["end"][:2])
        wide_start = f"{max(req_start - 2, 6):02d}00"
        wide_end = f"{min(req_end + 2, 22):02d}00"

        nearby_sections = []
        for date_str, slots in by_date.items():
            nearby = _filter_by_time_range(slots, wide_start, wide_end)
            if nearby:
                dt = datetime.strptime(date_str, "%Y%m%d")
                label = dt.strftime("%A %d %B")
                nearby_sections.append(format_results(nearby, label))

        if nearby_sections:
            preamble = (
                f"Court {specific_court} isn't free at that time. "
                "Here are other courts available around then:"
            )
            response = preamble + "\n\n" + "\n\n---\n\n".join(nearby_sections)
        else:
            response = "No courts available around that time. Try a different day?"
        return ChatResponse(response=response)

    if formatted_sections:
        response = "\n\n---\n\n".join(formatted_sections)
    else:
        response = "No courts available for those times. Try different days or a wider time range?"

    return ChatResponse(response=response)


@app.get("/health")
async def health():
    return {"status": "ok"}


app.mount("/", StaticFiles(directory="static", html=True), name="static")
