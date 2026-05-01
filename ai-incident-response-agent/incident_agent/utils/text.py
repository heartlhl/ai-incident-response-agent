from __future__ import annotations

import re
from collections import Counter
from typing import Dict, Iterable, List, Optional


LOG_RE = re.compile(
    r"(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z)\s+"
    r"(?P<level>TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\s+"
    r"(?:\[(?P<service>[^\]]+)\]\s+)?(?P<message>.*)"
)


def clip(text: str, limit: int = 180) -> str:
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def parse_log_line(text: str) -> Optional[Dict[str, str]]:
    match = LOG_RE.search(text.strip())
    if not match:
        return None
    return {
        "timestamp": match.group("timestamp"),
        "level": match.group("level"),
        "service": match.group("service") or "unknown",
        "message": match.group("message"),
    }


def normalize_signature(message: str) -> str:
    text = message.lower()
    text = re.sub(r"\b[0-9a-f]{8,}\b", "<hex>", text)
    text = re.sub(r"\b\d+(?:\.\d+)?\b", "<num>", text)
    text = re.sub(r"trace[_-]?id=[^\s]+", "trace_id=<id>", text)
    text = re.sub(r"request[_-]?id=[^\s]+", "request_id=<id>", text)
    text = re.sub(r"\s+", " ", text).strip()
    return clip(text, 140)


def keyword_hits(text: str, keywords: Iterable[str]) -> List[str]:
    haystack = text.lower()
    return [keyword for keyword in keywords if keyword.lower() in haystack]


def top_terms(items: Iterable[str], limit: int = 10) -> List[Dict[str, object]]:
    counter = Counter(item for item in items if item)
    return [{"term": term, "count": count} for term, count in counter.most_common(limit)]

