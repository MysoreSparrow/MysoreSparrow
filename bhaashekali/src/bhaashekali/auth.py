"""Household login: one password in front of the whole app.

Standard library only. The password is stored as a scrypt hash (made with
`python -m bhaashekali.auth`), the session is a signed cookie, and repeated wrong passwords are
slowed down. The signing key lives in the data folder and is also mixed with the password hash, so
changing the password signs everyone out.
"""

import base64
import getpass
import hashlib
import hmac
import json
import secrets
import time
from collections import deque
from collections.abc import Awaitable, Callable, MutableMapping
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

COOKIE = "bk_session"
SESSION_SECONDS = 14 * 24 * 3600
MAX_FAILURES = 5
FAILURE_WINDOW_SECONDS = 300
PUBLIC_PATHS = frozenset({"/login", "/health/live"})
_SCRYPT = {"n": 2**14, "r": 8, "p": 1}

Scope = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[MutableMapping[str, Any]]]
Send = Callable[[MutableMapping[str, Any]], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return f"scrypt${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        candidate = hashlib.scrypt(password.encode(), salt=_unb64(salt), **_SCRYPT)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate, _unb64(digest))


class Auth:
    def __init__(
        self,
        password_hash: str,
        key_file: Path,
        *,
        secure_cookie: bool,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._hash = password_hash
        self._clock = clock
        self.secure_cookie = secure_cookie
        self._key = hmac.new(self._load_key(key_file), password_hash.encode(), "sha256").digest()
        self._failures: deque[float] = deque()

    @staticmethod
    def _load_key(path: Path) -> bytes:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(secrets.token_bytes(32))
            path.chmod(0o600)
        return path.read_bytes()

    # ---- sessions ---------------------------------------------------------------------
    def new_token(self) -> str:
        body = _b64(json.dumps({"exp": int(self._clock()) + SESSION_SECONDS}).encode())
        return f"{body}.{_b64(hmac.new(self._key, body.encode(), 'sha256').digest())}"

    def valid_token(self, token: str | None) -> bool:
        if not token or "." not in token:
            return False
        body, _, signature = token.partition(".")
        expected = _b64(hmac.new(self._key, body.encode(), "sha256").digest())
        if not hmac.compare_digest(signature, expected):
            return False
        try:
            return bool(json.loads(_unb64(body))["exp"] > self._clock())
        except (ValueError, KeyError, TypeError):
            return False

    # ---- password attempts ------------------------------------------------------------
    def retry_after(self) -> int:
        """Seconds to wait before another attempt is allowed; 0 when allowed now."""
        now = self._clock()
        while self._failures and now - self._failures[0] > FAILURE_WINDOW_SECONDS:
            self._failures.popleft()
        if len(self._failures) < MAX_FAILURES:
            return 0
        return int(FAILURE_WINDOW_SECONDS - (now - self._failures[0])) + 1

    def check_password(self, password: str) -> bool:
        ok = verify_password(password, self._hash)
        if ok:
            self._failures.clear()
        else:
            self._failures.append(self._clock())
        return ok

    # ---- cookie header ----------------------------------------------------------------
    def set_cookie_header(self, token: str, *, max_age: int = SESSION_SECONDS) -> str:
        secure = "; Secure" if self.secure_cookie else ""
        return f"{COOKIE}={token}; Path=/; Max-Age={max_age}; HttpOnly; SameSite=Lax{secure}"


def _cookie_value(scope: Scope) -> str | None:
    headers: list[tuple[bytes, bytes]] = scope.get("headers", [])
    for name, value in headers:
        if name == b"cookie":
            for part in value.decode("latin-1").split(";"):
                key, _, val = part.strip().partition("=")
                if key == COOKIE:
                    return val
    return None


def login_page(error: str = "") -> bytes:
    note = f'<p class="err">{escape(error)}</p>' if error else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>BhaasheKali</title>
<style>body{{font-family:system-ui,sans-serif;background:#eef3f6;display:grid;place-items:center;
min-height:100vh;margin:0}}form{{background:#fff;padding:2rem;border-radius:14px;width:min(22rem,90vw);
box-shadow:0 2px 12px #0002}}h1{{margin:.2rem 0 1rem;font-size:1.4rem}}label{{display:block;
margin-bottom:.4rem;color:#36505c}}input{{width:100%;box-sizing:border-box;padding:.8rem;
font-size:1rem;border:1px solid #9bb;border-radius:8px}}button{{margin-top:1rem;width:100%;
padding:.8rem;font-size:1rem;border:0;border-radius:8px;background:#1d6e8a;color:#fff;
min-height:44px}}.err{{color:#a32}}</style></head><body><form method="post" action="/login">
<h1>ಭಾಷೆಕಲಿ BhaasheKali</h1>{note}<label for="p">Household password</label>
<input id="p" name="password" type="password" autocomplete="current-password" autofocus required>
<button type="submit">Sign in</button></form></body></html>""".encode()


class AuthMiddleware:
    """Lets only signed-in browsers reach the app; serves the login form itself."""

    def __init__(self, app: ASGIApp, auth: Auth) -> None:
        self._app = app
        self._auth = auth

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        kind = scope["type"]
        if kind not in ("http", "websocket"):
            await self._app(scope, receive, send)
            return
        path = scope["path"]
        if kind == "http" and path == "/login":
            await self._login(scope, receive, send)
        elif kind == "http" and path == "/logout" and scope["method"] == "POST":
            await self._respond(send, 303, b"", [(b"location", b"/login"), self._cookie("", 0)])
        elif path in PUBLIC_PATHS or self._auth.valid_token(_cookie_value(scope)):
            await self._app(scope, receive, send)
        elif kind == "websocket":
            await send({"type": "websocket.close", "code": 1008})
        elif scope["method"] in ("GET", "HEAD") and not path.startswith("/gradio_api"):
            await self._respond(send, 303, b"", [(b"location", b"/login")])
        else:
            await self._respond(send, 401, b'{"detail":"sign in required"}', _JSON)

    def _cookie(self, token: str, max_age: int) -> tuple[bytes, bytes]:
        return b"set-cookie", self._auth.set_cookie_header(token, max_age=max_age).encode()

    async def _login(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["method"] != "POST":
            await self._respond(send, 200, login_page(), _HTML)
            return
        wait = self._auth.retry_after()
        if wait:
            page = login_page(f"Too many attempts. Try again in {wait} seconds.")
            await self._respond(send, 429, page, [*_HTML, (b"retry-after", str(wait).encode())])
            return
        body = b""
        while True:
            message = await receive()
            body += message.get("body", b"")
            if not message.get("more_body") or len(body) > 4096:
                break
        password = parse_qs(body[:4096].decode("utf-8", "replace")).get("password", [""])[0]
        if self._auth.check_password(password):
            await self._respond(
                send,
                303,
                b"",
                [(b"location", b"/"), self._cookie(self._auth.new_token(), SESSION_SECONDS)],
            )
        else:
            await self._respond(send, 401, login_page("That password is not right."), _HTML)

    @staticmethod
    async def _respond(
        send: Send, status: int, body: bytes, headers: list[tuple[bytes, bytes]]
    ) -> None:
        extra = [(b"cache-control", b"no-store"), (b"content-length", str(len(body)).encode())]
        await send({"type": "http.response.start", "status": status, "headers": [*headers, *extra]})
        await send({"type": "http.response.body", "body": body})


_HTML = [(b"content-type", b"text/html; charset=utf-8")]
_JSON = [(b"content-type", b"application/json")]


def main() -> None:
    """Print a password hash for BHK_AUTH_PASSWORD_HASH. The password is never stored or echoed."""
    password = getpass.getpass("Choose the household password: ")
    if len(password) < 10:
        raise SystemExit("Use at least 10 characters.")
    if getpass.getpass("Type it again: ") != password:
        raise SystemExit("The two passwords differ.")
    print(f"BHK_AUTH_PASSWORD_HASH='{hash_password(password)}'")


if __name__ == "__main__":
    main()
