"""Server-side secret storage for the optional LLM provider key.

The API key is written to ``backend/.secrets/llm_api_key`` (git-ignored)
or read from the ``DIVERGE_API_KEY`` environment variable.  It is never
returned by any API response — endpoints only ever expose a mask such as
``sk-1...abcd`` produced by :func:`mask_key`.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Optional

SECRET_DIR = Path(__file__).resolve().parent.parent.parent / ".secrets"
KEY_FILE = SECRET_DIR / "llm_api_key"
ENV_VAR = "DIVERGE_API_KEY"


def save_api_key(key: str) -> None:
    """Persist the key server-side (best-effort permissions)."""
    SECRET_DIR.mkdir(parents=True, exist_ok=True)
    KEY_FILE.write_text(key or "", encoding="utf-8")
    try:
        os.chmod(KEY_FILE, stat.S_IRUSR | stat.S_IWUSR)  # 600 where supported
    except OSError:  # pragma: no cover - e.g. exotic filesystems
        pass


def load_api_key() -> str:
    """Environment variable wins, then the server-side file."""
    env = (os.environ.get(ENV_VAR) or "").strip()
    if env:
        return env
    try:
        if KEY_FILE.exists():
            return KEY_FILE.read_text(encoding="utf-8").strip()
    except OSError:  # pragma: no cover
        pass
    return ""


def clear_api_key() -> None:
    try:
        if KEY_FILE.exists():
            KEY_FILE.unlink()
    except OSError:  # pragma: no cover
        pass


def mask_key(key: Optional[str]) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:4]}...{key[-4:]}"
