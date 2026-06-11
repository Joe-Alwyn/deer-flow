"""Tests for the get_current_time community tool."""

import json
from datetime import datetime

from deerflow.community.datetime.tools import get_current_time_tool


def _call(**kwargs) -> dict:
    return json.loads(get_current_time_tool.func(**kwargs))


def test_default_is_utc():
    result = _call()
    assert result["timezone"] == "UTC"
    # ISO-8601 with explicit UTC offset
    assert result["iso8601"].endswith("+00:00")
    # Parseable back into an aware datetime
    parsed = datetime.fromisoformat(result["iso8601"])
    assert parsed.utcoffset().total_seconds() == 0
    assert result["human_readable"]


def test_valid_iana_zone():
    result = _call(timezone="Asia/Shanghai")
    assert result["timezone"] == "Asia/Shanghai"
    parsed = datetime.fromisoformat(result["iso8601"])
    # Shanghai is UTC+8, no DST.
    assert parsed.utcoffset().total_seconds() == 8 * 3600


def test_unknown_zone_returns_error_without_raising():
    result = _call(timezone="Mars/Olympus_Mons")
    assert "error" in result
    assert "Mars/Olympus_Mons" in result["error"]
    assert "iso8601" not in result
