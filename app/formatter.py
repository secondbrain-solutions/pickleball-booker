import re
from itertools import groupby


def _time_to_minutes(time_str: str) -> int:
    """Convert '8:00am' / '10:30pm' to minutes since midnight. Unparseable goes to the end."""
    m = re.search(r'(\d{1,2})(?::(\d{2}))?\s*(am|pm)', time_str.strip().lower())
    if not m:
        return 24 * 60
    hour = int(m.group(1))
    minute = int(m.group(2)) if m.group(2) else 0
    period = m.group(3)
    if hour == 12:
        hour = 0 if period == "am" else 12
    elif period == "pm":
        hour += 12
    return hour * 60 + minute


def format_results(slots: list[dict], date_label: str) -> str:
    """Format availability slots into a friendly chat message."""
    if not slots:
        return f"Nothing available for {date_label}. Try a different day or time?"

    lines = [f"Here's what's available for **{date_label}**:\n"]

    sorted_slots = sorted(slots, key=lambda s: _time_to_minutes(s["time"]))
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
