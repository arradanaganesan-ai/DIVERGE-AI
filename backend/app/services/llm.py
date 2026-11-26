"""Optional LLM integration (OpenAI-compatible chat completions).

Design rules:

* The API key is read from server-side configuration and is **never**
  returned by an API response (callers receive a masked form only).
* Every call has a hard timeout and a small retry budget.  On failure we
  raise :class:`LLMUnavailable`; callers must fall back to the built-in
  challenge-pack proposals instead of inventing code themselves.
* Responses are parsed defensively: only fenced Python blocks are
  accepted as generated code.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any

DEFAULT_TIMEOUT = 45.0
DEFAULT_RETRIES = 2
_CODE_BLOCK = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.S)


class LLMUnavailable(RuntimeError):
    """Raised when the configured LLM cannot be reached or answered."""


def mask_key(key: str | None) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:4]}...{key[-4:]}"


class LLMClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        retries: int = DEFAULT_RETRIES,
    ) -> None:
        self.base_url = (base_url or "").rstrip("/")
        self.api_key = api_key or ""
        self.model = model or ""
        self.timeout = timeout
        self.retries = max(0, int(retries))

    # ------------------------------------------------------------------
    @classmethod
    def from_config(cls, config: dict[str, Any] | None) -> "LLMClient | None":
        """Build a client from stored API configuration, or None when the
        configuration is incomplete/disabled."""
        if not config:
            return None
        if not config.get("enabled", True):
            return None
        base_url = (config.get("base_url") or "").strip()
        api_key = (config.get("api_key") or "").strip()
        model = (config.get("model") or "").strip()
        if not base_url or not api_key or not model:
            return None
        if not base_url.startswith(("http://", "https://")):
            return None
        try:
            timeout = float(config.get("timeout_seconds") or DEFAULT_TIMEOUT)
        except (TypeError, ValueError):
            timeout = DEFAULT_TIMEOUT
        return cls(base_url, api_key, model, timeout=timeout)

    # ------------------------------------------------------------------
    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/chat/completions"
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                    raw = resp.read().decode("utf-8", errors="replace")
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise LLMUnavailable("unexpected LLM response shape")
                return data
            except urllib.error.HTTPError as exc:
                detail = ""
                try:
                    detail = exc.read().decode("utf-8", errors="replace")[:400]
                except Exception:  # pragma: no cover - best effort only
                    pass
                last_error = LLMUnavailable(f"LLM HTTP {exc.code}: {detail}")
                # 4xx other than 429 will not improve on retry.
                if exc.code != 429 and 400 <= exc.code < 500:
                    break
            except (urllib.error.URLError, TimeoutError, OSError,
                    json.JSONDecodeError, LLMUnavailable) as exc:
                last_error = exc
            if attempt < self.retries:
                continue
        raise LLMUnavailable(str(last_error or "LLM request failed"))

    def chat(self, system: str, user: str, *, temperature: float = 0.2) -> str:
        if not self.base_url or not self.api_key:
            raise LLMUnavailable("LLM is not configured")
        data = self._post({
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        })
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMUnavailable("LLM response missing choices") from exc
        if not isinstance(content, str) or not content.strip():
            raise LLMUnavailable("LLM returned empty content")
        return content

    def generate_python(self, system: str, user: str) -> str | None:
        """Ask for Python code and extract the first fenced block.

        Returns None (instead of raising) when the model replies with
        something we cannot safely treat as code — callers then fall back
        to pack proposals.  This is what prevents hallucinated code from
        silently entering verification.
        """
        try:
            reply = self.chat(system, user)
        except LLMUnavailable:
            return None
        match = _CODE_BLOCK.search(reply)
        if match:
            code = match.group(1).strip()
            return code or None
        return None
