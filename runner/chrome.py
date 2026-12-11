"""Start, detect and close Chrome profiles with remote debugging. Standard library only.

No login logic here. login.py will import this module.
"""
from __future__ import annotations

import base64
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from .users import Profile


class ChromeError(Exception):
    pass


def debugger_info(port: int, timeout: float = 1.0) -> dict | None:
    """Return Chrome's /json/version for this port, or None if nothing answers."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=timeout) as r:
            return json.load(r)
    except (urllib.error.URLError, OSError, ValueError):
        return None


def is_running(port: int) -> bool:
    return debugger_info(port) is not None


def start(profile: Profile, chrome_exe: str, *, open_url: bool = True, wait: float = 20.0) -> str:
    """Start the profile unless it's already running. Returns 'started' or 'already running'."""
    if is_running(profile.port):
        return "already running"

    profile.profile_dir.mkdir(parents=True, exist_ok=True)
    url = profile.start_url if (open_url and profile.start_url) else "about:blank"
    args = [
        chrome_exe,
        f"--remote-debugging-port={profile.port}",
        f"--user-data-dir={profile.profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        url,
    ]
    kwargs: dict = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
                    "stderr": subprocess.DEVNULL, "close_fds": True}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen(args, **kwargs)  # detached: Chrome keeps running after this script exits
    except OSError as e:
        raise ChromeError(f"could not start Chrome: {e}") from e

    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if is_running(profile.port):
            return "started"
        time.sleep(0.3)
    raise ChromeError(
        f"port {profile.port} did not open within {wait:.0f}s. If this profile is already open "
        f"in a Chrome window started without the debugging port, close that window and retry."
    )


def close(profile: Profile, wait: float = 10.0) -> str:
    """Close the browser on this port. Returns 'closed' or 'not running'."""
    info = debugger_info(profile.port)
    if info is None:
        return "not running"
    ws_url = info.get("webSocketDebuggerUrl")
    if not ws_url:
        raise ChromeError(f"port {profile.port} answered but gave no webSocketDebuggerUrl")
    _cdp_send(ws_url, {"id": 1, "method": "Browser.close"})

    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if not is_running(profile.port):
            return "closed"
        time.sleep(0.3)
    raise ChromeError(f"browser on port {profile.port} did not close within {wait:.0f}s")


def _cdp_send(ws_url: str, message: dict, timeout: float = 5.0) -> None:
    """Send one CDP command over a minimal WebSocket client (no dependencies)."""
    u = urllib.parse.urlparse(ws_url)
    host, port = u.hostname or "127.0.0.1", u.port or 80
    payload = json.dumps(message).encode()
    if len(payload) > 125:
        raise ChromeError("CDP message too long for the minimal client")

    with socket.create_connection((host, port), timeout=timeout) as sock:
        key = base64.b64encode(os.urandom(16)).decode()
        sock.sendall((
            f"GET {u.path} HTTP/1.1\r\nHost: {host}:{port}\r\n"
            f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        ).encode())
        status = sock.recv(4096).split(b"\r\n", 1)[0]
        if b" 101 " not in status + b" ":
            raise ChromeError(f"WebSocket handshake failed: {status.decode(errors='replace')}")
        mask = os.urandom(4)
        frame = bytes([0x81, 0x80 | len(payload)]) + mask + bytes(
            b ^ mask[i % 4] for i, b in enumerate(payload))
        sock.sendall(frame)
        try:
            sock.recv(4096)  # reply or connection drop; either is fine
        except OSError:
            pass
