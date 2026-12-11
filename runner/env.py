"""Minimal .env reader. Standard library only.

.env rules: KEY=VALUE lines, '#' comments, whitespace trimmed,
plus: optional 'export ' prefix, matching quotes stripped, BOM and CRLF handled.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # qa-suite/


def load_env(path: str | Path | None = None) -> dict[str, str]:
    path = Path(path) if path else ROOT / ".env"
    if not path.is_file():
        raise FileNotFoundError(f"No .env file at {path} (copy .env.example to .env)")

    env: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        env[key] = value
    return env
