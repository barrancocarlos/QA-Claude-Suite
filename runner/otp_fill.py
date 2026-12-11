"""Type a fresh one-time code into the code field open in a user's window.

    python runner/otp_fill.py checker

For codes asked inside the app (four-eyes approval, Finance "Verify operation").
Claude runs this instead of typing a code, so it never sees one. It only fills
the field: it does not click Approve / Confirm. Never prints the code.

Exit code 0 when the code was entered.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):  # allow "python runner/otp_fill.py" from qa-suite
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "runner"

from runner import chrome  # noqa: E402
from runner.env import load_env  # noqa: E402
from runner.totp import DIGITS, fresh_code  # noqa: E402
from runner.users import USERS, ConfigError, resolve  # noqa: E402

try:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright
except ImportError:
    print("error: Playwright for Python is not installed. Run: pip install playwright", file=sys.stderr)
    sys.exit(1)

# Where to look for the code field, in order. Change if the forms change.
CODE_FIELDS = [
    'input[autocomplete="one-time-code"]',
    'input[name="otp"]',
    'input[name="code"]',
    'input[name="totp"]',
    'input[inputmode="numeric"]',
]


def visible_fields(page, selector: str) -> list:
    out = []
    try:
        for loc in page.locator(selector).all():
            if loc.is_visible() and loc.is_editable():
                out.append(loc)
    except PlaywrightError:
        pass
    return out


def find_field(context, selectors: list[str]):
    """First tab with a visible code field. Returns (page, fields) or (None, [])."""
    for page in context.pages:
        if page.url.startswith(("chrome-extension:", "devtools:")):
            continue
        for sel in selectors:
            fields = visible_fields(page, sel)
            if fields:
                return page, fields
    return None, []


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Type a fresh one-time code into a user's window.")
    p.add_argument("user", help=f"one of: {', '.join(USERS)}")
    p.add_argument("--selector", help="CSS selector of the code field (default: common code fields)")
    p.add_argument("--env", help="path to .env (default: qa-suite/.env)")
    a = p.parse_args(argv)

    name = a.user.lower()
    try:
        env = load_env(a.env)
        profile = resolve(name, env)
    except (ConfigError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    key = f"{profile.user.prefix}_TOTP_SECRET"
    secret = env.get(key, "").strip()
    if not secret:
        print(f"{name}: FAILED: {key} not set in .env")
        return 1
    if not chrome.is_running(profile.port):
        print(f"{name}: FAILED: window not running (port {profile.port})")
        return 1

    selectors = [a.selector] if a.selector else CODE_FIELDS
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{profile.port}")
        try:
            page, fields = find_field(browser.contexts[0], selectors)
            if not fields:
                print(f"{name}: FAILED: no visible one-time code field in this window")
                return 1

            code = fresh_code(secret, log=lambda m: print(f"{name}: {m.strip()}"))
            split = len(fields) >= DIGITS and all(f.get_attribute("maxlength") == "1" for f in fields)
            if split:  # one box per digit: type into the first, the page moves focus
                fields[0].click()
                page.keyboard.type(code, delay=50)
            else:
                fields[0].fill(code)
            print(f"{name}: code entered")
            return 0
        except (PlaywrightError, ValueError) as e:
            msg = str(e).strip().splitlines()[0] if str(e).strip() else "unknown error"
            print(f"{name}: FAILED: {msg.replace(secret, '***')}")
            return 1
        finally:
            browser.close()  # only disconnects, the window stays open


if __name__ == "__main__":
    sys.exit(main())
