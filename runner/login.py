"""Log test users in, inside their own Chrome window, and check their sessions.

    python runner/login.py admin checker     log these users in
    python runner/login.py all               log everyone in
    python runner/login.py --check           OK / EXPIRED / NOT RUNNING per user
    python runner/login.py --check --fix     log in only the users that need it
    python runner/login.py --check --json    same as --check, as JSON (for the control page)

Attaches to each user's Chrome (started by browsers.py / chrome.py) with
connect_over_cdp, so the login stays in that window. Never prints passwords,
TOTP secrets or codes. Exit code 0 when every user ends up OK.

Requires: pip install playwright   (no "playwright install" needed)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

if __package__ in (None, ""):  # allow "python runner/login.py" from qa-suite
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "runner"

from runner import chrome  # noqa: E402
from runner.env import load_env  # noqa: E402
from runner.totp import fresh_code  # noqa: E402
from runner.users import APPS, USERS, ConfigError, Profile, chrome_path, resolve_all  # noqa: E402

try:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import Page, sync_playwright
except ImportError:
    print("error: Playwright for Python is not installed. Run: pip install playwright", file=sys.stderr)
    sys.exit(1)


# ── Selectors and checks. Change these if the pages change. ──────────────────

# Keycloak login pages (same in both realms)
KC = {
    "username": 'input[name="username"]',
    "password": 'input[name="password"]',
    "submit": '#kc-login, button[type="submit"]',
    "otp": 'input[name="otp"]',
    "otp_submit": "#kc-login",
    "otp_setup": 'input[name="totp"]',  # first-time one-time code setup (QR code page)
    "error": '#input-error, .kc-feedback-text, [role="alert"]',
}
KEYCLOAK_URL = re.compile(r"/realms/[^/]+/(protocol/openid-connect|login-actions)/")


@dataclass(frozen=True)
class AppCheck:
    label: str
    ready_text: str | None     # text that is always visible once logged in
    ready_path: str | None     # URL path the app lands on once logged in
    user_selector: str | None  # element showing the logged-in user (None = skip check)
    user_filter: str | None    # only elements containing this text
    user_key: str              # .env suffix with the expected value: <PREFIX>_<user_key>
    user_exact: bool           # True: shown == expected; False: shown contains expected
    user_loading: str | None = None  # matches while the header still shows a placeholder user


APP_CHECKS = {
    "finance": AppCheck(
        label="Finance",
        ready_text="ALL SYSTEMS OPERATIONAL",
        ready_path=None,
        # profile button in the header, showing the login email
        user_selector='button[aria-haspopup="menu"][title]:not([title="Language"])',
        user_filter="@",
        user_key="USER",
        user_exact=False,
    ),
    "backoffice": AppCheck(
        label="Backoffice",
        ready_text="Dashboard",  # <h2>Dashboard</h2> on the landing page
        ready_path=None,
        # header: <div class="... text-left"><p class="font-semibold ...">admin</p><p class="... capitalize">offline access</p></div>
        # hidden in narrow windows, so it is read without needing to be visible
        user_selector="div.text-left:has(> p.capitalize) > p.font-semibold",
        user_filter=None,
        user_key="DISPLAY_NAME",
        user_exact=True,
        # while the real user loads, the header shows "Admin" with role "Backoffice"
        user_loading="div.text-left > p.capitalize:text-is('Backoffice')",
    ),
}

STATE_TIMEOUT = 20.0  # seconds to wait for a page to settle into a known state
USER_SETTLE = 5.0     # seconds a wrong user may show before the check fails
USER_LOAD = 30.0      # seconds to wait while the header still shows a placeholder


class LoginError(Exception):
    pass


# ── Page state ───────────────────────────────────────────────────────────────

def _visible(page: Page, selector: str) -> bool:
    try:
        return page.locator(selector).first.is_visible()
    except PlaywrightError:
        return False


def app_ready(page: Page, check: AppCheck) -> bool:
    if KEYCLOAK_URL.search(page.url):
        return False
    if check.ready_path and check.ready_path not in urlparse(page.url).path:
        return False
    if check.ready_text:
        try:
            return page.get_by_text(check.ready_text, exact=True).first.is_visible()
        except PlaywrightError:
            return False
    return True


def page_state(page: Page, check: AppCheck) -> str | None:
    if _visible(page, KC["otp_setup"]):
        return "otp_setup"
    if _visible(page, KC["otp"]):
        return "otp_rejected" if _visible(page, KC["error"]) else "otp"
    if _visible(page, KC["username"]):
        return "rejected" if _visible(page, KC["error"]) else "login"
    if app_ready(page, check):
        return "ready"
    return None


def wait_state(page: Page, check: AppCheck, *, ignore: tuple[str, ...] = (),
               timeout: float = STATE_TIMEOUT) -> str:
    """Poll until the page is in a known state not in `ignore`. Returns 'timeout' otherwise."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = page_state(page, check)
        if state and state not in ignore:
            return state
        time.sleep(0.3)
    return "timeout"


