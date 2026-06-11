## Why

The agent has no way to obtain the current date and time. LLMs have a fixed
knowledge cutoff and no internal clock, so any question that depends on "now"
(scheduling, relative dates, time-zone conversions, "how long until…") is
answered incorrectly or with hallucinated values. A small, dependency-free
`get_current_time` tool closes this gap.

## What Changes

- Add a new built-in tool `get_current_time` that returns the current date and
  time, with an optional IANA time-zone argument (default: UTC).
- Add a new `utility` tool group to organize non-web/non-file utility tools.
- Register the tool in `config.yaml` so it is available to the lead agent and
  to subagents that inherit the tool set.

## Capabilities

### New Capabilities
- `current-time-tool`: An agent tool that reports the current date/time in a
  requested time zone, returning a machine-parseable ISO-8601 string plus a
  human-readable rendering.

### Modified Capabilities
<!-- None — no existing spec's requirements change. -->

## Impact

- **New code**: `backend/packages/harness/deerflow/community/datetime/tools.py`
  (the `@tool` function).
- **Config**: `config.yaml` — new `utility` entry under `tool_groups:` and a new
  `get_current_time` entry under `tools:` (`use: deerflow.community.datetime.tools:get_current_time_tool`).
- **Dependencies**: none (standard library `datetime` / `zoneinfo`).
- **Runtime**: requires a backend restart to load the new tool; no API or schema
  changes, no breaking changes.