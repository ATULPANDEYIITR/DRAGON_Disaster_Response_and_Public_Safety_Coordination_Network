# DRAGON backup format

## Purpose and scope

The local dashboard can export the current DRAGON state as a JSON file. The endpoint is read-only and does not change stored records.

- API: `GET /api/export`
- Content type: `application/json; charset=utf-8`
- Access boundary: the existing loopback-only HTTP server and Host-header validation
- Download control: **Export backup** in the dashboard
- Format identifier: `dragon-backup`
- Format version: `1`

The exported `data` object is a defensive snapshot of the local state and includes all records retained in the application JSON document, including the retained activity history. It is not limited to the dashboard's shorter recent-activity view.

## Envelope

A version 1 document has the following structure:

```json
{
  "format": "dragon-backup",
  "format_version": 1,
  "exported_at": "2026-12-29T03:00:00Z",
  "checksum_algorithm": "sha256",
  "checksum": "<64 lowercase hexadecimal characters>",
  "data": {
    "schema_version": 1,
    "incidents": [],
    "resources": [],
    "tasks": [],
    "activity": []
  }
}
```

The timestamp is UTC. The checksum covers only the `data` member. To make the checksum independent of whitespace and object-key order, the data is serialized as UTF-8 JSON with sorted keys, compact separators, Unicode preserved, and non-finite numeric values forbidden. SHA-256 is then calculated over those canonical bytes.

## Verification

The Python helper can verify a decoded envelope without writing or restoring data:

```python
import json
from pathlib import Path

from dragon.backup import verify_backup

document = json.loads(Path("dragon-backup.json").read_text(encoding="utf-8"))
state = verify_backup(document)
print("Verified state schema:", state["schema_version"])
```

The verifier rejects unsupported formats and versions, unsupported algorithms, malformed checksum values, and checksum mismatches. It returns a defensive copy of the data.

## Security and recovery limitations

- A checksum detects changes relative to the checksum value in the same document. It is not a digital signature, keyed message authentication code, or proof of source/authorship.
- An attacker who can replace the data and recompute the checksum can create a matching envelope. Use authenticated, encrypted storage and a separate trusted copy for important backups.
- Export files contain the complete local record set. Treat them as sensitive, restrict access, and avoid putting them in the repository, source control, public issue attachments, or unencrypted shared folders.
- Prefer synthetic or properly de-identified exercise information. Do not export unnecessary personal or medical information.
- The current application has no backup import/restore endpoint. Do not overwrite `data/state.json` with an unverified file. Restore remains a manual recovery procedure requiring a stopped application and a separately validated backup.
- This application remains a single-user local planning/exercise workspace, not an authoritative emergency record or a certified life-safety system.

## Future compatibility

A future restore feature must independently validate the embedded application schema, record-level fields, identifier uniqueness, and task-to-incident references. It must create a recoverable pre-restore backup, reject unsupported migrations, use atomic replacement, and include restore/rollback tests. The presence of a valid SHA-256 checksum alone must never be treated as sufficient validation for restoration.
