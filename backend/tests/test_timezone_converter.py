"""Tests for timezone_converter module."""
from datetime import date

import pytest

from app.timezone_converter import (
    SUPPORTED_TIMEZONES,
    is_hour_in_local_date,
    list_timezones,
    pt_hour_range_for_local_date,
    pt_hour_range_for_local_date_range,
)


def test_list_timezones_returns_all():
    tzs = list_timezones()
    assert len(tzs) == len(SUPPORTED_TIMEZONES)
    for tz in tzs:
        assert "value" in tz
        assert "label" in tz


def test_pt_hour_range_hkt_summer():
    """HKT = PT + 15 during DST."""
    start_date, start_hour, end_date, end_hour = pt_hour_range_for_local_date(
        date(2026, 6, 10), "Asia/Hong_Kong"
    )
    assert start_date == date(2026, 6, 9)
    assert start_hour == 9
    assert end_date == date(2026, 6, 10)
    assert end_hour == 9


def test_pt_hour_range_est():
    """EST = PT + 3."""
    start_date, start_hour, end_date, end_hour = pt_hour_range_for_local_date(
        date(2026, 6, 10), "America/New_York"
    )
    assert start_date == date(2026, 6, 9)
    assert start_hour == 21
    assert end_date == date(2026, 6, 10)
    assert end_hour == 21


def test_pt_hour_range_utc():
    """UTC = PT + 7."""
    start_date, start_hour, end_date, end_hour = pt_hour_range_for_local_date(
        date(2026, 6, 10), "UTC"
    )
    assert start_date == date(2026, 6, 9)
    assert start_hour == 17
    assert end_date == date(2026, 6, 10)
    assert end_hour == 17


def test_pt_hour_range_same_tz():
    """PT date viewed in PT = same hours 0..24."""
    start_date, start_hour, end_date, end_hour = pt_hour_range_for_local_date(
        date(2026, 6, 10), "America/Los_Angeles"
    )
    assert start_date == date(2026, 6, 10)
    assert start_hour == 0
    assert end_date == date(2026, 6, 11)
    assert end_hour == 0


def test_pt_hour_range_multi_day():
    """Date range should cover all included days."""
    start_date, start_hour, end_date, end_hour = pt_hour_range_for_local_date_range(
        date(2026, 6, 9),
        date(2026, 6, 10),
        "Asia/Hong_Kong",
    )
    assert start_date == date(2026, 6, 8)
    assert start_hour == 9
    assert end_date == date(2026, 6, 10)
    assert end_hour == 9


@pytest.mark.parametrize(
    "pt_date, pt_hour, local_date, tz, expected",
    [
        (date(2026, 6, 9), 8, date(2026, 6, 10), "Asia/Hong_Kong", False),
        (date(2026, 6, 9), 9, date(2026, 6, 10), "Asia/Hong_Kong", True),
        (date(2026, 6, 9), 23, date(2026, 6, 10), "Asia/Hong_Kong", True),
        (date(2026, 6, 10), 0, date(2026, 6, 10), "Asia/Hong_Kong", True),
        (date(2026, 6, 10), 8, date(2026, 6, 10), "Asia/Hong_Kong", True),
        (date(2026, 6, 10), 9, date(2026, 6, 10), "Asia/Hong_Kong", False),
        (date(2026, 6, 10), 0, date(2026, 6, 10), "America/Los_Angeles", True),
        (date(2026, 6, 10), 23, date(2026, 6, 10), "America/Los_Angeles", True),
        (date(2026, 6, 10), 0, date(2026, 6, 9), "America/Los_Angeles", False),
    ],
)
def test_is_hour_in_local_date(pt_date, pt_hour, local_date, tz, expected):
    assert is_hour_in_local_date(pt_date, pt_hour, local_date, tz) is expected
