"""Cloudflare OAuth 2.0 authorization-code flow for read-only access."""

import base64
import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen


AUTHORIZATION_ENDPOINT = "https://dash.cloudflare.com/oauth2/auth"
TOKEN_ENDPOINT = "https://dash.cloudflare.com/oauth2/token"
SCOPE = "workers-platform.read"
CALLBACK_PATH = "/oauth/cloudflare/callback"
DEFAULT_CALLBACK_PORT = 8765
STATE_TTL = 600
STATE_STORE = {}
STATE_LOCK = threading.Lock()
CALLBACK_SERVER = None


class OAuthError(Exception):
    def __init__(self, code, message, status_code=400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def token_path():
    configured = os.getenv("CLOUDFLARE_OAUTH_TOKEN_FILE")
    if configured:
        return Path(configured)
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "dev-command-center" / "cloudflare-oauth.json"


def _load_file():
    try:
        data = json.loads(token_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load_tokens():
    return _load_file()


def save_tokens(tokens):
    path = token_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.parent.chmod(0o700)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(tokens, indent=2), encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(path)
    os.chmod(path, 0o600)


def client_config():
    client_id = os.getenv("CLOUDFLARE_OAUTH_CLIENT_ID", "")
    client_secret = os.getenv("CLOUDFLARE_OAUTH_CLIENT_SECRET", "")
    redirect_uri = os.getenv(
        "CLOUDFLARE_OAUTH_REDIRECT_URI",
        f"http://127.0.0.1:{DEFAULT_CALLBACK_PORT}{CALLBACK_PATH}",
    )
    if not client_id or not client_secret:
        raise OAuthError("oauth_client_unconfigured", "Cloudflare OAuth client credentials are not configured.")
    if not redirect_uri.startswith("http://127.0.0.1:") and not redirect_uri.startswith("http://localhost:"):
        raise OAuthError("invalid_redirect_uri", "The Cloudflare OAuth redirect URI must be local.")
    return client_id, client_secret, redirect_uri


def _post_form(url, form, extra_headers=None, transport=urlopen):
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    if extra_headers:
        headers.update(extra_headers)
    request = Request(url, data=urlencode(form).encode("utf-8"), headers=headers, method="POST")
    try:
        with transport(request, timeout=6) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise OAuthError("token_exchange_failed", "Cloudflare rejected the OAuth request.", 403) from error
    except (URLError, TimeoutError, OSError):
        raise OAuthError("upstream_unavailable", "Cloudflare could not be reached.", 502) from None
    except (UnicodeDecodeError, ValueError):
        raise OAuthError("invalid_response", "Cloudflare returned an invalid OAuth response.", 502) from None
    if not isinstance(payload, dict) or payload.get("access_token") is None:
        raise OAuthError("invalid_response", "Cloudflare did not return an access token.", 502)
    return payload


def authorization_url(state, redirect_uri):
    client_id, _, _ = client_config()
    return AUTHORIZATION_ENDPOINT + "?" + urlencode(
        {
            "client_id": client_id,
            "response_type": "code",
            "scope": SCOPE,
            "redirect_uri": redirect_uri,
            "state": state,
        }
    )


def exchange_code(code, redirect_uri, transport=urlopen):
    client_id, client_secret, _ = client_config()
    credentials = base64.b64encode(f"{client_id}:{client_secret}".encode("utf-8")).decode("ascii")
    payload = _post_form(
        TOKEN_ENDPOINT,
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
        },
        {"Authorization": f"Basic {credentials}"},
        transport,
    )
    expires_in = int(payload.get("expires_in") or 0)
    tokens = {
        "access_token": payload["access_token"],
        "refresh_token": payload.get("refresh_token") or "",
        "token_type": payload.get("token_type") or "Bearer",
        "scope": payload.get("scope") or SCOPE,
        "expires_at": time.time() + expires_in if expires_in else 0,
    }
    save_tokens(tokens)
    return tokens


def refresh_access_token(refresh_token, transport=urlopen):
    client_id, client_secret, _ = client_config()
    credentials = base64.b64encode(f"{client_id}:{client_secret}".encode("utf-8")).decode("ascii")
    payload = _post_form(
        TOKEN_ENDPOINT,
        {"grant_type": "refresh_token", "refresh_token": refresh_token},
        {"Authorization": f"Basic {credentials}"},
        transport,
    )
    expires_in = int(payload.get("expires_in") or 0)
    tokens = {
        "access_token": payload["access_token"],
        "refresh_token": payload.get("refresh_token") or refresh_token,
        "token_type": payload.get("token_type") or "Bearer",
        "scope": payload.get("scope") or SCOPE,
        "expires_at": time.time() + expires_in if expires_in else 0,
    }
    save_tokens(tokens)
    return tokens


def valid_tokens():
    tokens = load_tokens()
    expires_at = float(tokens.get("expires_at") or 0)
    if tokens.get("access_token") and (not expires_at or expires_at > time.time() + 30):
        return tokens
    refresh_token = tokens.get("refresh_token")
    if not refresh_token:
        return {}
    try:
        return refresh_access_token(refresh_token)
    except OAuthError:
        return {}


def create_state(return_url):
    state = secrets.token_urlsafe(32)
    with STATE_LOCK:
        STATE_STORE[state] = {"return_url": return_url, "created": time.time()}
    return state


def take_state(state):
    if not state:
        return None
    with STATE_LOCK:
        entry = STATE_STORE.pop(state, None)
    if not entry:
        return None
    if time.time() - float(entry.get("created") or 0) > STATE_TTL:
        return None
    return entry


def _safe_return_url(url):
    parsed = urlparse(url or "")
    if parsed.scheme not in {"http", "https"}:
        return "/workers.html"
    if parsed.hostname not in {"127.0.0.1", "localhost"}:
        return "/workers.html"
    return url or "/workers.html"


def _page(title, message, return_url="/workers.html"):
    safe_return = _safe_return_url(return_url)
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<title>" + title + "</title></head><body>"
        "<h1>" + title + "</h1><p>" + message + "</p>"
        "<p><a href='" + safe_return + "'>Return to Workers</a></p>"
        "</body></html>"
    ).encode("utf-8")


