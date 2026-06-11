## 1. Implement the tool

- [x] 1.1 Create `backend/packages/harness/deerflow/community/datetime/__init__.py`
- [x] 1.2 Create `backend/packages/harness/deerflow/community/datetime/tools.py` with
      a `get_current_time_tool` decorated `@tool("get_current_time", parse_docstring=True)`
- [x] 1.3 Accept an optional `timezone: str = "UTC"` arg; resolve via `zoneinfo.ZoneInfo`
- [x] 1.4 Return a string containing both the ISO-8601 timestamp (with offset) and a
      human-readable rendering
- [x] 1.5 Catch `ZoneInfoNotFoundError` / invalid-zone errors and return a clear
      error message instead of raising

## 2. Register the tool

- [x] 2.1 Add `- name: utility` to `tool_groups:` in `config.yaml`
- [x] 2.2 Add a `get_current_time` entry under `tools:` with
      `group: utility` and `use: deerflow.community.datetime.tools:get_current_time_tool`

## 3. Tests

- [x] 3.1 Add `backend/tests/test_current_time_tool.py`
- [x] 3.2 Test default (UTC) returns an ISO-8601 string with `+00:00`
- [x] 3.3 Test a valid IANA zone (`Asia/Shanghai`) returns the converted offset
- [x] 3.4 Test an unknown zone returns an error string and does not raise

## 4. Verify

- [x] 4.1 Restart the backend and confirm the tool loads (no startup error)
- [ ] 4.2 Run a thread asking "what time is it in Tokyo?" and confirm the tool is
      invoked and returns a correct value
