# Changelog

All notable project changes are recorded here.

## Unreleased

### Added
- Dedicated analytics service and read-only `/api/analytics` endpoint for UTC due-date counts, status distributions, completion/availability rates, and assignee workload.
- Dynamic analytics dashboard module with responsive KPI cards, SVG charts, due-date watchlist, and chart-to-filter interactions.
- Combined incident search, status, priority, and category filters.
- Incident category chart drill-down, one-click filter reset, task sorting, and overdue/due-today/due-soon task indicators.
- Bounded server-side pagination for incidents, resources, tasks, and activity collections.
- Fail-closed validation of persisted record structures, identifiers, timestamps, enums, and cross-record references.
- Concurrent mutation regression coverage for the JSON-backed store.
- Versioned local backup export with canonical JSON SHA-256 checksum and a reusable integrity verifier.
- Dedicated `web/analytics.js` renderer, vibrant responsive chart and KPI styling, and first-party JavaScript syntax checks in CI.
- Dashboard backup download control and `GET /api/export` endpoint.
- Task status transitions (planned, active, blocked, completed) with activity history.
- Local-first disaster response coordination workspace scope and safety boundary.
- Delivery plan, progress log, architecture, and security guidance.
- Configuration example and expanded repository hygiene rules.

### Fixed
- Reject ambiguous JSON object keys, non-standard JSON constants, repeated Content-Length headers, and non-canonical task due-date formats.
- Reject malformed non-hexadecimal backup checksum values before constant-time comparison.
- Corrected the HTTP request path helper so it uses the handler instance; this resolved API `NameError` failures found by the integration suite.
- Permit ephemeral port allocation in the programmatic HTTP server factory for integration tests while retaining strict production port validation.

### Changed
- Replaced the initialization stubs with a loopback-only Python API, JSON-backed records, and a responsive dashboard.
- Added incident/resource/task validation, atomic persistence, activity history, HTTP integration tests, and C++17 smoke coverage.
- Added CI across Python 3.11–3.13 and the CMake companion target.

### Verification
- GitHub Actions run [#52444294838](https://github.com/${repo}/actions/runs/52444294838) passed on branch head `398bf4edf7daed58aeb3f234ba5f6ae774a4c7b2`: 37 Python unit/integration tests on each of Python 3.11, 3.12, and 3.13; Python compilation, JavaScript syntax, and app startup/health smoke checks passed in each Python job; C++17/CMake build and CTest passed.
- An intermediate persisted-state validation commit exposed an activity reference mapping regression; the fix was committed separately and the subsequent CI run passed. See `PROGRESS.md` for both run links.

### Notes
- The initial repository was a minimal Python/C++ scaffold with no application workflows or automated tests.
