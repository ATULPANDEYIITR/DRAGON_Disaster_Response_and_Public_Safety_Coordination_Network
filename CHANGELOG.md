# Changelog

All notable project changes are recorded here.

## Unreleased

### Added
- Task status transitions (planned, active, blocked, completed) with activity history.
- Local-first disaster response coordination workspace scope and safety boundary.
- Delivery plan, progress log, architecture, and security guidance.
- Configuration example and expanded repository hygiene rules.

### Fixed
- Permit ephemeral port allocation in the programmatic HTTP server factory for integration tests while retaining strict production port validation.

### Changed
- Replaced the initialization stubs with a loopback-only Python API, JSON-backed records, and a responsive dashboard.
- Added incident/resource/task validation, atomic persistence, activity history, HTTP integration tests, and C++17 smoke coverage.
- Added CI across Python 3.11–3.13 and the CMake companion target.

### Notes
- The initial repository was a minimal Python/C++ scaffold with no application workflows or automated tests.
