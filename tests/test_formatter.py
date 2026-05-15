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


def test_format_sorts_chronologically_not_lexicographically():
    """6am, 10am, 11am should appear in that order — not 10, 11, 6 (string sort)."""
    slots = [
        {"court": "Pickleball 1", "time": "10:00am", "booking_url": "https://example.com/10"},
        {"court": "Pickleball 1", "time": "11:00am", "booking_url": "https://example.com/11"},
        {"court": "Pickleball 1", "time": "6:00am", "booking_url": "https://example.com/6"},
        {"court": "Pickleball 1", "time": "2:00pm", "booking_url": "https://example.com/14"},
    ]
    result = format_results(slots, "Tuesday")
    pos_6 = result.index("6:00am")
    pos_10 = result.index("10:00am")
    pos_11 = result.index("11:00am")
    pos_2pm = result.index("2:00pm")
    assert pos_6 < pos_10 < pos_11 < pos_2pm
