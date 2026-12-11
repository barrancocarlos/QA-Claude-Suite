"""TOTP codes for login. Standard library only.

Rules:
  1. Expiry: if fewer than MIN_REMAINING seconds are left in the 30 s window,
     wait for the next window, so the code is still valid when submitted.
  2. Reuse: a code is single-use. If the code of the current window was already
     used for the same secret (by this process, or by login.py / otp_fill.py
     shortly before), wait for the next one. Used windows are recorded in
     .chrome-profiles/.totp-used.json, keyed by a hash, never the secret itself.

Never print the secret or the code.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import struct
import time

from .env import ROOT

PERIOD = 30
DIGITS = 6
MIN_REMAINING = 5

_issued: dict[str, int] = {}  # secret -> time window already used in this process
STATE_FILE = ROOT / ".chrome-profiles" / ".totp-used.json"


def _key(secret: str) -> bytes:
    s = "".join(secret.split()).upper().rstrip("=")
    try:
        return base64.b32decode(s + "=" * (-len(s) % 8))
    except (ValueError, base64.binascii.Error):
        raise ValueError("TOTP secret is not valid base32") from None


def code_at(secret: str, counter: int) -> str:
    digest = hmac.new(_key(secret), struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10 ** DIGITS).zfill(DIGITS)


def _state_id(secret: str) -> str:
    return hashlib.sha256(b"qa-suite-totp:" + _key(secret)).hexdigest()[:16]


def _last_used(secret: str) -> int:
    try:
        saved = json.loads(STATE_FILE.read_text(encoding="utf-8")).get(_state_id(secret), -1)
    except (OSError, ValueError, AttributeError):
        saved = -1
    return max(_issued.get(secret, -1), saved if isinstance(saved, int) else -1)


def _mark_used(secret: str, counter: int) -> None:
    _issued[secret] = counter
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data[_state_id(secret)] = counter
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass  # still protected within this process


def seconds_remaining() -> float:
    return PERIOD - (time.time() % PERIOD)


def fresh_code(secret: str, log=print) -> str:
    """A code with at least MIN_REMAINING seconds left that this process hasn't used yet."""
    if not secret:
        raise ValueError("no TOTP secret")
    _key(secret)  # fail early on a bad secret

    remaining = seconds_remaining()
    if remaining < MIN_REMAINING:
        log(f"  one-time code window has {remaining:.0f}s left, waiting for the next one")
        time.sleep(remaining + 0.5)

    counter = int(time.time() // PERIOD)
    if _last_used(secret) >= counter:
        wait = seconds_remaining() + 1
        log(f"  one-time code already used, waiting {wait:.0f}s for a new one")
        time.sleep(wait)
        counter = int(time.time() // PERIOD)

    _mark_used(secret, counter)
    return code_at(secret, counter)
