# Delivery plan

## Definition of done

- [x] Preserve the initial repository state on a dedicated backup ref.
- [x] Establish the product boundary: local-first incident coordination aid, not emergency dispatch.
- [x] Document scope, architecture, configuration, security limits, setup, tests, and operating instructions.
- [x] Keep the Python runtime dependency-free and use supported Python versions.
- [x] Implement validated incident, resource, and task workflows.
- [x] Persist changes safely and avoid silently replacing corrupt state.
- [x] Provide a responsive, keyboard-accessible dashboard with useful loading, empty, and error states.
- [x] Add unit and HTTP integration tests.
- [x] Add CI for Python tests and the C++17/CMake companion target.
- [ ] Execute a fresh clone/build/test/run using only the README.
- [ ] Confirm GitHub Actions succeeds on the final commit.
- [ ] Perform an independent security, accessibility, load, and operational-readiness assessment before any real-world use.
- [ ] Create a release tag (the current GitHub connection does not expose a tag-creation action).

## Milestones

### M1 — Repository baseline and safety
- Confirm repository access, default branch, branch write permission, history, issue/PR status, and existing files.
- Preserve the initial commit before changes.
- Outcome: starter scaffold only; no application behavior or tests existed.

### M2 — Documentation and architecture
- Define scope, data model, local-only deployment model, configuration, and safety constraints.
- Add PLAN and PROGRESS continuity records.

### M3 — Core application
- Implement local HTTP API, validation, incident/resource/task workflows, atomic JSON persistence, and operational activity entries.
- Preserve a C++17 companion build target.

### M4 — User experience
- Deliver a responsive dashboard with clear information hierarchy, accessible controls, and graceful API feedback.

### M5 — Quality and delivery
- Add tests and CI; inspect the final Git diff and workflow results.
- Do not represent CI, deployment, or operational validation as successful unless verified.

## Prioritization decisions

1. Correctness and data integrity before visual polish.
2. Explicit safety boundary before adding incident-management workflows.
3. Local-first operation and zero runtime dependencies to minimize setup and supply-chain risk.
4. No automatic emergency calls, dispatch, public warnings, map/geolocation claims, or integrations without a validated requirement.
