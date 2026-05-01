from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from incident_agent.connectors.filesystem import list_cases, resolve_case_path
from incident_agent.orchestrator import IncidentOrchestrator
from incident_agent.server import run_server
from incident_agent.utils.jsonio import write_json


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "sample_incidents"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="incident-agent", description="AI incident response and postmortem agent.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="List available incident cases.")
    list_parser.add_argument("--data", default=str(DEFAULT_DATA_DIR), help="Directory containing incident cases.")

    analyze_parser = subparsers.add_parser("analyze", help="Analyze one incident case.")
    analyze_parser.add_argument("case", help="Case slug or case directory path.")
    analyze_parser.add_argument("--data", default=str(DEFAULT_DATA_DIR), help="Directory containing incident cases.")
    analyze_parser.add_argument("--out", default=None, help="Output directory for report files.")
    analyze_parser.add_argument("--json-only", action="store_true", help="Print JSON to stdout only.")

    serve_parser = subparsers.add_parser("serve", help="Run local web command center.")
    serve_parser.add_argument("--data", default=str(DEFAULT_DATA_DIR), help="Directory containing incident cases.")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8765)

    new_case_parser = subparsers.add_parser("new-case", help="Create a blank incident case skeleton.")
    new_case_parser.add_argument("slug", help="Folder name for the new case.")
    new_case_parser.add_argument("--out", default=str(PROJECT_ROOT / "data" / "local_incidents"))

    doctor_parser = subparsers.add_parser("doctor", help="Check local project readiness.")
    doctor_parser.add_argument("--data", default=str(DEFAULT_DATA_DIR))

    args = parser.parse_args(argv)
    if args.command == "list":
        return _cmd_list(Path(args.data))
    if args.command == "analyze":
        return _cmd_analyze(args)
    if args.command == "serve":
        run_server(data_dir=Path(args.data), host=args.host, port=args.port)
        return 0
    if args.command == "new-case":
        return _cmd_new_case(args.slug, Path(args.out))
    if args.command == "doctor":
        return _cmd_doctor(Path(args.data))
    return 1


def _cmd_list(data_dir: Path) -> int:
    cases = list_cases(data_dir)
    if not cases:
        print(f"No incident cases found under {data_dir}")
        return 1
    for case in cases:
        print(f"{case['slug']:18} {case['severity']:5} {case['service']:16} {case['title']}")
    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    case_path = resolve_case_path(args.case, Path(args.data))
    report = IncidentOrchestrator().analyze(case_path)
    data = report.to_dict()
    if args.json_only:
        import json

        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    out_dir = Path(args.out) if args.out else Path("reports") / report.case_id
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "analysis.json", data)
    (out_dir / "postmortem.md").write_text(report.artifacts["report_markdown"], encoding="utf-8")
    (out_dir / "postmortem.html").write_text(report.artifacts["report_html"], encoding="utf-8")
    print(f"Wrote {out_dir / 'analysis.json'}")
    print(f"Wrote {out_dir / 'postmortem.md'}")
    print(f"Wrote {out_dir / 'postmortem.html'}")
    return 0


def _cmd_new_case(slug: str, out_dir: Path) -> int:
    target = out_dir / slug
    if target.exists():
        print(f"Case already exists: {target}")
        return 1
    (target / "logs").mkdir(parents=True)
    (target / "metrics").mkdir()
    (target / "traces").mkdir()
    write_json(
        target / "incident.json",
        {
            "id": slug.upper().replace("-", "_"),
            "title": "Describe the incident",
            "severity": "SEV2",
            "service": "service-name",
            "started_at": "2026-05-01T00:00:00Z",
            "detected_at": "2026-05-01T00:05:00Z",
            "resolved_at": None,
            "symptoms": ["Describe user-visible symptom"],
            "impacted_kpis": ["Describe impacted metric"],
            "alerts": [],
            "initial_hypotheses": [],
        },
    )
    write_json(target / "deployments.json", [])
    write_json(target / "topology.json", {"services": [], "dependencies": []})
    (target / "chat.md").write_text("[2026-05-01T00:05:00Z] IC: Incident bridge opened.\n", encoding="utf-8")
    (target / "runbook.md").write_text("# Runbook\n\nAdd service-specific checks here.\n", encoding="utf-8")
    print(f"Created {target}")
    return 0


def _cmd_doctor(data_dir: Path) -> int:
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Data dir: {data_dir}")
    print(f"Sample cases: {len(list_cases(data_dir))}")
    print(f"Python package: {'ok' if (PROJECT_ROOT / 'incident_agent').exists() else 'missing'}")
    print(f"Static UI: {'ok' if (PROJECT_ROOT / 'incident_agent' / 'static' / 'index.html').exists() else 'missing'}")
    print(f"Zip support: {'ok' if shutil.which('powershell') or shutil.which('pwsh') else 'check manually'}")
    return 0

