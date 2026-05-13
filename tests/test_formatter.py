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
