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
