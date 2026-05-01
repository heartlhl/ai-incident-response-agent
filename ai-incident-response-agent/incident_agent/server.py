from __future__ import annotations

import json
import mimetypes
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from incident_agent.connectors.filesystem import list_cases, resolve_case_path
from incident_agent.orchestrator import IncidentOrchestrator
from incident_agent.utils.jsonio import write_json


STATIC_DIR = Path(__file__).resolve().parent / "static"


class IncidentHttpHandler(BaseHTTPRequestHandler):
    data_dir: Path = Path(".")
    orchestrator = IncidentOrchestrator()

    def log_message(self, format: str, *args: object) -> None:
        print("%s - - [%s] %s" % (self.client_address[0], self.log_date_time_string(), format % args))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/health":
                self._json({"ok": True})
            elif parsed.path == "/api/incidents":
                self._json({"incidents": list_cases(self.data_dir)})
            elif parsed.path == "/api/analyze":
                query = parse_qs(parsed.query)
                case_ref = query.get("case", [""])[0]
                if not case_ref:
                    self._json({"error": "Missing case query parameter"}, status=400)
                    return
                report = self.orchestrator.analyze(resolve_case_path(case_ref, self.data_dir))
                self._json(report.to_dict())
            elif parsed.path == "/api/export":
                self._export(parsed.query)
            else:
                self._static(parsed.path)
        except Exception as exc:  # pragma: no cover - visible in manual server use
            traceback.print_exc()
            self._json({"error": str(exc)}, status=500)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/save-report":
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                case_ref = payload.get("case")
                if not case_ref:
                    self._json({"error": "Missing case"}, status=400)
                    return
                report = self.orchestrator.analyze(resolve_case_path(case_ref, self.data_dir))
                out_dir = Path(payload.get("out_dir") or "reports") / report.case_id
                write_json(out_dir / "analysis.json", report.to_dict())
                (out_dir / "postmortem.md").write_text(report.artifacts["report_markdown"], encoding="utf-8")
                (out_dir / "postmortem.html").write_text(report.artifacts["report_html"], encoding="utf-8")
                self._json({"ok": True, "out_dir": str(out_dir)})
            else:
                self._json({"error": "Not found"}, status=404)
        except Exception as exc:  # pragma: no cover
            traceback.print_exc()
            self._json({"error": str(exc)}, status=500)

    def _export(self, query_string: str) -> None:
        query = parse_qs(query_string)
        case_ref = query.get("case", [""])[0]
        fmt = query.get("format", ["markdown"])[0]
        report = self.orchestrator.analyze(resolve_case_path(case_ref, self.data_dir))
        if fmt == "json":
            body = json.dumps(report.to_dict(), indent=2, ensure_ascii=False).encode("utf-8")
            content_type = "application/json; charset=utf-8"
            filename = f"{report.case_id}.json"
        elif fmt == "html":
            body = report.artifacts["report_html"].encode("utf-8")
            content_type = "text/html; charset=utf-8"
            filename = f"{report.case_id}.html"
        else:
            body = report.artifacts["report_markdown"].encode("utf-8")
            content_type = "text/markdown; charset=utf-8"
            filename = f"{report.case_id}.md"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Disposition", f"attachment; filename={filename}")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _static(self, path: str) -> None:
        if path in {"", "/"}:
            path = "/index.html"
        if path.startswith("/static/"):
            relative = path.removeprefix("/static/")
        else:
            relative = path.lstrip("/")
        target = (STATIC_DIR / relative).resolve()
        if STATIC_DIR.resolve() not in target.parents and target != STATIC_DIR.resolve():
            self._json({"error": "Invalid static path"}, status=400)
            return
        if not target.exists() or not target.is_file():
            self._json({"error": "Not found"}, status=404)
            return
        content = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(str(target))[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _json(self, data: object, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run_server(data_dir: Path, host: str = "127.0.0.1", port: int = 8765) -> None:
    IncidentHttpHandler.data_dir = data_dir
    server = ThreadingHTTPServer((host, port), IncidentHttpHandler)
    print(f"Incident command center running at http://{host}:{port}")
    print(f"Data directory: {data_dir}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping server...")
    finally:
        server.server_close()

