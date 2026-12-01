"""Optional LLM client: any endpoint that speaks the "chat completions" HTTP format, called with `requests`.

Configured only through environment variables (read from .env, which is never committed):
    LLM_PROVIDER   none (default) | chat_completions
    LLM_BASE_URL   base URL of the endpoint, e.g. https://<host>/v1
    LLM_MODEL      model name
    LLM_API_KEY    key (never in code, never in the repository)
With LLM_PROVIDER=none (or no key) nothing is called: the agents use the deterministic planner and templates.
This module is the only place in the project that opens a network connection at run time.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load_env() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env", override=False)
    except ImportError:          # python-dotenv is optional
        pass


def mode() -> str:
    _load_env()
    provider = os.environ.get("LLM_PROVIDER", "none").strip().lower() or "none"
    if provider == "none" or not os.environ.get("LLM_API_KEY") or not os.environ.get("LLM_BASE_URL"):
        return "none"
    return provider


def available() -> bool:
    return mode() != "none"


class LLMClient:
    """Minimal chat-completions client. `transport` can be replaced in tests (no network)."""

    def __init__(self, transport=None, timeout: int = 60):
        _load_env()
        self.base_url = os.environ.get("LLM_BASE_URL", "").rstrip("/")
        self.model = os.environ.get("LLM_MODEL", "")
        self.timeout = timeout
        self._transport = transport

    def _post(self, url: str, headers: dict, payload: dict) -> dict:
        if self._transport is not None:
            return self._transport(url, headers, payload)
        import requests
        r = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
        r.raise_for_status()
        return r.json()

    def complete(self, system: str, user: str, temperature: float = 0.0, max_tokens: int = 600) -> str:
        if self._transport is None and not available():
            raise RuntimeError("LLM mode is off (LLM_PROVIDER=none or no key)")
        headers = {"Authorization": f"Bearer {os.environ.get('LLM_API_KEY', '')}", "Content-Type": "application/json",
                   "User-Agent": "shopfully-case-study/1.0"}
        payload = {"model": self.model, "temperature": temperature, "max_tokens": max_tokens,
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        js = self._post(f"{self.base_url}/chat/completions", headers, payload)
        return js["choices"][0]["message"]["content"]

    def complete_json(self, system: str, user: str) -> dict:
        text = self.complete(system, user)
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end < 0:
            raise ValueError("no JSON object in the model answer")
        return json.loads(text[start:end + 1])
