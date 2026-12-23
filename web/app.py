"""
ZUGZWANG Web — Lightweight browser server for sending emails & managing campaigns.
Zero-Qt stdlib HTTP server designed for free cloud hosts (Hugging Face Spaces, Render, Koyeb, Fly.io).
"""

from __future__ import annotations

import csv
import email.parser
import email.policy
import hashlib
import hmac
import http.cookies
import io
import json
import mimetypes
import os
import signal
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Keep ZUGZWANG Web completely independent from the desktop app's ~/.config/ZUGZWANG store
if not os.environ.get("ZUGZWANG_DATA_DIR"):
    os.environ["ZUGZWANG_DATA_DIR"] = str(Path.home() / ".config" / "ZUGZWANG_WEB")

from src.services.cloud_sync import get_cloud_sync  # noqa: E402
from src.services.web_mailer_service import (  # noqa: E402
    WebMailerService,
    authenticate_user,
    ensure_cloud_pulled,
    get_web_mailer_service,
    has_registered_accounts,
    is_multiuser_enabled,
    register_user,
    restore_scheduled_workspaces,
    sign_user_session,
    verify_user_session,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
LOGO_FALLBACK = ROOT_DIR / "docs" / "images" / "logo-mark.png"
MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB max for attachments/SQLite DBs
SESSION_COOKIE = "zugzwang_session"


_AUTH_LOCK = threading.Lock()
_LOGIN_FAILS: dict[str, list[float]] = {}
_LOGIN_LOCKED_UNTIL: dict[str, float] = {}
_MAX_LOGIN_ATTEMPTS = 5
_LOGIN_WINDOW_SEC = 300.0
_LOGIN_LOCKOUT_SEC = 120.0

_CSP_HEADER = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self' data:; "
    "frame-src 'self' blob:; "
    "connect-src 'self'; "
    "frame-ancestors 'self'; "
    "base-uri 'self'; "
    "form-action 'self'"
)


