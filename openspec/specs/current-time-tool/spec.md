# current-time-tool

## Purpose

Provide the agent with an accurate, dependency-free way to read the current
date and time — including optional IANA time-zone conversion — so reasoning
that depends on "now" (scheduling, relative dates, time-zone conversions) is not
left to the model's fixed knowledge cutoff.

## Requirements

### Requirement: Report current time

The system SHALL provide an agent tool named `get_current_time` that returns the
current date and time. The tool MUST return an ISO-8601 timestamp and a
human-readable rendering so the agent can both parse and present the value.

#### Scenario: Default time zone

- **WHEN** the agent invokes `get_current_time` with no arguments
- **THEN** the tool returns the current time in UTC as an ISO-8601 string
  including the UTC offset (e.g. `2026-06-10T12:34:56+00:00`)

### Requirement: Time-zone selection

The tool SHALL accept an optional `timezone` argument specifying an IANA time
zone name (e.g. `Asia/Shanghai`). When provided and valid, the returned time
MUST be expressed in that time zone.

#### Scenario: Valid IANA time zone

- **WHEN** the agent invokes `get_current_time` with `timezone="Asia/Shanghai"`
- **THEN** the tool returns the current time converted to the `Asia/Shanghai`
  zone, including that zone's UTC offset

#### Scenario: Unknown time zone

- **WHEN** the agent invokes `get_current_time` with an unrecognized `timezone`
  value
- **THEN** the tool returns a clear error message naming the invalid zone and
  MUST NOT raise an unhandled exception

### Requirement: Tool registration and availability

The tool SHALL be registered in `config.yaml` under a `utility` tool group and
be available to the lead agent and to subagents that inherit the tool set.

#### Scenario: Tool is discoverable after startup

- **WHEN** the backend starts with the `get_current_time` entry present under
  `tools:`
- **THEN** the tool appears in the agent's available tools and can be invoked
  during a run
