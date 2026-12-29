"""Loopback-only HTTP API and static dashboard server."""
from __future__ import annotations

import ipaddress
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .backup import build_backup
from .store import DataStore, ValidationError

MAX_BODY_BYTES = 32 * 1024
WEB_ROOT = Path(__file__).resolve().parent.parent / "web"
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/assets/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/assets/app.js": ("app.js", "text/javascript; charset=utf-8"),
}

def _reject_duplicate_json_keys(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key.")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"Non-standard JSON constant '{value}' is not supported.")



class DragonHandler(BaseHTTPRequestHandler):
    store: DataStore
    server_version = "DRAGON"
    sys_version = ""

    def log_message(self, format_string: str, *args: object) -> None:
        # Standard access logging avoids request bodies and record content.
        super().log_message(format_string, *args)

    def _headers(self, content_type: str, length: int, status: int) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _send(self, body: bytes, content_type: str, status: int = 200) -> None:
        self._headers(content_type, len(body), status)
        self.wfile.write(body)

    def _json(self, value: object, status: int = 200) -> None:
        encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send(encoded, "application/json; charset=utf-8", status)

    def _error(self, message: str, status: int) -> None:
        self._json({"error": {"message": message, "status": status}}, status)

    def _read_json(self) -> dict:
        if self.headers.get_content_type() != "application/json":
            raise RequestProblem("Content-Type must be application/json.", 415)
        length_headers = self.headers.get_all("Content-Length", [])
        if not length_headers:
            raise RequestProblem("Content-Length is required.", 411)
        if len(length_headers) != 1:
            raise RequestProblem("Multiple Content-Length headers are not allowed.", 400)
        raw_length = length_headers[0]
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise RequestProblem("Invalid Content-Length.", 400) from exc
        if length < 0:
            raise RequestProblem("Invalid Content-Length.", 400)
        if length > MAX_BODY_BYTES:
            raise RequestProblem("Request body exceeds 32 KiB.", 413)
        try:
            payload = json.loads(
                self.rfile.read(length).decode("utf-8"),
                object_pairs_hook=_reject_duplicate_json_keys,
                parse_constant=_reject_json_constant,
            )
        except (UnicodeDecodeError, ValueError) as exc:
            raise RequestProblem("Request body must be valid UTF-8 JSON.", 400) from exc
        if not isinstance(payload, dict):
            raise RequestProblem("JSON body must be an object.", 400)
        return payload

    def _check_host(self) -> None:
        parsed = urlsplit("//" + self.headers.get("Host", ""))
        try:
            supplied_port = parsed.port
        except ValueError as exc:
            raise RequestProblem("Invalid Host header.", 400) from exc
        expected_port = self.server.server_address[1]
        if parsed.hostname != "127.0.0.1" or parsed.username or parsed.password or supplied_port not in (None, expected_port):
            raise RequestProblem("Host header must target this local DRAGON instance.", 403)

    def _check_origin(self) -> None:
        self._check_host()
        origin = self.headers.get("Origin")
        if not origin:
            return
        parsed = urlsplit(origin)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.netloc.lower() != self.headers.get("Host", "").lower():
            raise RequestProblem("Cross-origin mutation rejected.", 403)

    def _path(self) -> str:
        return urlsplit(self.path).path

    def _problem(self, exc: Exception) -> None:
        if isinstance(exc, RequestProblem):
            self._error(str(exc), exc.status)
        elif isinstance(exc, ValidationError):
            self._error(str(exc), 400)
        elif isinstance(exc, KeyError):
            self._error(str(exc).strip("'") or "Record not found.", 404)
        else:
            self.log_error("Request failed: %s", type(exc).__name__)
            self._error("The request could not be completed.", 500)

    def do_GET(self) -> None:
        try:
            self._check_host()
        except RequestProblem as exc:
            self._problem(exc)
            return
        path = self._path()
        if path in ASSETS:
            filename, content_type = ASSETS[path]
            try:
                content = (WEB_ROOT / filename).read_bytes()
            except OSError:
                self._error("Dashboard asset unavailable.", 500)
                return
            self._send(content, content_type)
            return
        try:
            if path == "/api/health":
                self._json({"status": "ok", "schema_version": 1})
            elif path == "/api/dashboard":
                self._json(self.store.dashboard())
            elif path == "/api/export":
                self._json(build_backup(self.store.snapshot()))
            elif path == "/api/incidents":
                self._json({"items": self.store.list_records("incidents")})
            elif path == "/api/resources":
                self._json({"items": self.store.list_records("resources")})
            elif path == "/api/tasks":
                self._json({"items": self.store.list_records("tasks")})
            elif path == "/api/activity":
                self._json({"items": self.store.list_records("activity")})
            else:
                self._error("Route not found.", 404)
        except Exception as exc:
            self._problem(exc)

    def do_POST(self) -> None:
        try:
            self._check_origin()
            payload = self._read_json()
            path = self._path()
            if path == "/api/incidents":
                self._json({"item": self.store.create_incident(payload)}, 201)
            elif path == "/api/resources":
                self._json({"item": self.store.create_resource(payload)}, 201)
            elif path == "/api/tasks":
                self._json({"item": self.store.create_task(payload)}, 201)
            else:
                self._error("Route not found.", 404)
        except Exception as exc:
            self._problem(exc)

    def do_PATCH(self) -> None:
        try:
            self._check_origin()
            payload = self._read_json()
            parts = self._path().strip("/").split("/")
            if len(parts) != 3 or parts[0] != "api":
                self._error("Route not found.", 404)
                return
            collection, record_id = parts[1], parts[2]
            if collection == "incidents":
                item = self.store.update_incident(record_id, payload)
            elif collection == "resources":
                item = self.store.update_resource(record_id, payload)
            elif collection == "tasks":
                item = self.store.update_task(record_id, payload)
            else:
                self._error("Route not found.", 404)
                return
            self._json({"item": item})
        except Exception as exc:
            self._problem(exc)


class RequestProblem(Exception):
    def __init__(self, message: str, status: int):
        super().__init__(message)
        self.status = status


class DragonHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def create_server(host: str, port: int, data_dir: str | Path) -> DragonHTTPServer:
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError("DRAGON_HOST must be the loopback address 127.0.0.1.") from exc
    if not address.is_loopback or address.version != 4:
        raise ValueError("DRAGON_HOST must be the loopback address 127.0.0.1.")
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError("port must be an integer between 0 and 65535.")
    store = DataStore(Path(data_dir) / "state.json")

    class BoundHandler(DragonHandler):
        pass

    BoundHandler.store = store
    return DragonHTTPServer((host, port), BoundHandler)


def run_server() -> None:
    host = os.environ.get("DRAGON_HOST", "127.0.0.1")
    try:
        port = int(os.environ.get("DRAGON_PORT", "8000"))
    except ValueError as exc:
        raise ValueError("DRAGON_PORT must be an integer between 1 and 65535.") from exc
    if not 1 <= port <= 65535:
        raise ValueError("DRAGON_PORT must be an integer between 1 and 65535.")
    data_dir = os.environ.get("DRAGON_DATA_DIR", "./data")
    server = create_server(host, port, data_dir)
    print(f"DRAGON local workspace: http://{host}:{server.server_address[1]}")
    print("Local-only workspace. Not an emergency dispatch or public alerting system. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping DRAGON.")
    finally:
        server.server_close()