def _client_key(handler: BaseHTTPRequestHandler) -> str:
    xff = (handler.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    if xff:
        return xff
    return str(handler.client_address[0] if handler.client_address else "unknown")


def _check_login_rate_limit(ip: str) -> int:
    now = time.time()
    with _AUTH_LOCK:
        until = _LOGIN_LOCKED_UNTIL.get(ip, 0.0)
        if until > now:
            return max(1, int(until - now))
        _LOGIN_LOCKED_UNTIL.pop(ip, None)
        return 0


def _record_login_failure(ip: str) -> int:
    now = time.time()
    with _AUTH_LOCK:
        attempts = [t for t in _LOGIN_FAILS.get(ip, []) if now - t <= _LOGIN_WINDOW_SEC]
        attempts.append(now)
        _LOGIN_FAILS[ip] = attempts
        if len(attempts) >= _MAX_LOGIN_ATTEMPTS:
            _LOGIN_LOCKED_UNTIL[ip] = now + _LOGIN_LOCKOUT_SEC
            _LOGIN_FAILS[ip] = []
            return int(_LOGIN_LOCKOUT_SEC)
        return 0


def _reset_login_failures(ip: str) -> None:
    with _AUTH_LOCK:
        _LOGIN_FAILS.pop(ip, None)
        _LOGIN_LOCKED_UNTIL.pop(ip, None)


def _parse_multipart(content_type: str, body: bytes) -> tuple[dict[str, str], dict[str, tuple[str, bytes]]]:
    """Parse multipart/form-data cleanly using Python stdlib email parser (Python 3.12+ safe)."""
    header_block = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1")
    msg = email.parser.BytesParser(policy=email.policy.default).parsebytes(header_block + body)
    fields: dict[str, str] = {}
    files: dict[str, tuple[str, bytes]] = {}
    if not msg.is_multipart():
        return fields, files
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename is not None:
            files[name] = (filename, payload)
        else:
            charset = part.get_content_charset() or "utf-8"
            fields[name] = payload.decode(charset, errors="replace")
    return fields, files


class ZugzwangWebHandler(BaseHTTPRequestHandler):
    server_version = "ZugzwangWeb/1.6.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress noisy per-poll logs unless ZUGZWANG_WEB_VERBOSE=1
        if os.environ.get("ZUGZWANG_WEB_VERBOSE", "") == "1":
            super().log_message(format, *args)

    def _resolve_session(self) -> tuple[bool, WebMailerService | None, dict[str, Any] | None]:
        raw_cookie = self.headers.get("Cookie", "")
        token = ""
        if raw_cookie:
            cookie = http.cookies.SimpleCookie()
            try:
                cookie.load(raw_cookie)
                morsel = cookie.get(SESSION_COOKIE)
                if morsel:
                    token = morsel.value
            except http.cookies.CookieError:
                pass

        if is_multiuser_enabled():
            user = verify_user_session(token) if token else None
            if not user:
                return False, None, None
            svc = get_web_mailer_service(user["id"], owner_email=user["email"])
            return True, svc, user

        svc = get_web_mailer_service("default")
        if not svc.is_pin_required():
            return True, svc, None
        return (bool(token) and svc.verify_session(token)), svc, None

    def _is_authenticated(self) -> bool:
        ok, _, _ = self._resolve_session()
        return ok

    def _is_same_origin(self) -> bool:
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return True
        host = (self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or "").split(",")[0].strip().lower()
        if not host:
            return True
        try:
            parsed_origin = urlparse(origin)
            orig_netloc = parsed_origin.netloc.lower()
            def _strip_default_port(h: str) -> str:
                if h.endswith(":443") or h.endswith(":80"):
                    return h.rsplit(":", 1)[0]
                return h
            return _strip_default_port(orig_netloc) == _strip_default_port(host)
        except Exception:
            return False

    def _session_cookie_header(self, token: str, clear: bool = False) -> str:
        if clear:
            return f"{SESSION_COOKIE}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"
        parts = [
            f"{SESSION_COOKIE}={token}",
            "HttpOnly",
            "SameSite=Lax",
            "Path=/",
            "Max-Age=2592000",
        ]
        if self.headers.get("X-Forwarded-Proto", "").lower() == "https":
            parts.append("Secure")
        return "; ".join(parts)

    def _send_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", _CSP_HEADER)

    def _send_bytes(
        self,
        status: int,
        content_type: str,
        data: bytes,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.close_connection = True
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self._send_security_headers()
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: int, payload: Any, extra_headers: dict[str, str] | None = None) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", data, extra_headers)

    def _read_body(self) -> bytes:
        te = (self.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in te:
            buf = bytearray()
            while True:
                line = self.rfile.readline(65536).strip()
                if not line:
                    break
                size_hex = line.split(b";", 1)[0]
                chunk_size = int(size_hex, 16)
                if chunk_size == 0:
                    while self.rfile.readline(65536).strip():
                        pass
                    break
                if len(buf) + chunk_size > MAX_UPLOAD_BYTES:
                    raise ValueError(f"Payload exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit")
                buf.extend(self.rfile.read(chunk_size))
                self.rfile.read(2)  # trailing CRLF
            return bytes(buf)
        raw_len = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_len)
        except ValueError:
            raise ValueError("Invalid Content-Length")
        if length < 0 or length > MAX_UPLOAD_BYTES:
            raise ValueError(f"Payload exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit")
        if length == 0:
            return b""
        return self.rfile.read(length)

    def _read_json(self) -> dict[str, Any]:
        raw = self._read_body()
        if not raw:
            return {}
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise ValueError(f"Invalid JSON body: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ValueError("JSON body must be an object")
        return parsed

    def _serve_static(self, rel_path: str) -> None:
        clean = rel_path.lstrip("/") or "index.html"
        target = (STATIC_DIR / clean).resolve()
        if clean == "logo-mark.png" and not target.exists() and LOGO_FALLBACK.exists():
            target = LOGO_FALLBACK
        elif not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found"})
            return

        mime, _ = mimetypes.guess_type(str(target))
        if clean.endswith(".webmanifest"):
            mime = "application/manifest+json; charset=utf-8"
        if mime is None:
            mime = "application/octet-stream"
        if mime.startswith("text/") or mime in ("application/javascript", "application/json"):
            mime = f"{mime}; charset=utf-8"
        data = target.read_bytes()
        self.close_connection = True
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header(
            "Cache-Control",
            "public, max-age=3600" if clean.endswith(".png") else "no-store",
        )
        self.send_header("Connection", "close")
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if not path.startswith("/api/"):
            self._serve_static(path)
            return

        if path == "/api/health":
            sync_diag = get_cloud_sync().diagnostic_status()
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "app": "ZUGZWANG Web",
                    "cloud_sync": sync_diag["mode"],
                    "sync_ok": sync_diag["ok"],
                    "sync_error": sync_diag["error"],
                    "sync_bucket": sync_diag["bucket"],
                    "restored_files": sync_diag["restored_files"],
                    "uploaded_files": sync_diag["uploaded_files"],
                },
            )
            return

        if path == "/api/auth/status":
            authed, svc, user = self._resolve_session()
            multi = is_multiuser_enabled()
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "multiuser": multi,
                    "has_accounts": has_registered_accounts() if multi else True,
                    "auth_required": True if multi else (svc.is_pin_required() if svc else False),
                    "pin_mode": "account" if multi else (svc.pin_mode() if svc else "open"),
                    "authenticated": authed,
                    "user": user,
                },
            )
            return

        authed, svc, user = self._resolve_session()
        if not authed or svc is None:
            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Authentication required"})
            return

        try:
            with svc.workspace_ctx():
                self._handle_authenticated_get(path, qs, svc, user)
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
        except Exception as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})

    def _handle_authenticated_get(
        self,
        path: str,
        qs: dict[str, list[str]],
        svc: WebMailerService,
        user: dict[str, Any] | None,
    ) -> None:
            if path == "/api/state":
                state = svc.get_state()
                state["auth_required"] = True if is_multiuser_enabled() else svc.is_pin_required()
                state["multiuser"] = is_multiuser_enabled()
                if user:
                    state["user"] = user
                self._send_json(HTTPStatus.OK, {"ok": True, **state})
                return

            if path == "/api/queue/export.csv":
                rows = svc.export_queue_rows()
                buf = io.StringIO()
                cols = [
                    "email", "status", "company_name", "contact_person",
                    "job_title", "city", "previously_sent", "error",
                ]
                writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
                writer.writeheader()
                for row in rows:
                    writer.writerow(row)
                csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
                self._send_bytes(
                    HTTPStatus.OK,
                    "text/csv; charset=utf-8",
                    csv_bytes,
                    {"Content-Disposition": 'attachment; filename="zugzwang_queue.csv"'},
                )
                return

            if path == "/api/attachments/signature/image":
                sig_path = svc.get_signature_file()
                if not sig_path:
                    self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "No signature uploaded"})
                    return
                mime, _ = mimetypes.guess_type(str(sig_path))
                self._send_bytes(HTTPStatus.OK, mime or "image/png", sig_path.read_bytes())
                return

            if path == "/api/leads":
                q = (qs.get("q") or [""])[0]
                source = (qs.get("source") or [""])[0]
                has_email = (qs.get("has_email") or ["0"])[0] in ("1", "true", "yes")
                email_filter = (qs.get("email_filter") or [""])[0]
                limit = int((qs.get("limit") or ["300"])[0])
                leads = svc.list_leads(query=q, source=source, has_email=has_email, email_filter=email_filter, limit=limit)
                total_leads = len(svc._load_db_records())
                self._send_json(HTTPStatus.OK, {"ok": True, "leads": leads, "total_leads": total_leads})
                return

            if path == "/api/leads/export.csv":
                leads = svc.list_leads(limit=5000)
                buf = io.StringIO()
                cols = [
                    "company_name", "job_title", "email", "contact_person",
                    "phone", "website", "address", "city", "postal_code", "source_type",
                ]
                writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
                writer.writeheader()
                for row in leads:
                    writer.writerow(row)
                csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
                self._send_bytes(
                    HTTPStatus.OK,
                    "text/csv; charset=utf-8",
                    csv_bytes,
                    {"Content-Disposition": 'attachment; filename="zugzwang_leads.csv"'},
                )
                return

            if path == "/api/letter/preview-data":
                lead_id = (qs.get("lead_id") or [""])[0]
                self._send_json(HTTPStatus.OK, {"ok": True, **svc.preview_letter_data(lead_id=lead_id)})
                return

            if path == "/api/letter/preview.pdf":
                lead_id = (qs.get("lead_id") or [""])[0]
                letter_only = (qs.get("letter_only") or ["0"])[0] in ("1", "true", "yes")
                pdf_bytes = svc.preview_pdf_bytes(lead_id=lead_id, letter_only=letter_only)
                self._send_bytes(
                    HTTPStatus.OK,
                    "application/pdf",
                    pdf_bytes,
                    {"Content-Disposition": 'inline; filename="Bewerbung_Vorschau.pdf"'},
                )
                return

            if path == "/api/broadcast/status":
                since = int((qs.get("since") or ["0"])[0])
                status = svc.get_broadcast_status(since_log_id=since)
                self._send_json(HTTPStatus.OK, {"ok": True, **status})
                return

            if path == "/api/jobs":
                self._send_json(HTTPStatus.OK, {"ok": True, "tasks": svc.list_active_tasks()})
                return

            if path == "/api/history":
                self._send_json(HTTPStatus.OK, {"ok": True, "history": svc.get_history()})
                return

            if path == "/api/history/export.csv":
                hist = svc.get_history()
                buf = io.StringIO()
                cols = ["sent_at", "company_name", "job_title", "email", "subject", "provider"]
                writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
                writer.writeheader()
                for row in hist:
                    writer.writerow(row)
                csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
                self._send_bytes(
                    HTTPStatus.OK,
                    "text/csv; charset=utf-8",
                    csv_bytes,
                    {"Content-Disposition": 'attachment; filename="zugzwang_outreach_history.csv"'},
                )
                return

            if path == "/api/dashboard":
                self._send_json(HTTPStatus.OK, {"ok": True, **svc.get_dashboard_stats()})
                return

            if path == "/api/backup.json":
                backup_bytes = svc.export_backup_json()
                self._send_bytes(
                    HTTPStatus.OK,
                    "application/json; charset=utf-8",
                    backup_bytes,
                    {"Content-Disposition": 'attachment; filename="zugzwang_web_backup.json"'},
                )
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Unknown API endpoint"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if not self._is_same_origin():
            self._send_json(HTTPStatus.FORBIDDEN, {"ok": False, "error": "Cross-origin request rejected"})
            return

        if path == "/api/auth/register":
            if not is_multiuser_enabled():
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Account registration requires ZUGZWANG_MULTIUSER=1"})
                return
            try:
                data = self._read_json()
                user = register_user(
                    email=str(data.get("email", "")),
                    password=str(data.get("password", "")),
                    client_ip=_client_key(self),
                )
                token = sign_user_session(user["id"])
                self._send_json(
                    HTTPStatus.OK,
                    {"ok": True, "authenticated": True, "user": user},
                    {"Set-Cookie": self._session_cookie_header(token)},
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return

        if path == "/api/auth/login":
            ip = _client_key(self)
            wait_s = _check_login_rate_limit(ip)
            if wait_s > 0:
                self._send_json(
                    HTTPStatus.TOO_MANY_REQUESTS,
                    {"ok": False, "error": f"Too many wrong attempts. Try again in {wait_s}s.", "retry_after": wait_s},
                )
                return
            try:
                data = self._read_json()
                if is_multiuser_enabled():
                    email = str(data.get("email", "")).strip()
                    password = str(data.get("password") or data.get("pin") or "").strip()
                    user = authenticate_user(email, password)
                    if not user:
                        locked = _record_login_failure(ip)
                        if locked > 0:
                            self._send_json(
                                HTTPStatus.TOO_MANY_REQUESTS,
                                {"ok": False, "error": f"Too many wrong attempts. Locked for {locked}s.", "retry_after": locked},
                            )
                        else:
                            self._send_json(
                                HTTPStatus.UNAUTHORIZED,
                                {"ok": False, "error": "Invalid email or password — new here? Tap 'Create Free Account' above."},
                            )
                        return
                    _reset_login_failures(ip)
                    token = sign_user_session(user["id"])
                    self._send_json(
                        HTTPStatus.OK,
                        {"ok": True, "authenticated": True, "user": user},
                        {"Set-Cookie": self._session_cookie_header(token)},
                    )
                    return

                svc = get_web_mailer_service("default")
                supplied = str(data.get("pin", "")).strip()
                if svc.is_pin_required() and not svc.verify_web_pin(supplied):
                    locked = _record_login_failure(ip)
                    if locked > 0:
                        self._send_json(
                            HTTPStatus.TOO_MANY_REQUESTS,
                            {"ok": False, "error": f"Too many wrong attempts. Locked for {locked}s.", "retry_after": locked},
                        )
                    else:
                        self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Wrong PIN"})
                    return
                _reset_login_failures(ip)
                token = svc.sign_session() if svc.is_pin_required() else ""
                self._send_json(
                    HTTPStatus.OK,
                    {"ok": True, "authenticated": True},
                    {"Set-Cookie": self._session_cookie_header(token)},
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return

        if path == "/api/auth/logout":
            self._send_json(
                HTTPStatus.OK,
                {"ok": True, "authenticated": False},
                {"Set-Cookie": self._session_cookie_header("", clear=True)},
            )
            return

        authed, svc, user = self._resolve_session()
        if not authed or svc is None:
            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Authentication required"})
            return

        try:
            with svc.workspace_ctx():
                self._handle_authenticated_post(path, svc)
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
        except Exception as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})

    def _handle_authenticated_post(self, path: str, svc: WebMailerService) -> None:
            if path == "/api/attachments/upload":
                ctype = self.headers.get("Content-Type", "")
                fields, files = _parse_multipart(ctype, self._read_body())
                kind = (fields.get("kind") or "extra").strip().lower()
                upload = files.get("file")
                if not upload:
                    raise ValueError("Missing uploaded file")
                filename, raw = upload
                attachments = svc.save_attachment(kind, filename, raw)
                self._send_json(HTTPStatus.OK, {"ok": True, "attachments": attachments})
                return

            if path == "/api/leads/import":
                ctype = self.headers.get("Content-Type", "")
                fields, files = _parse_multipart(ctype, self._read_body())
                upload = files.get("file")
                if not upload:
                    raise ValueError("Missing uploaded leads file")
                also_queue = fields.get("also_queue", "1").lower() in ("1", "true", "yes")
                filename, raw = upload
                res = svc.import_leads_upload(filename, raw, also_queue=also_queue)
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/skip-rules/import":
                ctype = self.headers.get("Content-Type", "")
                fields, files = _parse_multipart(ctype, self._read_body())
                upload = files.get("file")
                if not upload:
                    raise ValueError("Missing uploaded skip list file")
                filename, raw = upload
                entries = svc.parse_skip_file(filename, raw)
                self._send_json(HTTPStatus.OK, {"ok": True, "entries": entries, "count": len(entries)})
                return

            data = self._read_json()

            if path == "/api/settings":
                settings = svc.save_settings(data)
                self._send_json(HTTPStatus.OK, {"ok": True, "settings": settings})
                return

            if path == "/api/test-connection":
                ok, msg = svc.test_connection(data if data else None)
                self._send_json(HTTPStatus.OK, {"ok": ok, "message": msg})
                return

            if path == "/api/pool/add":
                pool = svc.pool_add(
                    email=str(data.get("email", "")),
                    password=str(data.get("password", "")),
                    name=str(data.get("name", "")),
                    daily_limit=int(data.get("daily_limit", 100) or 100),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "pool": pool})
                return

            if path == "/api/pool/toggle":
                pool = svc.pool_toggle(str(data.get("id", "")), bool(data.get("enabled", True)))
                self._send_json(HTTPStatus.OK, {"ok": True, "pool": pool})
                return

            if path == "/api/pool/delete":
                pool = svc.pool_delete(str(data.get("id", "")))
                self._send_json(HTTPStatus.OK, {"ok": True, "pool": pool})
                return

            if path == "/api/queue/add-text":
                added = svc.queue_add_text(str(data.get("text", "")))
                state = svc.get_state()
                self._send_json(HTTPStatus.OK, {"ok": True, "added": added, "queue": state["queue"]})
                return

            if path == "/api/queue/add-leads":
                ids = data.get("ids") or []
                added = svc.queue_add_lead_ids([str(x) for x in ids])
                state = svc.get_state()
                self._send_json(HTTPStatus.OK, {"ok": True, "added": added, "queue": state["queue"]})
                return

            if path == "/api/queue/remove":
                queue = svc.queue_remove(str(data.get("email", "")))
                self._send_json(HTTPStatus.OK, {"ok": True, "queue": queue})
                return

            if path == "/api/queue/clear":
                queue = svc.queue_clear()
                self._send_json(HTTPStatus.OK, {"ok": True, "queue": queue})
                return

            if path == "/api/queue/purge-sent":
                queue = svc.queue_purge_sent()
                self._send_json(HTTPStatus.OK, {"ok": True, "queue": queue})
                return

            if path == "/api/queue/retry-failed":
                queue = svc.queue_retry_failed()
                self._send_json(HTTPStatus.OK, {"ok": True, "queue": queue})
                return

            if path == "/api/queue/requeue":
                queue = svc.queue_requeue_email(str(data.get("email", "")))
                self._send_json(HTTPStatus.OK, {"ok": True, "queue": queue})
                return

            if path == "/api/queue/deduplicate":
                stats = svc.queue_deduplicate()
                state = svc.get_state()
                self._send_json(HTTPStatus.OK, {"ok": True, "stats": stats, "queue": state["queue"]})
                return

            if path == "/api/attachments/delete":
                attachments = svc.delete_attachment(
                    str(data.get("kind", "")),
                    str(data.get("filename", "")),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "attachments": attachments})
                return

            if path == "/api/leads/manual":
                res = svc.add_manual_lead(data)
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/leads/manual-batch":
                res = svc.add_manual_leads_batch(
                    rows=data.get("rows") or [],
                    also_queue=bool(data.get("also_queue", False)),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/letter/export-zip":
                zip_bytes = svc.export_dossiers_zip(
                    lead_ids=data.get("ids") or None,
                    filename_pattern=str(data.get("filename_pattern") or "Bewerbung_{{FIRMA}}"),
                    letter_only=bool(data.get("letter_only", False)),
                )
                self._send_bytes(
                    HTTPStatus.OK,
                    "application/zip",
                    zip_bytes,
                    {"Content-Disposition": 'attachment; filename="ZUGZWANG_Bewerbungen.zip"'},
                )
                return

            if path == "/api/leads/update":
                lead = svc.update_lead(data)
                self._send_json(HTTPStatus.OK, {"ok": True, "lead": lead})
                return

            if path == "/api/leads/delete":
                deleted = svc.delete_leads(data.get("ids") or [])
                self._send_json(HTTPStatus.OK, {"ok": True, "deleted": deleted})
                return

            if path == "/api/search-dasoertliche":
                res = svc.search_dasoertliche(
                    keyword=str(data.get("keyword", "")),
                    city=str(data.get("city", "")),
                    max_results=int(data.get("max_results", 25) or 25),
                    crawl_websites=bool(data.get("crawl_websites", True)),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/search-ausbildung":
                res = svc.search_ausbildung(
                    keyword=str(data.get("keyword", "")),
                    city=str(data.get("city", "")),
                    radius=int(data.get("radius", 25) or 25),
                    max_results=int(data.get("max_results", 25) or 25),
                    crawl_websites=bool(data.get("crawl_websites", True)),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/search-azubiyo":
                res = svc.search_azubiyo(
                    keyword=str(data.get("keyword", "")),
                    city=str(data.get("city", "")),
                    max_results=int(data.get("max_results", 25) or 25),
                    crawl_websites=bool(data.get("crawl_websites", True)),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/search-aubiplus":
                res = svc.search_aubiplus(
                    keyword=str(data.get("keyword", "")),
                    city=str(data.get("city", "")),
                    radius=int(data.get("radius", 25) or 25),
                    max_results=int(data.get("max_results", 25) or 25),
                    crawl_websites=bool(data.get("crawl_websites", True)),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/search-multi":
                sources = data.get("sources") or []
                res = svc.search_multi(
                    sources=[str(s) for s in sources],
                    keyword=str(data.get("keyword", "")),
                    city=str(data.get("city", "")),
                    offer_type=str(data.get("offer_type", "Arbeit")),
                    radius=int(data.get("radius", 25) or 25),
                    max_results=int(data.get("max_results", 25) or 25),
                    crawl_websites=bool(data.get("crawl_websites", True)),
                    domain_hint=str(data.get("domain_hint", "")),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/search-maps":
                res = svc.search_maps(
                    keyword=str(data.get("keyword", "")),
                    city=str(data.get("city", "")),
                    max_results=int(data.get("max_results", 25) or 25),
                    crawl_websites=bool(data.get("crawl_websites", True)),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/search-jobsuche":
                res = svc.search_jobsuche(
                    job_title=str(data.get("job_title", "")),
                    city=str(data.get("city", "")),
                    offer_type=str(data.get("offer_type", "Arbeit")),
                    max_results=int(data.get("max_results", 30) or 30),
                    radius=int(data.get("radius", 25) or 25),
                    published_days=int(data.get("published_days", 0) or 0),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/broadcast/start":
                ok, msg = svc.start_broadcast(
                    send_one=bool(data.get("send_one", False)),
                    batch_size=int(data.get("batch_size", 0) or 0),
                )
                status = HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST
                self._send_json(status, {"ok": ok, "message": msg})
                return

            if path == "/api/broadcast/stop":
                msg = svc.stop_broadcast()
                self._send_json(HTTPStatus.OK, {"ok": True, "message": msg})
                return

            if path == "/api/broadcast/schedule":
                ok, msg, st = svc.schedule_broadcast(
                    run_at=str(data.get("run_at", "")),
                    batch_size=int(data.get("batch_size", 0) or 0),
                )
                self._send_json(HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST, {"ok": ok, "message": msg, "status": st})
                return

            if path == "/api/broadcast/schedule-cancel":
                st = svc.cancel_scheduled_broadcast()
                self._send_json(HTTPStatus.OK, {"ok": True, "status": st})
                return

            if path == "/api/tasks/cancel":
                cancelled = svc.cancel_task(str(data.get("id", "")))
                self._send_json(HTTPStatus.OK, {"ok": cancelled, "tasks": svc.list_active_tasks()})
                return

            if path == "/api/preview-email":
                preview = svc.preview_email(
                    email=str(data.get("email", "")),
                    lead_id=str(data.get("lead_id", "")),
                    subject_override=data.get("subject"),
                    body_override=data.get("body"),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **preview})
                return

            if path == "/api/logs/clear":
                svc.clear_logs()
                self._send_json(HTTPStatus.OK, {"ok": True})
                return

            if path == "/api/queue/update":
                queue = svc.update_queue_item(str(data.get("email", "")), data)
                self._send_json(HTTPStatus.OK, {"ok": True, "queue": queue})
                return

            if path == "/api/history/clear":
                svc.clear_history()
                self._send_json(HTTPStatus.OK, {"ok": True, "history": []})
                return

            if path == "/api/send-test":
                ok, msg = svc.send_test_email(data if data else None)
                self._send_json(HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST, {"ok": ok, "message": msg})
                return

            if path == "/api/crawl-websites":
                res = svc.crawl_websites(
                    urls_text=str(data.get("urls", "")),
                    also_queue=bool(data.get("also_queue", False)),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/leads/enrich":
                ids = data.get("ids")
                res = svc.enrich_missing_lead_emails([str(x) for x in ids] if ids else None)
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/leads/clear":
                cleared = svc.clear_all_leads()
                self._send_json(HTTPStatus.OK, {"ok": True, "cleared": cleared})
                return

            if path == "/api/backup/restore":
                res = svc.restore_backup_json(data)
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/security/pin":
                if is_multiuser_enabled():
                    self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Each account uses its own login password in multi-user mode."})
                    return
                sec = svc.update_web_pin(
                    action=str(data.get("action", "set")),
                    current_pin=str(data.get("current_pin", "")),
                    new_pin=str(data.get("new_pin", "")),
                )
                extra_hdr = (
                    {"Set-Cookie": self._session_cookie_header(svc.sign_session())}
                    if sec.get("pin_enabled")
                    else {"Set-Cookie": self._session_cookie_header("", clear=True)}
                )
                self._send_json(
                    HTTPStatus.OK,
                    {"ok": True, "security": sec, "auth_required": bool(sec.get("pin_enabled"))},
                    extra_hdr,
                )
                return

            if path == "/api/security/license":
                ok, msg, sec = svc.activate_license(str(data.get("license_key", "")))
                self._send_json(
                    HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
                    {"ok": ok, "message": msg, "security": sec},
                )
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Unknown API endpoint"})


def run_server(host: str | None = None, port: int | None = None) -> None:
    ensure_cloud_pulled()
    try:
        restored = restore_scheduled_workspaces()
        if restored:
            print(f"Restored {restored} scheduled workspace(s)", flush=True)
    except Exception:
        pass
    bind_host = host or os.environ.get("HOST", "0.0.0.0")
    bind_port = port if port is not None else int(os.environ.get("PORT", "7860"))
    ThreadingHTTPServer.allow_reuse_address = True
    ThreadingHTTPServer.daemon_threads = True
    server = ThreadingHTTPServer((bind_host, bind_port), ZugzwangWebHandler)

    def _graceful_stop(_signum: int, _frame: Any) -> None:
        threading.Thread(target=server.shutdown, daemon=True).start()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, _graceful_stop)
        except Exception:
            pass

    print(f"ZUGZWANG Web running on http://{bind_host}:{bind_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        get_cloud_sync().flush(timeout=8.0)
        server.server_close()


if __name__ == "__main__":
    run_server()