def error_text(page: Page) -> str:
    try:
        loc = page.locator(KC["error"]).first
        return " ".join((loc.inner_text(timeout=1000) or "").split())
    except PlaywrightError:
        return ""


def verify_user(page: Page, check: AppCheck, env: dict[str, str], prefix: str) -> str:
    """Returns '' when the right user is shown, a note when the check is skipped.
    Raises LoginError when the window shows another user."""
    if not check.user_selector:
        return " (user not checked)"
    key = f"{prefix}_{check.user_key}"
    expected = env.get(key, "").strip()
    if not expected and check.user_key == "DISPLAY_NAME":
        # Backoffice shows the part of the login email before the @ (admin@example.test -> admin)
        expected = env.get(f"{prefix}_USER", "").strip().split("@")[0]
    if not expected:
        return f" (user not checked: set {key} in .env)"

    loc = page.locator(check.user_selector)
    if check.user_filter:
        loc = loc.filter(has_text=check.user_filter)
    loc = loc.first
    try:
        loc.wait_for(state="attached", timeout=10000)
    except PlaywrightError:
        raise LoginError("could not find the logged-in user on the page (check APP_CHECKS)") from None

    # The header can show a placeholder (Backoffice: "Admin") for several seconds
    # before the real user loads. Wait up to USER_LOAD while it does; once a real
    # user shows, it must match within USER_SETTLE seconds.
    load_deadline = time.monotonic() + USER_LOAD
    settle_deadline = None
    while True:
        try:
            loading = bool(check.user_loading) and page.locator(check.user_loading).count() > 0
            shown = " ".join((loc.get_attribute("title") or loc.text_content() or "").split())
        except PlaywrightError:
            loading, shown = False, ""
        now = time.monotonic()
        if loading:
            settle_deadline = None
            if now >= load_deadline:
                raise LoginError(f"WRONG USER: header still shows the placeholder '{shown}' "
                                 f"after {USER_LOAD:.0f}s, expected '{expected}'")
        else:
            if shown.lower() == expected.lower() if check.user_exact else expected.lower() in shown.lower():
                return ""
            if settle_deadline is None:
                settle_deadline = now + USER_SETTLE
            if now >= settle_deadline:
                raise LoginError(f"WRONG USER: window shows '{shown}', expected '{expected}'")
        time.sleep(0.5)


# ── Login and check ──────────────────────────────────────────────────────────

def pick_page(context, app_url: str) -> Page:
    """Reuse a tab already on the app or on Keycloak, else a blank tab, else open one."""
    host = urlparse(app_url).netloc
    pages = [p for p in context.pages if not p.url.startswith(("chrome-extension:", "devtools:"))]
    for p in pages:
        if urlparse(p.url).netloc == host or KEYCLOAK_URL.search(p.url):
            return p
    for p in pages:
        if p.url in ("about:blank", "chrome://newtab/", "chrome://new-tab-page/"):
            return p
    return context.new_page()


def credentials(profile: Profile, env: dict[str, str]) -> tuple[str, str, str]:
    prefix = profile.user.prefix
    user = env.get(f"{prefix}_USER", "").strip()
    password = env.get(f"{prefix}_PASSWORD", "")
    secret = env.get(f"{prefix}_TOTP_SECRET", "").strip()
    missing = [k for k, v in ((f"{prefix}_USER", user), (f"{prefix}_PASSWORD", password)) if not v]
    if missing:
        raise LoginError(f"{', '.join(missing)} not set in .env")
    return user, password, secret


def login_user(pw, profile: Profile, env: dict[str, str], app_url: str, log) -> str:
    check = APP_CHECKS[profile.user.app]
    user, password, secret = credentials(profile, env)

    browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{profile.port}")
    try:
        page = pick_page(browser.contexts[0], app_url)
        page.set_default_timeout(15000)
        page.bring_to_front()
        page.goto(app_url, wait_until="domcontentloaded", timeout=30000)

        state = wait_state(page, check)
        if state == "ready":
            return "already logged in" + verify_user(page, check, env, profile.user.prefix)

        if state in ("login", "rejected"):
            page.fill(KC["username"], user)
            page.fill(KC["password"], password)
            page.locator(KC["submit"]).first.click()
            state = wait_state(page, check, ignore=("login",))
            if state == "rejected":
                raise LoginError(f"login rejected: {error_text(page) or 'check user and password'}")

        if state in ("otp", "otp_rejected"):
            if not secret:
                raise LoginError(f"page asks for a one-time code but {profile.user.prefix}_TOTP_SECRET is empty")
            page.fill(KC["otp"], fresh_code(secret, log=log))
            page.locator(KC["otp_submit"]).first.click()
            state = wait_state(page, check, ignore=("otp",))
            if state == "otp_rejected":
                raise LoginError(f"one-time code rejected: {error_text(page) or 'check the TOTP secret'}")

        if state == "otp_setup":
            raise LoginError("account has no one-time code set up yet (QR code page). Do it by hand once.")
        if state != "ready":
            where = "Keycloak" if KEYCLOAK_URL.search(page.url) else urlparse(page.url).path or page.url
            raise LoginError(f"did not reach the logged-in page (stuck on {where})")

        return "logged in" + verify_user(page, check, env, profile.user.prefix)
    finally:
        browser.close()  # attached browser: only disconnects, Chrome stays open


