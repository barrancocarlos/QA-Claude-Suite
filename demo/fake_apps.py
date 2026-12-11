"""Demo apps for trying the QA suite without a real environment.

    python demo/fake_apps.py

Starts two tiny local apps behind a fake Keycloak-style login with one-time codes:

    Finance     http://127.0.0.1:8801/   (customer app)
    Backoffice  http://127.0.0.1:8802/   (operators' app)

They imitate exactly what runner/login.py looks for: the sign-in and code pages, the
Finance "ALL SYSTEMS OPERATIONAL" text and profile button, and the Backoffice
"Dashboard" heading with the user's name in the header. Users, passwords and TOTP
secrets come from demo/demo.env, which is fictional. Standard library only.
"""
from __future__ import annotations

import html
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from runner.env import load_env  # noqa: E402
from runner.totp import code_at  # noqa: E402

ENV = load_env(Path(__file__).with_name("demo.env"))
APPS = {
    "finance": {"port": 8801, "users": ["FINANCE"]},
    "backoffice": {"port": 8802, "users": ["ADMIN", "CHECKER", "ADMIN_ROOT"]},
}
REALM = {"finance": "customer", "backoffice": "operators"}
SESSIONS: dict[str, str] = {}   # session cookie -> login email
PENDING: dict[str, str] = {}    # half-done login (password ok, code missing) -> email

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>{title}</title><style>
body{{font-family:Segoe UI,Arial,sans-serif;background:#f6f7f9;margin:0;color:#1b1c1f}}
.top{{display:flex;justify-content:space-between;align-items:center;background:#fff;border-bottom:1px solid #e7e8eb;padding:12px 24px}}
.logo{{font-weight:700;color:#1f7aff}} .box{{max-width:380px;margin:60px auto;background:#fff;border:1px solid #e7e8eb;border-radius:12px;padding:24px}}
input{{display:block;width:100%;box-sizing:border-box;margin:6px 0 12px;padding:8px;border:1px solid #ccc;border-radius:8px}}
button,input[type=submit]{{background:#1f7aff;color:#fff;border:0;border-radius:8px;padding:9px 14px;cursor:pointer}}
.err{{color:#b42318}} .wrap{{padding:28px}} .note{{color:#888;font-size:12px}}
</style></head><body>{body}</body></html>"""


def users_of(app: str) -> dict[str, tuple[str, str]]:
    out = {}
    for prefix in APPS[app]["users"]:
        email = ENV.get(f"{prefix}_USER", "")
        if email:
            out[email.lower()] = (ENV.get(f"{prefix}_PASSWORD", ""), ENV.get(f"{prefix}_TOTP_SECRET", ""))
    return out


def make_handler(app: str):
    realm = REALM[app]
    cookie_name = f"demo_{app}"
    auth_path = f"/realms/{realm}/protocol/openid-connect/auth"
    action_path = f"/realms/{realm}/login-actions/authenticate"
    otp_path = f"/realms/{realm}/login-actions/otp"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep the console quiet
            pass

        def send_page(self, title: str, body: str, code: int = 200, headers=()):
            data = PAGE.format(title=html.escape(title), body=body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            for k, v in headers:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def redirect(self, location: str, headers=()):
            self.send_response(302)
            self.send_header("Location", location)
            for k, v in headers:
                self.send_header(k, v)
            self.end_headers()

        def cookie(self) -> str | None:
            for part in (self.headers.get("Cookie") or "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == cookie_name:
                    return v
            return None

        def login_page(self, error: str = ""):
            err = f'<p class="err"><span id="input-error">{html.escape(error)}</span></p>' if error else ""
            self.send_page("Sign in", f"""<div class="box"><h2>Acme Bank · {app.title()}</h2>{err}
<form method="post" action="{action_path}">
<label>Email<input id="username" name="username" type="text" autocomplete="username"></label>
<label>Password<input id="password" name="password" type="password"></label>
<button id="kc-login" name="login" type="submit">Sign In</button></form>
<p class="note">Demo sign-in page (fictional).</p></div>""")

        def otp_page(self, error: str = ""):
            err = f'<p class="err"><span id="input-error">{html.escape(error)}</span></p>' if error else ""
            self.send_page("One-time code", f"""<div class="box"><h2>One-time code</h2>{err}
<form method="post" action="{otp_path}">
<input id="otp" name="otp" autocomplete="one-time-code" inputmode="numeric">
<input id="kc-login" name="login" type="submit" value="Sign In"></form></div>""")

        def do_GET(self):
            if self.path.startswith(f"/realms/{realm}/"):
                return self.login_page()
            email = SESSIONS.get(self.cookie() or "")
            if not email:
                return self.redirect(auth_path)
            if app == "finance":
                return self.send_page("Finance", f"""<div class="top"><span class="logo">Acme Bank · Finance</span>
<span><button aria-haspopup="menu" title="Language">EN</button>
<button aria-haspopup="menu" title="{html.escape(email)}">{html.escape(email)}</button></span></div>
<div class="wrap"><button>Payments</button><p id="status"></p>
<p class="note">Demo customer app (fictional).</p></div>
<script>setTimeout(()=>{{document.getElementById('status').textContent='ALL SYSTEMS OPERATIONAL'}},400)</script>""")
            name = email.split("@")[0]
            # The real Backoffice briefly shows a placeholder user ("Admin" / "Backoffice") while it loads.
            return self.send_page("Backoffice", f"""<div class="top"><span class="logo">Acme Bank · Backoffice</span>
<div class="text-left"><p class="font-semibold" id="nm">Admin</p><p class="capitalize" id="role">Backoffice</p></div></div>
<div class="wrap"><h2>Dashboard</h2><p class="note">Demo operators' app (fictional).</p></div>
<script>setTimeout(()=>{{document.getElementById('nm').textContent={name!r};
document.getElementById('role').textContent='offline access'}},1200)</script>""")

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            form = {k: v[0] for k, v in parse_qs(self.rfile.read(length).decode()).items()}
            known = users_of(app)
            if self.path == action_path:
                email = form.get("username", "").strip().lower()
                if email in known and form.get("password") == known[email][0]:
                    ticket = secrets.token_hex(8)
                    PENDING[ticket] = email
                    return self.send_page_with_cookie(ticket)
                return self.login_page("Invalid username or password.")
            if self.path == otp_path:
                email = PENDING.get(self.cookie_pending() or "")
                if not email:
                    return self.redirect(auth_path)
                secret = known[email][1]
                counter = int(time.time() // 30)
                if form.get("otp") in (code_at(secret, counter), code_at(secret, counter - 1)):
                    session = secrets.token_hex(16)
                    SESSIONS[session] = email
                    return self.redirect("/", [("Set-Cookie", f"{cookie_name}={session}; Path=/")])
                return self.otp_page("Invalid authenticator code.")
            self.send_page("Not found", "<p>Not found</p>", 404)

        def send_page_with_cookie(self, ticket: str):
            self.send_response(200)
            data = PAGE.format(title="One-time code", body=f"""<div class="box"><h2>One-time code</h2>
<form method="post" action="{otp_path}"><input id="otp" name="otp" autocomplete="one-time-code" inputmode="numeric">
<input id="kc-login" name="login" type="submit" value="Sign In"></form></div>""").encode()
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Set-Cookie", f"{cookie_name}_pending={ticket}; Path=/")
            self.end_headers()
            self.wfile.write(data)

        def cookie_pending(self) -> str | None:
            for part in (self.headers.get("Cookie") or "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == f"{cookie_name}_pending":
                    return v
            return None

    return Handler


def main() -> None:
    for app, cfg in APPS.items():
        server = ThreadingHTTPServer(("127.0.0.1", cfg["port"]), make_handler(app))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print(f"{app:<10} http://127.0.0.1:{cfg['port']}/")
    print("Demo apps running. Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
