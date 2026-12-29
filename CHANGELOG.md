# Changelog

All notable project changes are recorded here.

## Unreleased

### Added
- Versioned local backup export with canonical JSON SHA-256 checksum and a reusable integrity verifier.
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
- GitHub Actions run #51500663833 passed on the final code commit: 20 Python unit/integration tests on each of Python 3.11, 3.12, and 3.13; JavaScript syntax checks and app startup/health smoke checks on each matrix job; C++17/CMake build and CTest 1/1.

### Notes
- The initial repository was a minimal Python/C++ scaffold with no application workflows or automated tests.
