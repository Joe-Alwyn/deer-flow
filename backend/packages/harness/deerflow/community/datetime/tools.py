"""
Current Time Tool - Report the current date and time (no API key required).

LLMs have no internal clock, so any reasoning that depends on "now" needs this
tool. Returns both a machine-parseable ISO-8601 timestamp and a human-readable
rendering, optionally converted to a requested IANA time zone (default: UTC).
"""

import json
import logging
from datetime import datetime
from datetime import timezone as _tz
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from langchain.tools import tool

logger = logging.getLogger(__name__)

# Human-readable rendering, e.g. "Tuesday, June 10, 2026 at 12:34:56 PM CST".
_HUMAN_FORMAT = "%A, %B %d, %Y at %I:%M:%S %p %Z"


@tool("get_current_time", parse_docstring=True)
def get_current_time_tool(
    timezone: str = "UTC",
) -> str:
    """Get the current date and time. Use this whenever you need to know the present moment, compute relative dates, or answer time-zone questions.

    Args:
        timezone: IANA time zone name (e.g. "UTC", "Asia/Shanghai", "America/New_York"). Defaults to "UTC".
    """
    if timezone.upper() == "UTC":
        tz: _tz | ZoneInfo = _tz.utc
    else:
        try:
            tz = ZoneInfo(timezone)
        except (ZoneInfoNotFoundError, ValueError):
            logger.warning("get_current_time: unknown time zone %r", timezone)
            return json.dumps(
                {
                    "error": f"Unknown time zone: {timezone!r}. "
                    "Use an IANA name such as 'UTC', 'Asia/Shanghai', or 'America/New_York'.",
                },
                ensure_ascii=False,
            )

    now = datetime.now(tz)

    output = {
        "timezone": timezone,
        "iso8601": now.isoformat(),
        "human_readable": now.strftime(_HUMAN_FORMAT),
        "weekday": now.strftime("%A"),
    }

    return json.dumps(output, indent=2, ensure_ascii=False)