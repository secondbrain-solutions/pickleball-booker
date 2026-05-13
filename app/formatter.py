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
