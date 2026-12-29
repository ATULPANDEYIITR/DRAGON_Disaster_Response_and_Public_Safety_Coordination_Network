import json
from concurrent.futures import ThreadPoolExecutor
import tempfile
import unittest
from pathlib import Path

from dragon.store import DataStore, ValidationError


class DataStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary.name) / "state.json"
        self.store = DataStore(self.path)

    def tearDown(self):
        self.temporary.cleanup()

    def create_incident(self):
        return self.store.create_incident({
            "title": "River level monitoring",
            "location": "Sector 4",
            "category": "Flood",
            "priority": "P1",
            "summary": "Training exercise record",
        })

    def test_create_incident_and_dashboard_counts(self):
        incident = self.create_incident()
        dashboard = self.store.dashboard()
        self.assertEqual(incident["status"], "Open")
        self.assertEqual(dashboard["open_incidents"], 1)
        self.assertEqual(dashboard["critical_incidents"], 1)
        self.assertEqual(dashboard["incident_count"], 1)

    def test_rejects_short_title_and_unknown_fields(self):
        with self.assertRaises(ValidationError):
            self.store.create_incident({"title": "no", "location": "Sector 4"})
        with self.assertRaises(ValidationError):
            self.store.create_incident({
                "title": "Incident title",
                "location": "Sector 4",
                "unexpected": "not allowed",
            })

    def test_update_incident_records_activity(self):
        incident = self.create_incident()
        updated = self.store.update_incident(incident["id"], {"status": "Monitoring"})
        self.assertEqual(updated["status"], "Monitoring")
        self.assertEqual(self.store.list_records("activity")[0]["entity_id"], incident["id"])

    def test_create_resource_and_update_status(self):
        resource = self.store.create_resource({
            "name": "Response Team Alpha",
            "kind": "Team",
            "location": "Base 1",
        })
        self.assertEqual(self.store.dashboard()["available_resources"], 1)
        updated = self.store.update_resource(resource["id"], {"status": "Assigned"})
        self.assertEqual(updated["status"], "Assigned")
        self.assertEqual(self.store.dashboard()["available_resources"], 0)

    def test_task_must_reference_existing_incident(self):
        with self.assertRaises(ValidationError):
            self.store.create_task({
                "title": "Check access route",
                "incident_id": "00000000-0000-0000-0000-000000000000",
                "assignee": "Team Alpha",
            })

    def test_task_creation_and_status_aggregate(self):
        incident = self.create_incident()
        task = self.store.create_task({
            "title": "Verify alternate route",
            "incident_id": incident["id"],
            "assignee": "Team Alpha",
            "status": "Active",
            "due_date": "2026-12-31",
        })
        self.assertEqual(task["status"], "Active")
        self.assertEqual(self.store.dashboard()["active_tasks"], 1)

    def test_update_task_status_records_activity(self):
        incident = self.create_incident()
        task = self.store.create_task({
            "title": "Confirm assembly point",
            "incident_id": incident["id"],
            "assignee": "Planning Cell",
        })
        updated = self.store.update_task(task["id"], {"status": "Completed"})
        self.assertEqual(updated["status"], "Completed")
        self.assertEqual(self.store.list_records("activity")[0]["entity_type"], "task")

    def test_rejects_noncanonical_or_non_string_due_dates(self):
        incident = self.create_incident()
        invalid_dates = ("20261231", "2026-W01-1", 20261231, False)
        for due_date in invalid_dates:
            with self.subTest(due_date=due_date):
                with self.assertRaises(ValidationError):
                    self.store.create_task({
                        "title": "Check date validation",
                        "incident_id": incident["id"],
                        "assignee": "Planning Cell",
                        "due_date": due_date,
                    })

    def test_null_due_date_is_normalized_to_empty_string(self):
        incident = self.create_incident()
        task = self.store.create_task({
            "title": "Check optional due date",
            "incident_id": incident["id"],
            "assignee": "Planning Cell",
            "due_date": None,
        })
        self.assertEqual(task["due_date"], "")

    def test_concurrent_mutations_are_serialized_and_persisted(self):
        def create_record(index):
            return self.store.create_incident({
                "title": f"Concurrent exercise record {index}",
                "location": "Training sector",
                "category": "Other",
            })

        with ThreadPoolExecutor(max_workers=8) as executor:
            records = list(executor.map(create_record, range(24)))

        self.assertEqual(len(records), 24)
        self.assertEqual(len({record["id"] for record in records}), 24)
        self.assertEqual(len(self.store.list_records("incidents")), 24)
        self.assertEqual(len(self.store.list_records("activity")), 24)

        reopened = DataStore(self.path)
        self.assertEqual(len(reopened.list_records("incidents")), 24)
        self.assertEqual(len({record["id"] for record in reopened.list_records("incidents")}), 24)

    def test_persistence_survives_store_reopen(self):
        self.create_incident()
        reopened = DataStore(self.path)
        self.assertEqual(len(reopened.list_records("incidents")), 1)

    def test_corrupt_state_fails_closed(self):
        self.path.write_text("{broken", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            DataStore(self.path)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{broken")

    def test_malformed_persisted_record_fails_closed(self):
        self.create_incident()
        state = json.loads(self.path.read_text(encoding="utf-8"))
        state["incidents"][0]["priority"] = "P9"
        self.path.write_text(json.dumps(state), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "malformed 'incidents'"):
            DataStore(self.path)

    def test_duplicate_persisted_identifiers_fail_closed(self):
        self.create_incident()
        state = json.loads(self.path.read_text(encoding="utf-8"))
        state["incidents"].append(dict(state["incidents"][0]))
        self.path.write_text(json.dumps(state), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "malformed 'incidents'"):
            DataStore(self.path)

    def test_orphaned_task_relationship_fails_closed(self):
        incident = self.create_incident()
        self.store.create_task({
            "title": "Verify persisted relationship",
            "incident_id": incident["id"],
            "assignee": "Planning Cell",
        })
        state = json.loads(self.path.read_text(encoding="utf-8"))
        state["tasks"][0]["incident_id"] = "00000000-0000-0000-0000-000000000001"
        self.path.write_text(json.dumps(state), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "malformed 'tasks'"):
            DataStore(self.path)

    def test_malformed_activity_relationship_fails_closed(self):
        self.create_incident()
        state = json.loads(self.path.read_text(encoding="utf-8"))
        state["activity"][0]["entity_id"] = "00000000-0000-0000-0000-000000000001"
        self.path.write_text(json.dumps(state), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "malformed 'activity'"):
            DataStore(self.path)

    def test_invalid_schema_fails_closed(self):
        self.path.write_text(json.dumps({"schema_version": 999}), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            DataStore(self.path)


if __name__ == "__main__":
    unittest.main()
