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