def check_user(pw, profile: Profile, env: dict[str, str], app_url: str) -> str:
    """OK, EXPIRED or WRONG USER. Uses a temporary tab so open tabs are not disturbed."""
    check = APP_CHECKS[profile.user.app]

    browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{profile.port}")
    try:
        tab = browser.contexts[0].new_page()
        try:
            tab.goto(app_url, wait_until="domcontentloaded", timeout=30000)
            state = wait_state(tab, check)
            if state != "ready":
                return "EXPIRED"
            return "OK" + verify_user(tab, check, env, profile.user.prefix)
        finally:
            tab.close()
    finally:
        browser.close()


# ── Command line ─────────────────────────────────────────────────────────────

def redact(message: str, secrets: list[str]) -> str:
    msg = message.strip().splitlines()[0] if message.strip() else "unknown error"
    for s in secrets:
        if s and len(s) >= 4:
            msg = msg.replace(s, "***")
    return msg


def line(name: str, app: str, state: str) -> str:
    return f"{name:<10} {app:<11} {state}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Log test users in inside their Chrome windows.")
    p.add_argument("users", nargs="*", help=f"user names or 'all' ({', '.join(USERS)})")
    p.add_argument("--check", action="store_true", help="only report OK / EXPIRED / NOT RUNNING")
    p.add_argument("--fix", action="store_true", help="with --check: log in the users that are not OK")
    p.add_argument("--json", action="store_true", help="with --check (no --fix): print results as JSON")
    p.add_argument("--env", help="path to .env (default: qa-suite/.env)")
    a = p.parse_args(argv)

    if a.fix and not a.check:
        p.error("--fix only works with --check")
    if a.json and (not a.check or a.fix):
        p.error("--json only works with --check, without --fix")

    try:
        env = load_env(a.env)
        names = [n.lower() for n in a.users]
        names = [u for n in names for u in (USERS if n == "all" else [n])]
        if not names:
            if not a.check:
                p.print_help()
                return 1
            names = list(USERS)
        profiles = resolve_all(names, env)
        exe = chrome_path(env)
    except (ConfigError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    secrets = [v for k, v in env.items() if k.endswith(("_PASSWORD", "_TOTP_SECRET"))]
    ok = True

    with sync_playwright() as pw:
        to_login: list[Profile] = []

        if a.check:
            results = []
            for pr in profiles:
                label = APP_CHECKS[pr.user.app].label
                app_url = env.get(APPS[pr.user.app], "").strip()
                if not app_url:
                    ok = False
                    status = f"FAILED: {APPS[pr.user.app]} not set in .env"
                    results.append({"user": pr.user.name, "app": label, "status": status})
                    if not a.json:
                        print(line(pr.user.name, label, status))
                    continue
                if not chrome.is_running(pr.port):
                    status = "NOT RUNNING"
                else:
                    try:
                        status = check_user(pw, pr, env, app_url)
                    except LoginError as e:
                        status = str(e)
                    except (PlaywrightError, chrome.ChromeError) as e:
                        status = f"FAILED: {redact(str(e), secrets)}"
                results.append({"user": pr.user.name, "app": label, "status": status})
                if not a.json:
                    print(line(pr.user.name, label, status))
                if not status.startswith("OK"):
                    ok = False
                    to_login.append(pr)
            if a.json:
                print(json.dumps(results))
            if not a.fix or not to_login:
                return 0 if ok else 1
            print()
            ok = True
        else:
            to_login = profiles

        for pr in to_login:
            label = APP_CHECKS[pr.user.app].label
            app_url = env.get(APPS[pr.user.app], "").strip()
            log = lambda msg, n=pr.user.name: print(f"{n:<10} {msg.strip()}")  # noqa: E731
            try:
                if not app_url:
                    raise LoginError(f"{APPS[pr.user.app]} not set in .env")
                credentials(pr, env)  # fail before opening a window
                if chrome.start(pr, exe) == "started":
                    log("window opened")
                status = f"OK, {login_user(pw, pr, env, app_url, log)}"
            except LoginError as e:
                ok = False
                status = f"FAILED: {redact(str(e), secrets)}"
            except (PlaywrightError, chrome.ChromeError) as e:
                ok = False
                status = f"FAILED: {redact(str(e), secrets)}"
            print(line(pr.user.name, label, status))

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
