import logging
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


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    intent = parse_intent(req.message)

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
