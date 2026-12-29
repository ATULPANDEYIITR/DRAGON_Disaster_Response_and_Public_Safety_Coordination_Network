"""Tests for derived workspace analytics."""
import unittest
from datetime import date

from dragon.analytics import build_analytics


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.state = {
            "schema_version": 1,
            "incidents": [
                {"id": "i-1", "title": "Open flood record", "category": "Flood", "priority": "P1", "status": "Open"},
                {"id": "i-2", "title": "Resolved fire record", "category": "Fire", "priority": "P2", "status": "Resolved"},
            ],
            "resources": [
                {"id": "r-1", "name": "Available team", "kind": "Team", "status": "Available"},
                {"id": "r-2", "name": "Assigned vehicle", "kind": "Vehicle", "status": "Assigned"},
            ],
            "tasks": [
                {"id": "t-1", "title": "Overdue task", "incident_id": "i-1", "assignee": "Alpha", "priority": "P1", "status": "Active", "due_date": "2026-12-28"},
                {"id": "t-2", "title": "Due today task", "incident_id": "i-1", "assignee": "Alpha", "priority": "P2", "status": "Planned", "due_date": "2026-12-29"},
                {"id": "t-3", "title": "Due soon task", "incident_id": "i-1", "assignee": "Bravo", "priority": "P3", "status": "Blocked", "due_date": "2027-01-02"},
                {"id": "t-4", "title": "Completed task", "incident_id": "i-2", "assignee": "Bravo", "priority": "P2", "status": "Completed", "due_date": "2026-12-27"},
            ],
            "activity": [],
        }

    def test_summary_and_distributions(self):
        result = build_analytics(self.state, as_of=date(2026, 12, 29))
        self.assertEqual(result["summary"]["open_incidents"], 1)
        self.assertEqual(result["summary"]["critical_incidents"], 1)
        self.assertEqual(result["summary"]["overdue_tasks"], 1)
        self.assertEqual(result["summary"]["due_today_tasks"], 1)
        self.assertEqual(result["summary"]["due_next_7_days"], 1)
        self.assertEqual(result["summary"]["task_completion_rate"], 25)
        self.assertEqual(result["summary"]["resource_availability_rate"], 50)
        self.assertEqual(result["task_status"][0], {"label": "Planned", "count": 1})

    def test_completed_tasks_are_excluded_from_due_lists(self):
        result = build_analytics(self.state, as_of=date(2026, 12, 29))
        ids = {item["id"] for item in result["overdue_items"] + result["upcoming_items"]}
        self.assertNotIn("t-4", ids)

    def test_workload_is_ranked_and_completed_tasks_excluded(self):
        result = build_analytics(self.state, as_of=date(2026, 12, 29))
        self.assertEqual(result["workload"][0]["assignee"], "Alpha")
        self.assertEqual(result["workload"][0]["open_tasks"], 2)
        self.assertEqual(result["workload"][0]["overdue_tasks"], 1)

    def test_empty_state_has_zero_percentages(self):
        result = build_analytics({"incidents": [], "resources": [], "tasks": [], "activity": []}, as_of=date(2026, 12, 29))
        self.assertEqual(result["summary"]["task_completion_rate"], 0)
        self.assertEqual(result["summary"]["resource_availability_rate"], 0)
        self.assertEqual(len(result["incident_status"]), 4)
        self.assertEqual(len(result["task_status"]), 4)


if __name__ == "__main__":
    unittest.main()
