import json
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from dragon.backup import verify_backup
from dragon.server import create_server


class ApiIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.server = create_server("127.0.0.1", 0, self.temporary.name)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temporary.cleanup()

    def request(self, method, path, payload=None, content_type="application/json", origin=None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {}
        if body is not None:
            headers["Content-Type"] = content_type
        if origin:
            headers["Origin"] = origin
        request = Request(self.base + path, data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8"))

    def raw_request(self, method, path, body, content_type="application/json"):
        request = Request(
            self.base + path,
            data=body,
            headers={"Content-Type": content_type},
            method=method,
        )
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8"))

    def test_health_and_static_dashboard(self):
        status, health = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["status"], "ok")
        with urlopen(self.base + "/", timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"DRAGON", response.read())
        with urlopen(self.base + "/assets/analytics.js", timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"DragonAnalytics", response.read())

    def test_export_returns_verifiable_snapshot(self):
        status, created = self.request("POST", "/api/incidents", {
            "title": "Backup exercise record",
            "location": "Training sector",
            "category": "Infrastructure",
        })
        self.assertEqual(status, 201)

        status, backup = self.request("GET", "/api/export")
        self.assertEqual(status, 200)
        self.assertEqual(backup["format"], "dragon-backup")
        state = verify_backup(backup)
        self.assertEqual(state["schema_version"], 1)
        self.assertEqual(state["incidents"][0]["id"], created["item"]["id"])

    def test_incident_list_supports_bounded_pagination(self):
        for index in range(3):
            status, _ = self.request("POST", "/api/incidents", {
                "title": f"Pagination exercise {index}",
                "location": "Training sector",
                "category": "Other",
            })
            self.assertEqual(status, 201)

        status, page = self.request("GET", "/api/incidents?page=2&limit=2")
        self.assertEqual(status, 200)
        self.assertEqual(len(page["items"]), 1)
        self.assertEqual(page["page"], 2)
        self.assertEqual(page["limit"], 2)
        self.assertEqual(page["total"], 3)
        self.assertEqual(page["pages"], 2)
        self.assertTrue(page["has_previous"])
        self.assertFalse(page["has_next"])

    def test_collection_lists_support_validated_domain_filters(self):
        for title, priority, status in (
            ("Open critical record", "P1", "Open"),
            ("Resolved routine record", "P4", "Resolved"),
        ):
            result_status, _ = self.request("POST", "/api/incidents", {
                "title": title,
                "location": "Training sector",
                "category": "Flood",
                "priority": priority,
                "status": status,
            })
            self.assertEqual(result_status, 201)

        status, filtered = self.request(
            "GET",
            "/api/incidents?status=Open&priority=P1&category=Flood",
        )
        self.assertEqual(status, 200)
        self.assertEqual(filtered["total"], 1)
        self.assertEqual(filtered["filters"], {
            "status": "Open",
            "priority": "P1",
            "category": "Flood",
        })
        self.assertEqual(filtered["items"][0]["title"], "Open critical record")

        result_status, _ = self.request("POST", "/api/resources", {
            "name": "Training vehicle",
            "kind": "Vehicle",
            "location": "Training base",
            "status": "Available",
        })
        self.assertEqual(result_status, 201)
        status, resources = self.request("GET", "/api/resources?kind=Vehicle&status=Available")
        self.assertEqual(status, 200)
        self.assertEqual(resources["total"], 1)
        self.assertEqual(resources["items"][0]["kind"], "Vehicle")

    def test_collection_filters_reject_unknown_values_and_wrong_collection_fields(self):
        for path in (
            "/api/incidents?status=Unknown",
            "/api/resources?priority=P1",
            "/api/tasks?kind=Vehicle",
            "/api/activity?entity_type=operator",
        ):
            with self.subTest(path=path):
                status, response = self.request("GET", path)
                self.assertEqual(status, 400)
                self.assertIn("error", response)

    def test_pagination_rejects_invalid_query_parameters(self):
        invalid_paths = (
            "/api/incidents?page=0",
            "/api/incidents?limit=101",
            "/api/incidents?page=1&page=2",
            "/api/incidents?sort=priority",
            "/api/incidents?page=abc",
        )
        for path in invalid_paths:
            with self.subTest(path=path):
                status, response = self.request("GET", path)
                self.assertEqual(status, 400)
                self.assertIn("error", response)

    def test_analytics_endpoint_returns_derived_workspace_metrics(self):
        status, incident = self.request("POST", "/api/incidents", {
            "title": "Analytics exercise incident",
            "location": "Training sector",
            "category": "Flood",
            "priority": "P1",
        })
        self.assertEqual(status, 201)
        status, _ = self.request("POST", "/api/resources", {
            "name": "Analytics exercise vehicle",
            "kind": "Vehicle",
            "status": "Available",
            "location": "Training base",
        })
        self.assertEqual(status, 201)
        status, _ = self.request("POST", "/api/tasks", {
            "title": "Analytics exercise task",
            "incident_id": incident["item"]["id"],
            "assignee": "Planning Cell",
            "priority": "P2",
        })
        self.assertEqual(status, 201)
        status, analytics = self.request("GET", "/api/analytics")
        self.assertEqual(status, 200)
        self.assertEqual(analytics["totals"]["incidents"], 1)
        self.assertEqual(analytics["totals"]["resources"], 1)
        self.assertEqual(analytics["totals"]["tasks"], 1)
        self.assertEqual(analytics["summary"]["open_incidents"], 1)
        self.assertEqual(analytics["summary"]["critical_incidents"], 1)
        self.assertEqual(analytics["summary"]["resource_availability_rate"], 100)
        self.assertEqual(analytics["workload"][0]["assignee"], "Planning Cell")
        self.assertEqual(analytics["task_status"][0]["label"], "Planned")

    def test_create_incident_and_read_dashboard(self):
        status, created = self.request("POST", "/api/incidents", {
            "title": "Bridge inspection",
            "location": "North sector",
            "category": "Infrastructure",
            "priority": "P2",
        })
        self.assertEqual(status, 201)
        self.assertIn("id", created["item"])
        status, dashboard = self.request("GET", "/api/dashboard")
        self.assertEqual(status, 200)
        self.assertEqual(dashboard["incident_count"], 1)

    def test_create_and_update_task_status(self):
        _, incident = self.request("POST", "/api/incidents", {
            "title": "Access route check",
            "location": "North sector",
            "category": "Infrastructure",
        })
        _, created = self.request("POST", "/api/tasks", {
            "title": "Verify alternate route",
            "incident_id": incident["item"]["id"],
            "assignee": "Planning Cell",
        })
        task_id = created["item"]["id"]
        status, updated = self.request("PATCH", "/api/tasks/" + task_id, {"status": "Completed"})
        self.assertEqual(status, 200)
        self.assertEqual(updated["item"]["status"], "Completed")

    def test_rejects_duplicate_json_object_keys(self):
        body = b'{"title":"First title","title":"Second title","location":"North sector"}'
        status, response = self.raw_request("POST", "/api/incidents", body)
        self.assertEqual(status, 400)
        self.assertIn("error", response)

    def test_rejects_non_standard_json_constants(self):
        status, response = self.raw_request("POST", "/api/incidents", b'{"title":NaN}')
        self.assertEqual(status, 400)
        self.assertIn("error", response)

    def test_rejects_invalid_content_type(self):
        status, body = self.request("POST", "/api/incidents", {}, content_type="text/plain")
        self.assertEqual(status, 415)
        self.assertIn("error", body)

    def test_rejects_cross_origin_mutation(self):
        status, body = self.request("POST", "/api/incidents", {}, origin="https://attacker.example")
        self.assertEqual(status, 403)
        self.assertIn("error", body)

    def test_rejects_untrusted_host_header(self):
        request = Request(self.base + "/api/health", headers={"Host": "attacker.example"}, method="GET")
        with self.assertRaises(HTTPError) as raised:
            urlopen(request, timeout=3)
        self.assertEqual(raised.exception.code, 403)

    def test_rejects_unknown_route(self):
        status, _ = self.request("GET", "/api/not-a-route")
        self.assertEqual(status, 404)

    def test_rejects_request_body_over_limit(self):
        status, body = self.request("POST", "/api/incidents", {
            "title": "x" * 40000,
            "location": "North sector",
        })
        self.assertEqual(status, 413)
        self.assertIn("error", body)

    def test_security_headers_are_present(self):
        with urlopen(self.base + "/api/health", timeout=3) as response:
            self.assertEqual(response.headers.get("X-Frame-Options"), "DENY")
            self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertIn("frame-ancestors 'none'", response.headers.get("Content-Security-Policy", ""))

    def test_non_loopback_bind_is_rejected(self):
        with self.assertRaises(ValueError):
            create_server("0.0.0.0", 8000, self.temporary.name)


if __name__ == "__main__":
    unittest.main()
