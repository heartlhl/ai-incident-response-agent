from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol


class LLMProvider(Protocol):
    def complete(self, system: str, user: str) -> str:
        ...


@dataclass
class OfflineReasoner:
    """Deterministic fallback used by default."""

    def complete(self, system: str, user: str) -> str:
        return "Offline reasoner active. Structured agent artifacts were generated without a remote LLM."


@dataclass
class OpenAICompatibleProvider:
    api_key: str
    model: str
    base_url: str = "https://api.openai.com"
    timeout_seconds: int = 30

    def complete(self, system: str, user: str) -> str:
        endpoint = self.base_url.rstrip("/") + "/v1/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.2,
        }
        request = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise RuntimeError(f"LLM request failed: {exc}") from exc
        return data["choices"][0]["message"]["content"]


def get_provider_from_env() -> LLMProvider:
    provider = os.getenv("INCIDENT_AGENT_LLM_PROVIDER", "offline").lower()
    if provider == "openai_compatible":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required for openai_compatible provider")
        return OpenAICompatibleProvider(
            api_key=api_key,
            model=os.getenv("INCIDENT_AGENT_LLM_MODEL", "gpt-4.1-mini"),
            base_url=os.getenv("INCIDENT_AGENT_LLM_BASE_URL", "https://api.openai.com"),
        )
    return OfflineReasoner()

