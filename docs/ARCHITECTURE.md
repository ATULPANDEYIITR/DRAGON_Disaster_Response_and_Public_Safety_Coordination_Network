# Architecture

## Overview

DRAGON is a small, local-first web application. The browser talks to a Python HTTP server over loopback. The server validates every mutation and stores a versioned JSON document on the same workstation.

```text
Browser (same-origin static UI)
          |
          | HTTP / JSON over 127.0.0.1
          v
Threaded Python HTTP server
          |
          +-- request routing and security headers
          +-- validation and domain rules
          +-- JSON-backed store
                  |
                  v
          data/state.json
          (atomic file replacement)
                  |
                  +-- read-only backup envelope
                      (canonical JSON + SHA-256)
```

No hosted APIs, external JavaScript packages, map tiles, geocoding, identity providers, messaging gateways, or emergency-service integrations are used.

## Domain records

- **Incident:** title, location label, category, priority, status, situation summary, identifiers, creation/update timestamps.
- **Resource:** name, kind, status, location label, optional notes, identifiers, timestamps.
- **Task:** title, linked incident, assignee label, priority, status, optional due date, identifiers, timestamps.
- **Activity:** timestamped summary of a mutation. It is an application history, not a tamper-proof audit trail.

The data file contains a schema version and arrays for the four record types. Unknown schema versions and malformed state files fail closed rather than being silently overwritten.

## Request behavior

- Read endpoints return JSON snapshots. Collection endpoints (`incidents`, `resources`, `tasks`, `activity`) support bounded `page` and `limit` parameters (defaults 1 and 50; maximum limit 100) and return pagination metadata alongside `items`.
- Create/update endpoints accept JSON only, enforce a 32 KiB body cap, validate field names and lengths, and return structured errors.
- Mutations are serialized under a re-entrant lock. The store reload validator checks exact record fields, text bounds, enums, canonical UUIDs and uniqueness, timezone-aware timestamps, canonical task due dates, and task/activity relationships before persisted state is accepted.
- Regression coverage exercises concurrent writes from multiple threads and reopens the resulting state file.
- Writes use a temporary file in the destination directory followed by atomic replacement.
- Requests must use the expected loopback Host header; browser mutations with an Origin header must match that host.
- Static files are served only from a fixed route allowlist.

## Operational boundary

The app does not determine incident severity, verify resource availability, provide hazard analysis, issue alerts, or initiate dispatch. Operators remain responsible for independent validation and use of approved incident command and communications procedures. It is designed for one local user, not a synchronized multi-agency environment.


## Operational analytics

`dragon/analytics.py` computes read-only summaries from a defensive store snapshot. The `GET /api/analytics` endpoint returns incident, resource, and task distributions, UTC due-date counts, task completion and resource availability rates, and a ranked assignee workload summary. It does not mutate stored records.

The browser loads analytics with the dashboard snapshot. `web/analytics.js` renders KPI cards, SVG distribution bars, workload bars, and a due-date watchlist without third-party chart dependencies. Selecting incident status or priority chart rows applies the corresponding local incident-register filter. Search, status, priority, and category filters can be combined.

Metric definitions, date semantics, response fields, and safety limitations are documented in [ANALYTICS.md](ANALYTICS.md).

## Backup export

`dragon/backup.py` builds and verifies a versioned backup envelope. `GET /api/export` obtains a defensive snapshot from the store and returns the complete local state with a SHA-256 checksum over canonical JSON bytes. The browser downloads the response as a JSON file. Export is read-only; no import or restore route is provided. See [BACKUP_FORMAT.md](BACKUP_FORMAT.md) for format and handling requirements.
