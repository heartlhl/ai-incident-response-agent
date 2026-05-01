from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, Iterable, List

from incident_agent.models import IncidentCase
from incident_agent.utils.jsonio import read_json


def iter_case_dirs(data_dir: Path) -> Iterable[Path]:
    if not data_dir.exists():
        return []
    return sorted(path for path in data_dir.iterdir() if (path / "incident.json").exists())


def list_cases(data_dir: Path) -> List[Dict[str, str]]:
    cases = []
    for case_dir in iter_case_dirs(data_dir):
        incident = read_json(case_dir / "incident.json", {})
        cases.append(
            {
                "case_id": incident.get("id", case_dir.name),
                "slug": case_dir.name,
                "title": incident.get("title", case_dir.name),
                "severity": incident.get("severity", "unknown"),
                "service": incident.get("service", "unknown"),
                "started_at": incident.get("started_at", ""),
            }
        )
    return cases


def resolve_case_path(case_ref: str | Path, data_dir: Path | None = None) -> Path:
    path = Path(case_ref)
    if path.exists():
        return path
    if data_dir:
        candidate = data_dir / str(case_ref)
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"Incident case not found: {case_ref}")


def load_case(case_path: str | Path) -> IncidentCase:
    root = Path(case_path)
    incident = read_json(root / "incident.json", {})
    if not incident:
        raise FileNotFoundError(f"Missing incident.json in {root}")

    logs = []
    for path in sorted((root / "logs").glob("*.log")):
        with path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                text = line.rstrip("\n")
                if text.strip():
                    logs.append({"file": str(path.relative_to(root)), "line": line_number, "text": text})

    metrics = []
    for path in sorted((root / "metrics").glob("*.csv")):
        with path.open("r", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            for row_number, row in enumerate(reader, start=2):
                row["file"] = str(path.relative_to(root))
                row["row"] = row_number
                metrics.append(row)

    traces = []
    for path in sorted((root / "traces").glob("*.json")):
        loaded = read_json(path, [])
        if isinstance(loaded, dict):
            loaded = loaded.get("spans", [])
        for index, span in enumerate(loaded):
            if isinstance(span, dict):
                span = dict(span)
                span["file"] = str(path.relative_to(root))
                span["index"] = index
                traces.append(span)

    deployments = read_json(root / "deployments.json", [])
    topology = read_json(root / "topology.json", {})
    chat = _read_text(root / "chat.md")
    runbook = _read_text(root / "runbook.md")

    return IncidentCase(
        case_id=incident.get("id", root.name),
        path=str(root),
        incident=incident,
        logs=logs,
        metrics=metrics,
        traces=traces,
        deployments=deployments if isinstance(deployments, list) else [],
        chat=chat,
        runbook=runbook,
        topology=topology if isinstance(topology, dict) else {},
    )


def _read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")