def _start_callback_server():
    global CALLBACK_SERVER
    if CALLBACK_SERVER is not None:
        return CALLBACK_SERVER
    try:
        server = ThreadingHTTPServer(("127.0.0.1", DEFAULT_CALLBACK_PORT), _callback_handler)
    except OSError as error:
        raise OAuthError(
            "callback_port_unavailable",
            f"OAuth callback port {DEFAULT_CALLBACK_PORT} is unavailable.",
            503,
        ) from error
    CALLBACK_SERVER = server
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def _callback_handler_factory():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path != CALLBACK_PATH:
                self.send_response(404)
                self.end_headers()
                return
            query = parse_qs(parsed.query)
            if query.get("error"):
                body = _page("Authorization cancelled", "The Cloudflare authorization was cancelled.")
                self.send_response(400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            state = (query.get("state") or [""])[0]
            entry = take_state(state)
            if entry is None:
                body = _page("Authorization expired", "The sign-in attempt expired. Try again.")
                self.send_response(400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            code = (query.get("code") or [""])[0]
            try:
                exchange_code(code, _redirect_uri())
            except OAuthError:
                body = _page("Authorization failed", "Cloudflare could not complete the sign-in.", entry["return_url"])
                self.send_response(403)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(302)
            self.send_header("Location", entry["return_url"] + "?cloudflare_oauth=success")
            self.end_headers()

        def log_message(self, *_args):
            return

    return Handler


def _callback_handler():
    return _callback_handler_factory()


def _redirect_uri():
    return client_config()[2]


def start_login(return_url):
    _, _, redirect_uri = client_config()
    _start_callback_server()
    state = create_state(_safe_return_url(return_url))
    return authorization_url(state, redirect_uri)


def callback_server_port():
    return DEFAULT_CALLBACK_PORT
