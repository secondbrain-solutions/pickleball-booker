import re
from datetime import date, timedelta

DAY_NAMES = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}

TIME_PERIODS = {
    "morning": ("0600", "1200"),
    "arvo": ("1200", "1700"),
    "afternoon": ("1200", "1700"),
    "evening": ("1700", "2200"),
    "night": ("1700", "2200"),
}


def _next_weekday(today: date, target_weekday: int, force_next_week: bool = False) -> date:
    """Get the next occurrence of a weekday (0=Mon, 6=Sun)."""
    days_ahead = target_weekday - today.weekday()
    if days_ahead < 0 or (days_ahead == 0 and force_next_week):
        days_ahead += 7
    if force_next_week and days_ahead < 7:
        days_ahead += 7
    return today + timedelta(days=days_ahead)


def _parse_specific_time(text: str) -> tuple[str, str] | None:
    """Parse a specific time like '6pm', '10am', '6:30pm' into a 2-hour window."""
    match = re.search(r'(\d{1,2})(?::(\d{2}))?\s*(am|pm)', text)
    if not match:
        return None
    hour = int(match.group(1))
    is_pm = match.group(3) == "pm"
    if hour == 12:
        hour = 0 if not is_pm else 12
    elif is_pm:
        hour += 12
    start = f"{hour:02d}00"
    end_hour = min(hour + 2, 23)
    end = f"{end_hour:02d}00"
    return (start, end)


def parse_intent(user_message: str) -> dict:
    """Parse natural language booking request into dates and time range."""
    text = user_message.lower().strip()
    today = date.today()

    if not text:
        return {"dates": [], "time_range": {"start": "0600", "end": "2200"}, "_parse_failed": True}

    # Parse dates
    dates: list[date] = []
    force_next = "next" in text

    if "today" in text:
        dates.append(today)
    elif "tomorrow" in text:
        dates.append(today + timedelta(days=1))
    elif "weekend" in text:
        sat = _next_weekday(today, 5, force_next_week=force_next)
        sun = sat + timedelta(days=1)
        dates.extend([sat, sun])
    elif "next week" in text:
        # Monday to Friday of next week
        next_mon = _next_weekday(today, 0, force_next_week=True)
        dates.extend([next_mon + timedelta(days=i) for i in range(5)])
    else:
        # Check for day names
        for day_name, weekday_num in DAY_NAMES.items():
            if day_name in text:
                dates.append(_next_weekday(today, weekday_num, force_next_week=force_next))
                break

    # If no dates found, default to today
    if not dates:
        dates.append(today)

    # Parse time range
    time_range = None

    # Check for specific time first
    specific = _parse_specific_time(text)
    if specific:
        time_range = {"start": specific[0], "end": specific[1]}

    # Check for named periods
    if not time_range:
        for period, (start, end) in TIME_PERIODS.items():
            if period in text:
                time_range = {"start": start, "end": end}
                break

    # Default to all day
    if not time_range:
        time_range = {"start": "0600", "end": "2200"}

    date_strings = [d.strftime("%Y%m%d") for d in dates[:7]]
    return {"dates": date_strings, "time_range": time_range}
