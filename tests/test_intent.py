from datetime import date, timedelta
from app.intent import parse_intent, _next_weekday


def test_tuesday_morning():
    result = parse_intent("Tuesday morning")
    assert result["time_range"] == {"start": "0600", "end": "1200"}
    assert len(result["dates"]) == 1
    # Should be a future Tuesday
    parsed = date(int(result["dates"][0][:4]), int(result["dates"][0][4:6]), int(result["dates"][0][6:]))
    assert parsed.weekday() == 1  # Tuesday


def test_this_weekend():
    result = parse_intent("this weekend")
    assert len(result["dates"]) == 2
    d1 = date(int(result["dates"][0][:4]), int(result["dates"][0][4:6]), int(result["dates"][0][6:]))
    d2 = date(int(result["dates"][1][:4]), int(result["dates"][1][4:6]), int(result["dates"][1][6:]))
    assert d1.weekday() == 5  # Saturday
    assert d2.weekday() == 6  # Sunday


def test_saturday_arvo():
    result = parse_intent("Saturday arvo")
    assert result["time_range"] == {"start": "1200", "end": "1700"}
    parsed = date(int(result["dates"][0][:4]), int(result["dates"][0][4:6]), int(result["dates"][0][6:]))
    assert parsed.weekday() == 5


def test_specific_time_6pm():
    result = parse_intent("Friday 6pm")
    assert result["time_range"] == {"start": "1800", "end": "1900"}
    assert result["specific_time"] is True


def test_specific_time_ampm_dots():
    result = parse_intent("Tuesday 8 a.m.")
    assert result["time_range"] == {"start": "0800", "end": "0900"}
    assert result["specific_time"] is True


def test_named_period_not_specific():
    result = parse_intent("Tuesday morning")
    assert result["specific_time"] is False


def test_specific_court_digit():
    result = parse_intent("Tuesday 8am court 3")
    assert result["specific_court"] == 3


def test_specific_court_pickleball_prefix():
    result = parse_intent("pickleball 2 saturday")
    assert result["specific_court"] == 2


def test_specific_court_word():
    result = parse_intent("Friday evening court three")
    assert result["specific_court"] == 3


def test_no_court_specified():
    result = parse_intent("Tuesday morning")
    assert result["specific_court"] is None


def test_tomorrow():
    result = parse_intent("tomorrow evening")
    tomorrow = date.today() + timedelta(days=1)
    assert result["dates"] == [tomorrow.strftime("%Y%m%d")]
    assert result["time_range"] == {"start": "1700", "end": "2200"}


def test_today():
    result = parse_intent("today")
    assert result["dates"] == [date.today().strftime("%Y%m%d")]


def test_next_week():
    result = parse_intent("next week")
    assert len(result["dates"]) == 5
    d1 = date(int(result["dates"][0][:4]), int(result["dates"][0][4:6]), int(result["dates"][0][6:]))
    assert d1.weekday() == 0  # Monday


def test_empty_message_fails():
    result = parse_intent("")
    assert result["_parse_failed"] is True
    assert result["dates"] == []


def test_no_time_defaults_to_all_day():
    result = parse_intent("Wednesday")
    assert result["time_range"] == {"start": "0600", "end": "2200"}


def test_next_weekday_helper():
    # If today is Wednesday (2), next Friday (4) should be 2 days ahead
    wed = date(2026, 5, 13)  # A Wednesday
    assert _next_weekday(wed, 4).weekday() == 4  # Friday
    assert _next_weekday(wed, 4) == date(2026, 5, 15)
    # Same day without force_next should return today
    assert _next_weekday(wed, 2) == wed
    # Same day with force_next should return next week
    assert _next_weekday(wed, 2, force_next_week=True) == date(2026, 5, 20)
