# DRAGON
## Disaster Response and Public Safety Coordination Network

DRAGON is a local-first coordination workspace for recording incidents, tracking response resources, assigning follow-up tasks, and maintaining a timestamped operational activity log. It is designed as a planning, exercise, and situational-awareness aid for teams that need one clear view of their work.

> **Safety boundary:** DRAGON is not an emergency dispatch system, public warning platform, emergency-services replacement, or certified life-safety system. It does not contact responders, publish alerts, validate field conditions, or provide authoritative hazard guidance. In an emergency, contact the appropriate emergency services through established channels. Use fictional or appropriately de-identified records for exercises.

## What it includes

- Incident register with category, priority, status, location, and a concise situation summary.
- Resource register for teams, vehicles, equipment, supplies, and facilities.
- Task tracking linked to incidents, with assignee, priority, and status.
- Timestamped activity history for changes made in this workspace.
- Responsive, accessible dashboard with clear empty, loading, and error states.
- Local JSON persistence with atomic writes and no third-party runtime dependencies.
- Versioned JSON backup export with SHA-256 integrity verification and a dashboard download action.
- Operational analytics for overdue work, upcoming due dates, task completion, resource availability, status distributions, and assignee workload.
- Interactive incident filtering by search text, status, priority, and category.
- One-click filter reset, task sorting by due date/priority/recent update, and visual overdue/due-today/due-soon task cues.
- A loopback-only HTTP server, bounded request bodies, input validation, and security headers.

## Requirements

- Python 3.11 or newer.
- Optional: CMake 3.20+ and a C++17 compiler for the companion build check.
- No package installation is required for the Python application or tests.

## Run locally

```bash
python main.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The server binds to loopback by default and is intended for use on the same machine.

To use a different port or data directory, set environment variables before starting:

```bash
# Linux / macOS
DRAGON_PORT=8080 DRAGON_DATA_DIR=./data python main.py

# PowerShell
$env:DRAGON_PORT = "8080"
$env:DRAGON_DATA_DIR = ".\data"
python .\main.py
```

Copy `.env.example` as a reference for supported settings. The application does not automatically load a dotenv file; environment variables are read directly from the process environment.

## Use the workspace

1. Start the local server.
2. Register an incident with a meaningful title, location, category, priority, and short situation summary.
3. Register resources and keep their availability status current.
4. Create tasks and link each task to an incident.
5. Update incident, resource, and task statuses; create prioritized follow-up tasks with due dates.
6. Review the activity timeline for a record of changes made through the application.

Use concise, factual, time-stamped notes. Do not enter unnecessary personal, medical, or otherwise sensitive information. The activity log is an application record, not a legally certified or tamper-proof audit trail.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DRAGON_HOST` | `127.0.0.1` | Bind address. Non-loopback values are rejected. |
| `DRAGON_PORT` | `8000` | HTTP listen port, 1–65535. |
| `DRAGON_DATA_DIR` | `./data` | Directory for `state.json`. Relative paths are resolved from the current working directory. |

The runtime creates the data directory on first write. Back up the data directory while the application is stopped. Do not commit `data/` or live records.

## API overview

The JSON API is same-origin and intended for the bundled interface:

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Process health and schema version |
| GET | `/api/dashboard` | Aggregated dashboard snapshot |
| GET | `/api/analytics` | Derived workspace metrics, distributions, due-date watchlists, and assignee workload |
| GET | `/api/export` | Versioned local backup envelope containing the full JSON state and SHA-256 checksum |
| GET | `/api/incidents` | Incident records (optional `page` and `limit`; includes pagination metadata) |
| POST | `/api/incidents` | Create an incident |
| PATCH | `/api/incidents/{id}` | Update permitted incident fields |
| GET | `/api/resources` | Resource records (optional `page` and `limit`; includes pagination metadata) |
| POST | `/api/resources` | Create a resource |
| PATCH | `/api/resources/{id}` | Update resource status |
| GET | `/api/tasks` | Tasks (optional `page` and `limit`; includes pagination metadata) |
| POST | `/api/tasks` | Create a task |
| PATCH | `/api/tasks/{id}` | Update task status |
| GET | `/api/activity` | Recent activity (optional `page` and `limit`; includes pagination metadata) |

Collection GET endpoints accept optional `page` (default `1`) and `limit` (default `50`, maximum `100`) query parameters and return `items`, `page`, `limit`, `total`, `pages`, `has_previous`, and `has_next`. Incidents support `status`, `priority`, and `category`; resources support `status` and `kind`; tasks support `status` and `priority`; activity supports `entity_type`. Invalid, repeated, or unsupported query parameters return HTTP 400. `/api/analytics` is a read-only derived snapshot using UTC calendar dates; see [docs/ANALYTICS.md](docs/ANALYTICS.md) for metric definitions. Mutating API requests require JSON and reject cross-origin browser requests. Request bodies are limited to 32 KiB. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/ASSESSMENT_AND_ROADMAP.md](docs/ASSESSMENT_AND_ROADMAP.md) for the data model and engineering decisions.

## Tests and quality checks

Run the Python test suite with:

```bash
python -m unittest discover -s tests -v
```

Build the companion C++17 executable with:

```bash
cmake -S . -B build
cmake --build build
./build/dragon-cli
```

On Windows, the executable is typically `build\Debug\dragon-cli.exe` or `build\dragon-cli.exe`, depending on the generator.

GitHub Actions runs the Python tests and CMake build on pushes and pull requests.

## Architecture

- `dragon/`: standard-library HTTP server, validation, JSON-backed storage, backup integrity, and analytics services.
- `web/`: static, same-origin dashboard assets, analytics visualizations, and interactive filters.
- `tests/`: unit and HTTP integration tests.
- `main.py`: application entry point.
- `main.cpp` and `CMakeLists.txt`: small C++17 companion build/smoke target.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/BACKUP_FORMAT.md](docs/BACKUP_FORMAT.md), and [docs/ANALYTICS.md](docs/ANALYTICS.md).

Use **Export backup** in the dashboard to download a complete local JSON snapshot. The checksum detects changes to the exported data but is not a digital signature. Backups contain all local records and should be stored in an access-controlled, encrypted location. The application does not currently restore/import backups.

## Deployment and operational suitability

The current deployment target is a single-user local workstation. The application deliberately binds only to loopback, has no authentication or multi-user authorization layer, and has not undergone independent safety, security, resilience, or field validation. Do **not** expose it to a network, deploy it as an operational emergency-management service, or use it as the sole source of truth for real incidents. A real multi-agency deployment would require an approved hosting model, identity and role controls, encryption, durable database and backup strategy, tamper-evident audit, monitoring, accessibility review, threat modelling, load testing, disaster recovery, integration assurance, and formal operational acceptance.

## Troubleshooting

- **Port already in use:** set `DRAGON_PORT` to another available port.
- **Cannot write data:** verify that the process can write to `DRAGON_DATA_DIR`.
- **State file is invalid:** stop the server and restore a known-good backup. DRAGON intentionally does not overwrite an unreadable state file.
- **Page does not load:** confirm the server is running and open the loopback URL printed at startup.
- **Changes are not visible:** refresh the page; the UI reloads the latest server snapshot.

## License

No license has been added. All rights remain with the repository owner.
