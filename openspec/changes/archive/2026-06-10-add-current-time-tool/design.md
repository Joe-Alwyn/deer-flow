

## Context

DeerFlow tools are LangChain `@tool` functions that live under
`backend/packages/harness/deerflow/community/<provider>/tools.py` and are wired
to the agent declaratively in `config.yaml` via a `use:` import path
(`deerflow.community.<provider>.tools:<fn>`). Each tool belongs to a group
declared in `tool_groups:`. This change adds one such tool. It is small and
self-contained, but a short design is warranted to lock the time-zone handling
and return-format decisions before coding.

## Goals / Non-Goals

**Goals:**
- Give the agent an accurate, dependency-free way to read the current time.
- Support optional IANA time-zone conversion with a safe default (UTC).
- Follow the existing community-tool pattern so registration is config-only.

**Non-Goals:**
- No date arithmetic, parsing, or formatting beyond reporting "now".
- No external time API or NTP sync — the host clock is the source of truth.
- No persistent configuration of a "default" zone per user/thread.

## Decisions

- **Use the standard library (`datetime` + `zoneinfo`), no new dependency.**
  `zoneinfo.ZoneInfo` (Python 3.9+) resolves IANA names from the system tz
  database. Alternative `pytz` was rejected to avoid a dependency for trivial
  functionality.
- **Default to UTC, not host local time.** UTC is unambiguous and reproducible
  across deployments (local vs Docker). Local time would vary by host and
  surprise the agent. The caller opts into a specific zone explicitly.
- **Return both ISO-8601 and a human string.** ISO-8601 (with offset) is
  machine-parseable for the model; a `"Tuesday, June 10, 2026 at 12:34 PM UTC"`
  style line aids the model's natural-language output. Returned as a single
  string (tools return `str`), consistent with `community/ddg_search/tools.py`.
- **Invalid zone → returned error string, not an exception.** Mirrors the
  defensive style of existing community tools (catch and return a message) so a
  bad argument never aborts the run.
- **New `utility` tool group.** The tool is neither web, file, nor bash; a
  dedicated group keeps grouping/access-control clean and leaves room for future
  utility tools.

## Risks / Trade-offs

- [Host clock is wrong/unsynced] → Out of scope; document that the tool reflects
  the host clock. Operators are responsible for NTP.
- [User passes a fixed-offset like `UTC+8` instead of an IANA name] → `zoneinfo`
  only accepts IANA names; the tool returns a clear error guiding the caller to
  use names like `Asia/Shanghai`. Accepting raw offsets is a possible future
  enhancement.
- [Slim tzdata on minimal containers] → On hosts lacking a system tz database,
  add the `tzdata` package. Default UTC path works without it.

## Migration Plan

1. Add the tool module and the `config.yaml` entries.
2. Restart the backend to load the new tool.
3. Rollback is trivial: remove the two `config.yaml` entries (and optionally the
   module) and restart. No data or schema migration is involved.