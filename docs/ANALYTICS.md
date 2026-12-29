# DRAGON operational analytics

## Overview

The operational analytics view summarizes records stored by the current local DRAGON instance. It is intended to help an operator review recorded workload, status distributions, and due dates during planning or exercises.

The analytics service is implemented in `dragon/analytics.py`, exposed through `GET /api/analytics`, and rendered by `web/analytics.js`. The dashboard controller loads the summary alongside the main workspace snapshot. No third-party charting library or remote analytics service is required.

## Metrics

| Metric | Definition |
|---|---|
| Open incidents | Incidents whose stored status is not `Resolved` |
| Critical incidents | Open incidents whose stored priority is `P1` |
| Overdue tasks | Incomplete tasks with a due date earlier than the current UTC calendar date |
| Due today | Incomplete tasks with a due date equal to the current UTC calendar date |
| Due in 7 days | Incomplete tasks with a due date after today and up to seven calendar days ahead |
| Task completion rate | Completed tasks divided by all registered tasks, rounded to a whole percentage |
| Resource availability rate | Resources marked `Available` divided by all registered resources, rounded to a whole percentage |
| Assignee workload | Incomplete tasks grouped by the recorded assignee label, ranked by open task count |
| Status distributions | Counts across the domain's declared incident, priority, resource, and task status/type values |

When a denominator is zero, the corresponding rate is reported as zero percent. Completed tasks are excluded from overdue and due-soon calculations. A task due today is shown in the due-date watchlist, not in the overdue list.

## API

`GET /api/analytics` returns:

- `as_of`: UTC calendar date used for due-date classification.
- `totals`: record counts and due-date counts.
- `summary`: dashboard KPI values.
- `incident_status`, `incident_priority`, `incident_category`: fixed domain distributions.
- `resource_status`, `resource_kind`: resource distributions.
- `task_status`: task lifecycle distribution.
- `workload`: up to eight assignee workload summaries.
- `overdue_items`: up to eight overdue task records.
- `upcoming_items`: up to eight tasks due today or within the next seven calendar days.
- `notes`: metric date basis, data provenance, and operational disclaimer.

The endpoint reads a store snapshot and does not mutate records.

## Dashboard interactions

- Incident status, priority, and category chart rows are buttons. Selecting one applies the matching incident-register filter and scrolls to the register.
- The incident register combines free-text search with status, priority, and category filters. **Clear filters** resets all four controls at once.
- The workload panel ranks assignee labels by the number of incomplete tasks.
- The due-date watchlist separates overdue tasks from upcoming due dates and links to the task board.
- The task board can be sorted by due date, priority, or last update. Completed tasks remain below incomplete work.
- Task rows display overdue, due-today, and due-soon indicators using the same UTC classification supplied by the analytics endpoint.
- The page refresh action reloads the dashboard and analytics snapshot together.

## Data and safety boundaries

These are derived metrics about what has been entered into DRAGON. They do not verify real-world conditions, validate incident severity, confirm actual resource availability, prove that a task was completed, or provide authoritative response advice. The UTC date basis is explicit so task-due calculations are reproducible across browser time zones.

DRAGON remains a single-user, loopback-only planning and exercise workspace. Analytics are not an emergency dispatch, public warning, operational command, or certified life-safety capability.
