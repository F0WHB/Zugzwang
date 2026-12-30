"""
ZUGZWANG - Headless Web Mailer & Campaign Service
Reuses core storage, email extraction, sender pool rotation, and DIN 5008 PDF generation
without requiring PySide6 so the app runs cleanly on lightweight headless cloud servers.
"""

from __future__ import annotations

import asyncio
import base64
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import random
import uuid
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.policy import SMTPUTF8
from email.utils import formataddr
import hashlib
import hmac
import html as html_lib
import io
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import smtplib
import socket
import sqlite3
import ssl
import tempfile
import threading
import time
from typing import Any, Optional
from urllib.parse import quote, urljoin, urlparse
import zipfile

import httpx

from ..core.config import (
    APP_BUILD,
    APP_VERSION,
    ConfigManager,
    _default_base_app_data_dir,
    config_manager,
    get_app_data_dir,
    get_memory_db_path,
    workspace_context,
)
from ..core.logger import get_logger
from ..core.models import LeadRecord, SearchConfig, SourceType
from ..core.security import (
    LicenseManager,
    MAX_FREE_TRIAL_EMAILS,
    MAX_FREE_TRIAL_PDFS,
    MAX_FREE_TRIAL_SCRAPS,
)
from .bewerbung_pdf_service import (
    clean_street_address,
    export_bewerbungsmappe,
    render_letter_as_pdf_page,
)
from .cloud_sync import get_cloud_sync
from bs4 import BeautifulSoup
from .email_extractor import (
    _is_valid_email,
    deduplicate_emails,
    extract_contact_person_from_html,
    extract_emails_from_html,
    extract_emails_from_text,
    normalize_website,
)
from .export_service import ExportService
from .import_service import ImportService
from .jobsuche_api import JobsucheAPIClient
from .sender_pool_service import (
    SenderAccount,
    add_sender_account,
    delete_sender_account,
    get_active_pool,
    get_sender_accounts,
    record_account_send,
    save_sender_accounts,
    test_smtp_account,
)

logger = get_logger(__name__)

_PUBLIC_WEBMAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "hotmail.de",
    "live.com", "live.de", "msn.com", "yahoo.com", "yahoo.de", "gmx.de",
    "gmx.net", "gmx.at", "gmx.ch", "web.de", "t-online.de", "freenet.de",
    "icloud.com", "me.com", "mac.com", "proton.me", "protonmail.com",
    "posteo.de", "mailbox.org", "aol.com", "arcor.de",
}

_DEFAULT_LETTER_TEMPLATE = (
    "{{SENDER_NAME}}\n"
    "{{SENDER_ADDRESS}}\n"
    "{{SENDER_CITY}}\n"
    "{{SENDER_EMAIL}} | {{SENDER_PHONE}}\n\n"
    "{{FIRMA}}\n"
    "{{EMPFAENGER_ZEILE}}\n"
    "{{ADRESSE}}\n"
    "{{PLZ}} {{ORT}}\n\n"
    "{{SENDER_CITY}}, {{DATUM}}\n\n"
    "Bewerbung als {{BERUF}}\n\n"
    "{{ANREDE}}\n\n"
    "mit großem Interesse bewerbe ich mich bei {{FIRMA}} als {{BERUF}}.\n\n"
    "Durch meine bisherigen praktischen Erfahrungen und mein hohes Engagement möchte ich Ihr Team "
    "zuverlässig unterstützen und mich fachlich weiterentwickeln.\n\n"
    "Anbei erhalten Sie meine vollständigen Bewerbungsunterlagen zur Durchsicht. Über eine "
    "Einladung zu einem persönlichen Gespräch freue ich mich sehr.\n\n"
    "Mit freundlichen Grüßen\n\n"
    "{{SENDER_NAME}}"
)

_DEFAULT_EMAIL_BODY = (
    "{{ANREDE}}\n\n"
    "mit großem Interesse bewerbe ich mich bei {{FIRMA}} als {{BERUF}}.\n\n"
    "Im Anhang finden Sie meine vollständigen Bewerbungsunterlagen.\n"
    "Über eine Rückmeldung freue ich mich sehr.\n\n"
    "Mit freundlichen Grüßen\n"
    "{{SENDER_NAME}}"
)


@dataclass
class QueueRecipient:
    email: str
    company_name: str = ""
    contact_person: str = ""
    job_title: str = ""
    address: str = ""
    city: str = ""
    postal_code: str = ""
    website: str = ""
    lead_id: str = ""
    status: str = "pending"  # pending | sent | failed
    error: str = ""


def _parse_interval_bounds(raw: str) -> tuple[float, float]:
    text = str(raw or "45").strip()
    if "-" in text:
        parts = [p.strip() for p in text.split("-", 1)]
        try:
            lo = max(1.0, float(parts[0]))
            hi = max(lo, float(parts[1]))
            return lo, hi
        except Exception:
            return 45.0, 45.0
    try:
        val = max(1.0, float(text))
        return val, val
    except Exception:
        return 45.0, 45.0


def _german_today() -> str:
    months = [
        "Januar", "Februar", "März", "April", "Mai", "Juni",
        "Juli", "August", "September", "Oktober", "November", "Dezember",
    ]
    now = datetime.now()
    return f"{now.day:02d}. {months[now.month - 1]} {now.year}"


def _format_salutation(contact_person: str) -> str:
    c = (contact_person or "").strip()
    if not c:
        return "Sehr geehrte Damen und Herren,"
    low = c.lower()
    if low.startswith("herr ") or " herr " in f" {low}":
        return f"Sehr geehrter {c},"
    if low.startswith("frau ") or " frau " in f" {low}":
        return f"Sehr geehrte {c},"
    return f"Sehr geehrte(r) {c},"


def _role_score(email: str) -> int:
    local = email.split("@", 1)[0].lower()
    if any(k in local for k in ("bewerbung", "karriere", "ausbildung", "jobs", "recruit", "talent")):
        return 4
    if any(k in local for k in ("personal", "hr", "jobs")):
        return 3
    if any(k in local for k in ("kontakt", "contact")):
        return 2
    if local in ("info", "office", "mail", "hello", "verwaltung"):
        return 1
    return 2


_MASK_SENTINEL = "\u2022" * 8
_ENC_PREFIX = "enc:v1:"


def _xor_keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    blocks: list[bytes] = []
    counter = 0
    produced = 0
    while produced < length:
        block = hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest()
        blocks.append(block)
        produced += len(block)
        counter += 1
    return b"".join(blocks)[:length]


def _hash_pin(pin: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), bytes.fromhex(salt), 120_000).hex()
    return f"pbkdf2$sha256$120000${salt}${digest}"


def _verify_pin_hash(pin: str, stored: str) -> bool:
    parts = (stored or "").split("$")
    if len(parts) != 5 or parts[0] != "pbkdf2" or parts[1] != "sha256":
        return False
    try:
        iters = int(parts[2])
        salt = bytes.fromhex(parts[3])
        expected = parts[4]
    except Exception:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, iters).hex()
    return hmac.compare_digest(digest, expected)


class WebMailerService:
    """Thread-safe controller backing the hosted browser application."""

    def __init__(
        self,
        workspace_id: str = "default",
        data_dir: Path | None = None,
        owner_email: str = "",
    ) -> None:
        self.workspace_id = workspace_id or "default"
        self.owner_email = owner_email
        self._data_dir = Path(data_dir) if data_dir is not None else _default_base_app_data_dir()
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._cm = ConfigManager.create_isolated(self._data_dir)
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._broadcast_running = False
        self._progress_done = 0
        self._progress_total = 0
        self._progress_sent = 0
        self._progress_failed = 0
        self._pause_until_ts: float = 0.0
        self._active_tasks: dict[str, dict[str, Any]] = {}
        self._task_cancel_events: dict[str, threading.Event] = {}
        self._scheduler_stop = threading.Event()
        self._logs: deque[dict[str, Any]] = deque(maxlen=400)
        self._log_seq = 0
        self._export = ExportService()
        self._importer = ImportService()
        with self.workspace_ctx():
            if self.workspace_id != "default":
                user_mid = hashlib.sha256(f"zugzwang-ws:{self.workspace_id}".encode("utf-8")).hexdigest()[:16].upper()
                mid_path = self._data_dir / "machine_id.txt"
                if not mid_path.exists():
                    mid_path.write_text(user_mid, encoding="utf-8")
                    self._sync_local(mid_path, immediate=True)
                if getattr(self._cm.settings, "machine_id", "") != user_mid:
                    self._cm.settings.machine_id = user_mid
                    self._cm.flush()
            self._queue: list[QueueRecipient] = self._load_queue()
            self._history: list[dict[str, Any]] = self._load_history()
            self._web_cfg: dict[str, Any] = self._load_web_cfg()
            if owner_email and not self._web_cfg.get("sender_email"):
                self._web_cfg["sender_email"] = owner_email
            self._ensure_defaults()
        self._scheduler_thread = threading.Thread(
            target=self._run_schedule_watcher,
            daemon=True,
            name=f"WebScheduleWatcher-{self.workspace_id}",
        )
        self._scheduler_thread.start()
        self._log("INFO", f"ZUGZWANG Web Mailer v{APP_VERSION} (Build {APP_BUILD}) initialized")

    def workspace_ctx(self):
        return workspace_context(self._data_dir, self._cm)

    def _sync_local(self, p: Path, immediate: bool = False) -> None:
        if p.suffix.lower() == ".db" and p.exists():
            try:
                conn = sqlite3.connect(str(p), timeout=5.0)
                try:
                    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                    conn.commit()
                finally:
                    conn.close()
            except Exception:
                pass
        get_cloud_sync().sync_file(p, _default_base_app_data_dir(), immediate=immediate)

    # ── Paths & Config Persistence ────────────────────────────────────────────

    def _web_cfg_path(self) -> Path:
        return get_app_data_dir() / "web_settings.json"

    def _queue_path(self) -> Path:
        return get_app_data_dir() / "web_queue.json"

    def _history_path(self) -> Path:
        return get_app_data_dir() / "web_sent_history.json"

    def _attachments_dir(self) -> Path:
        d = get_app_data_dir() / "web_attachments"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _docs_dir(self) -> Path:
        d = get_app_data_dir() / "documents"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _secret_key_path(self) -> Path:
        return get_app_data_dir() / "web_secret.key"

    def _load_secret_key(self) -> bytes:
        kp = self._secret_key_path()
        if kp.exists():
            try:
                raw = kp.read_bytes().strip()
                if len(raw) >= 64:
                    return bytes.fromhex(raw.decode("ascii"))
            except Exception:
                pass
        key = secrets.token_bytes(32)
        try:
            kp.write_text(key.hex(), encoding="ascii")
            os.chmod(kp, 0o600)
            self._sync_local(kp, immediate=True)
        except Exception:
            pass
        return key

    def _encrypt_secret(self, value: str) -> str:
        plain = value or ""
        if not plain:
            return ""
        if plain.startswith(_ENC_PREFIX):
            return plain
        key = self._load_secret_key()
        nonce = secrets.token_bytes(16)
        raw_bytes = plain.encode("utf-8")
        stream = _xor_keystream(key, nonce, len(raw_bytes))
        cipher = bytes(a ^ b for a, b in zip(raw_bytes, stream))
        mac = hmac.new(key, nonce + cipher, hashlib.sha256).hexdigest()
        return f"{_ENC_PREFIX}{nonce.hex()}:{cipher.hex()}:{mac}"

    def _decrypt_secret(self, value: str) -> str:
        raw = value or ""
        if not raw or not raw.startswith(_ENC_PREFIX):
            return raw
        try:
            rest = raw[len(_ENC_PREFIX):]
            nonce_hex, cipher_hex, mac_hex = rest.split(":", 2)
            nonce = bytes.fromhex(nonce_hex)
            cipher = bytes.fromhex(cipher_hex)
            key = self._load_secret_key()
            expected_mac = hmac.new(key, nonce + cipher, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(mac_hex, expected_mac):
                return ""
            stream = _xor_keystream(key, nonce, len(cipher))
            plain = bytes(a ^ b for a, b in zip(cipher, stream))
            return plain.decode("utf-8")
        except Exception:
            return ""

    def _decrypted_smtp_pass(self) -> str:
        return self._decrypt_secret(config_manager.settings.email_smtp_pass or "")

    def _decrypted_resend_key(self) -> str:
        return self._decrypt_secret(self._web_cfg.get("resend_api_key") or "")

    def _decrypted_brevo_key(self) -> str:
        return self._decrypt_secret(self._web_cfg.get("brevo_api_key") or "")

    def _serialize_pool(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for a in get_sender_accounts():
            d = asdict(a)
            has_pw = bool(d.get("password"))
            d["password"] = _MASK_SENTINEL if has_pw else ""
            d["password_set"] = has_pw
            out.append(d)
        return out

    # ── Web PIN, Sessions & License Activation ────────────────────────────────

    def pin_mode(self) -> str:
        mode = str(self._web_cfg.get("web_pin_mode") or "").strip().lower()
        if mode == "custom" and self._web_cfg.get("web_pin_hash"):
            return "custom"
        if mode == "disabled":
            env_pin = os.environ.get("ZUGZWANG_WEB_PIN", "").strip()
            return "env" if env_pin else "open"
        if os.environ.get("ZUGZWANG_WEB_PIN", "").strip():
            return "env"
        return "open"

    def is_pin_required(self) -> bool:
        return self.pin_mode() != "open"

    def verify_web_pin(self, supplied: str) -> bool:
        pin = (supplied or "").strip()
        mode = self.pin_mode()
        if mode == "open":
            return True
        if mode == "custom":
            return _verify_pin_hash(pin, str(self._web_cfg.get("web_pin_hash") or ""))
        env_pin = os.environ.get("ZUGZWANG_WEB_PIN", "").strip()
        return hmac.compare_digest(pin, env_pin)

    def _session_hmac_key(self) -> bytes:
        base = os.environ.get("ZUGZWANG_SECRET", "").strip().encode("utf-8")
        if not base:
            base = self._load_secret_key()
        epoch = int(self._web_cfg.get("pin_epoch", 1) or 1)
        pin_salt = str(self._web_cfg.get("web_pin_hash") or os.environ.get("ZUGZWANG_WEB_PIN", ""))
        return hashlib.sha256(base + f"|{epoch}|{pin_salt}".encode("utf-8")).digest()

    def sign_session(self, ts: int | None = None) -> str:
        stamp = int(ts if ts is not None else time.time())
        sig = hmac.new(self._session_hmac_key(), str(stamp).encode("utf-8"), hashlib.sha256).hexdigest()
        return f"{stamp}.{sig}"

    def verify_session(self, token: str) -> bool:
        if not self.is_pin_required():
            return True
        if not token or "." not in token:
            return False
        ts_str, sig = token.split(".", 1)
        try:
            ts = int(ts_str)
        except ValueError:
            return False
        if abs(time.time() - ts) > 30 * 86400:
            return False
        expected = hmac.new(self._session_hmac_key(), str(ts).encode("utf-8"), hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, expected)

    def update_web_pin(self, action: str = "set", current_pin: str = "", new_pin: str = "") -> dict[str, Any]:
        with self._lock:
            act = (action or "set").strip().lower()
            if self.is_pin_required():
                if not self.verify_web_pin(current_pin):
                    raise ValueError("Current PIN is incorrect.")
            if act == "clear":
                if os.environ.get("ZUGZWANG_WEB_PIN", "").strip():
                    raise ValueError("Server ZUGZWANG_WEB_PIN env lock is active; set a custom PIN instead or unset it on the server.")
                self._web_cfg["web_pin_mode"] = "disabled"
                self._web_cfg["web_pin_hash"] = ""
            else:
                clean = (new_pin or "").strip()
                if len(clean) < 4:
                    raise ValueError("Passcode / PIN must be at least 4 characters.")
                self._web_cfg["web_pin_mode"] = "custom"
                self._web_cfg["web_pin_hash"] = _hash_pin(clean)
            self._web_cfg["pin_epoch"] = int(self._web_cfg.get("pin_epoch", 1) or 1) + 1
            self._save_web_cfg()
            self._log("INFO", "Updated workspace passcode protection" if act != "clear" else "Removed custom workspace passcode")
            return self.get_security_status()

    def _license_target_id(self) -> Optional[str]:
        if self.owner_email:
            return LicenseManager.web_account_id(self.owner_email)
        return None

    def is_license_active(self) -> bool:
        return LicenseManager.is_active(bound_id=self._license_target_id(), cm=self._cm)

    def get_security_status(self) -> dict[str, Any]:
        target_id = self._license_target_id()
        mid = target_id or LicenseManager.get_machine_id()
        active = self.is_license_active()
        lk = str(getattr(self._cm.settings, "license_key", "") or "")
        lic_info = LicenseManager.get_license_info(lk) if (active and lk) else {}
        return {
            "multiuser": is_multiuser_enabled(),
            "user_email": self.owner_email or "",
            "workspace_id": self.workspace_id,
            "pin_enabled": self.is_pin_required(),
            "pin_mode": self.pin_mode(),
            "env_pin_active": bool(os.environ.get("ZUGZWANG_WEB_PIN", "").strip()),
            "machine_id": mid,
            "id_label": "Account ID" if target_id else "Machine ID",
            "is_activated": active,
            "license_plan": lic_info.get("plan", ""),
            "license_key_masked": f"{lk[:9]}••••" if (active and lk) else "",
            "trial_search": LicenseManager.get_trial_status(bound_id=target_id, cm=self._cm),
            "trial_pdf": LicenseManager.get_pdf_trial_status(bound_id=target_id, cm=self._cm),
            "trial_email": LicenseManager.get_email_trial_status(bound_id=target_id, cm=self._cm),
        }

    def activate_license(self, key: str) -> tuple[bool, str, dict[str, Any]]:
        clean = (key or "").strip()
        if not clean:
            return False, "Enter a ZUGZWANG license key.", self.get_security_status()
        target_id = self._license_target_id()
        ok = LicenseManager.activate(clean, bound_id=target_id, cm=self._cm)
        if ok:
            plan = LicenseManager.get_license_info(clean).get("plan", "Pro")
            self._log("SUCCESS", f"ZUGZWANG license activated ({plan})")
            return True, f"License activated! {plan} unlocked.", self.get_security_status()
        self._log("WARNING", "Invalid or expired license key activation attempt")
        return False, "Invalid or expired license key for this Account / Machine ID.", self.get_security_status()

    def _load_web_cfg(self) -> dict[str, Any]:
        p = self._web_cfg_path()
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception as e:
                logger.warning("Failed reading web_settings.json: %s", e)
        return {}

    def _save_web_cfg(self) -> None:
        p = self._web_cfg_path()
        p.write_text(
            json.dumps(self._web_cfg, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        self._sync_local(p, immediate=True)

    def _load_queue(self) -> list[QueueRecipient]:
        p = self._queue_path()
        if not p.exists():
            return []
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            items: list[QueueRecipient] = []
            for row in raw:
                if isinstance(row, dict) and row.get("email"):
                    items.append(QueueRecipient(**{
                        k: row.get(k, getattr(QueueRecipient, k, ""))
                        for k in QueueRecipient.__dataclass_fields__
                        if k in row or k == "email"
                    }))
            return items
        except Exception as e:
            logger.warning("Failed reading web_queue.json: %s", e)
            return []

    def _save_queue(self) -> None:
        p = self._queue_path()
        p.write_text(
            json.dumps([asdict(q) for q in self._queue], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        self._sync_local(p)

    def _load_history(self) -> list[dict[str, Any]]:
        p = self._history_path()
        if not p.exists():
            return []
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            return [r for r in raw if isinstance(r, dict) and r.get("email")]
        except Exception:
            return []

    def _save_history(self) -> None:
        p = self._history_path()
        p.write_text(
            json.dumps(self._history[-500:], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        self._sync_local(p)

    def _record_sent_history(self, rec: QueueRecipient, subject: str, provider: str) -> None:
        with self._lock:
            self._history.append({
                "email": rec.email,
                "company_name": rec.company_name,
                "job_title": rec.job_title,
                "subject": subject,
                "provider": provider,
                "sent_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            })
            self._history = self._history[-500:]
            self._save_history()

    def _sent_email_set(self) -> set[str]:
        return {str(h.get("email", "")).strip().lower() for h in self._history if h.get("email")}

    def get_history(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(reversed(self._history))

    def clear_history(self) -> None:
        with self._lock:
            self._history.clear()
            self._save_history()
            self._log("INFO", "Cleared sent outreach history")

    def _ensure_defaults(self) -> None:
        s = config_manager.settings
        if not s.email_subject:
            s.email_subject = "Bewerbung als {{BERUF}}"
        if not s.email_body:
            s.email_body = _DEFAULT_EMAIL_BODY
        self._web_cfg.setdefault("delivery_provider", os.getenv("ZUGZWANG_DELIVERY_PROVIDER", "smtp"))
        self._web_cfg.setdefault("resend_api_key", os.getenv("RESEND_API_KEY", ""))
        self._web_cfg.setdefault("brevo_api_key", os.getenv("BREVO_API_KEY", ""))
        self._web_cfg.setdefault("batch_size", 50)
        self._web_cfg.setdefault("auto_generate_pdf", True)
        self._web_cfg.setdefault("letter_template", _DEFAULT_LETTER_TEMPLATE)
        self._web_cfg.setdefault("sender_name", s.email_from_name or "")
        self._web_cfg.setdefault("sender_email", s.email_smtp_user or "")
        self._web_cfg.setdefault("sender_phone", "")
        self._web_cfg.setdefault("sender_address", "")
        self._web_cfg.setdefault("sender_city", "")
        self._web_cfg.setdefault("sender_beruf", "Pflegefachkraft (m/w/d)")
        self._web_cfg.setdefault("discovery_paths", "impressum, kontakt, contact, karriere, jobs, bewerbung")
        self._web_cfg.setdefault("domain_blacklist", "indeed.de, stepstone.de, monster.de, xing.com, linkedin.com")
        self._web_cfg.setdefault("signature_image_path", "")
        self._web_cfg.setdefault("recent_searches", [])
        if s.email_smtp_pass and not str(s.email_smtp_pass).startswith(_ENC_PREFIX):
            s.email_smtp_pass = self._encrypt_secret(s.email_smtp_pass)
            config_manager.save()
        rk = str(self._web_cfg.get("resend_api_key") or "")
        if rk and not rk.startswith(_ENC_PREFIX):
            self._web_cfg["resend_api_key"] = self._encrypt_secret(rk)
        bk = str(self._web_cfg.get("brevo_api_key") or "")
        if bk and not bk.startswith(_ENC_PREFIX):
            self._web_cfg["brevo_api_key"] = self._encrypt_secret(bk)
        self._save_web_cfg()

    def _log(self, level: str, message: str) -> None:
        with self._lock:
            self._log_seq += 1
            self._logs.append({
                "id": self._log_seq,
                "ts": datetime.now().strftime("%H:%M:%S"),
                "level": level.upper(),
                "message": str(message),
            })

    # ── State & Settings ──────────────────────────────────────────────────────

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            s = config_manager.settings
            accounts = get_sender_accounts()
            db_path = get_memory_db_path()
            lead_count = 0
            if db_path.exists():
                try:
                    conn = sqlite3.connect(str(db_path), timeout=5.0)
                    lead_count = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
                    conn.close()
                except Exception:
                    pass

            smtp_pass_set = bool(self._decrypted_smtp_pass())
            resend_key_set = bool(self._decrypted_resend_key())
            brevo_key_set = bool(self._decrypted_brevo_key())
            return {
                "app": {"version": APP_VERSION, "build": APP_BUILD},
                "settings": {
                    "delivery_provider": self._web_cfg.get("delivery_provider", "smtp"),
                    "resend_api_key": _MASK_SENTINEL if resend_key_set else "",
                    "resend_api_key_set": resend_key_set,
                    "brevo_api_key": _MASK_SENTINEL if brevo_key_set else "",
                    "brevo_api_key_set": brevo_key_set,
                    "email_smtp_host": s.email_smtp_host,
                    "email_smtp_port": s.email_smtp_port,
                    "email_smtp_user": s.email_smtp_user,
                    "email_smtp_pass": _MASK_SENTINEL if smtp_pass_set else "",
                    "email_smtp_pass_set": smtp_pass_set,
                    "email_from_name": s.email_from_name,
                    "email_reply_to": s.email_reply_to,
                    "email_use_ssl": s.email_smtp_ssl,
                    "email_use_starttls": s.email_smtp_tls,
                    "email_interval": s.email_interval,
                    "email_rotation_mode": s.email_rotation_mode,
                    "email_subject": s.email_subject,
                    "email_body": s.email_body,
                    "email_body_html": s.email_body_html,
                    "batch_size": int(self._web_cfg.get("batch_size", 50) or 50),
                    "auto_generate_pdf": bool(self._web_cfg.get("auto_generate_pdf", True)),
                    "auto_pause_enabled": bool(self._web_cfg.get("auto_pause_enabled", False)),
                    "auto_pause_every": max(1, int(self._web_cfg.get("auto_pause_every", 50) or 50)),
                    "auto_pause_minutes": max(1, int(self._web_cfg.get("auto_pause_minutes", 30) or 30)),
                    "auto_pause_mode": str(self._web_cfg.get("auto_pause_mode", "fixed") or "fixed"),
                    "skip_sent_enabled": bool(self._web_cfg.get("skip_sent_enabled", True)),
                    "skip_sent_scope": str(self._web_cfg.get("skip_sent_scope", "all") or "all"),
                    "skip_domains_text": str(self._web_cfg.get("skip_domains_text", "") or ""),
                    "letter_style": str(self._web_cfg.get("letter_style", "classic") or "classic"),
                    "bewerbung_export_mode": s.bewerbung_export_mode or "full",
                    "bewerbung_doc_order": s.bewerbung_doc_order or '["deckblatt", "anschreiben", "lebenslauf", "zeugnisse"]',
                    "letter_template": self._web_cfg.get("letter_template", _DEFAULT_LETTER_TEMPLATE),
                    "sender_name": self._web_cfg.get("sender_name", ""),
                    "sender_email": self._web_cfg.get("sender_email", ""),
                    "sender_phone": self._web_cfg.get("sender_phone", ""),
                    "sender_address": self._web_cfg.get("sender_address", ""),
                    "sender_city": self._web_cfg.get("sender_city", ""),
                    "sender_beruf": self._web_cfg.get("sender_beruf", ""),
                    "discovery_paths": self._web_cfg.get("discovery_paths", ""),
                    "domain_blacklist": self._web_cfg.get("domain_blacklist", ""),
                    "ui_state": self._web_cfg.get("ui_state", {}),
                    "last_search_results": self._web_cfg.get("last_search_results", []),
                    "recent_searches": list(self._web_cfg.get("recent_searches") or []),
                },
                "pool": self._serialize_pool(),
                "security": self.get_security_status(),
                "attachments": self.list_attachments(),
                "queue": self._serialize_queue(),
                "leads_count": lead_count,
                "history_count": len(self._history),
                "status": self.get_broadcast_status(),
            }

    def _serialize_queue(self) -> list[dict[str, Any]]:
        sent_set = self._sent_email_set()
        out: list[dict[str, Any]] = []
        for q in self._queue:
            d = asdict(q)
            d["previously_sent"] = q.status != "sent" and q.email.strip().lower() in sent_set
            out.append(d)
        return out

    def save_settings(self, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            s = config_manager.settings
            str_fields = (
                "email_smtp_host", "email_smtp_port", "email_smtp_user",
                "email_from_name", "email_reply_to",
                "email_interval", "email_rotation_mode", "email_subject",
                "email_body", "bewerbung_export_mode", "bewerbung_doc_order",
            )
            for key in str_fields:
                if key in data and data[key] is not None:
                    setattr(s, key, str(data[key]))
            if "email_smtp_pass" in data and data["email_smtp_pass"] is not None:
                raw_pw = str(data["email_smtp_pass"])
                if raw_pw != _MASK_SENTINEL:
                    s.email_smtp_pass = self._encrypt_secret(raw_pw)

            if "email_use_ssl" in data or "email_smtp_ssl" in data:
                s.email_smtp_ssl = bool(data.get("email_use_ssl", data.get("email_smtp_ssl")))
            if "email_use_starttls" in data or "email_smtp_tls" in data:
                s.email_smtp_tls = bool(data.get("email_use_starttls", data.get("email_smtp_tls")))
            if "email_body_html" in data:
                s.email_body_html = bool(data["email_body_html"])

            for key in (
                "delivery_provider", "letter_template", "letter_style",
                "sender_name", "sender_email", "sender_phone",
                "sender_address", "sender_city", "sender_beruf",
                "discovery_paths", "domain_blacklist",
                "auto_pause_mode", "skip_sent_scope", "skip_domains_text",
            ):
                if key in data and data[key] is not None:
                    self._web_cfg[key] = str(data[key])
            if "auto_pause_enabled" in data:
                self._web_cfg["auto_pause_enabled"] = bool(data["auto_pause_enabled"])
            if "skip_sent_enabled" in data:
                self._web_cfg["skip_sent_enabled"] = bool(data["skip_sent_enabled"])
            if "auto_pause_every" in data:
                try:
                    self._web_cfg["auto_pause_every"] = max(1, min(1000, int(data["auto_pause_every"])))
                except Exception:
                    pass
            if "auto_pause_minutes" in data:
                try:
                    self._web_cfg["auto_pause_minutes"] = max(1, min(720, int(data["auto_pause_minutes"])))
                except Exception:
                    pass
            if "resend_api_key" in data and data["resend_api_key"] is not None:
                raw_rk = str(data["resend_api_key"])
                if raw_rk != _MASK_SENTINEL:
                    self._web_cfg["resend_api_key"] = self._encrypt_secret(raw_rk)
            if "brevo_api_key" in data and data["brevo_api_key"] is not None:
                raw_bk = str(data["brevo_api_key"])
                if raw_bk != _MASK_SENTINEL:
                    self._web_cfg["brevo_api_key"] = self._encrypt_secret(raw_bk)

            if "batch_size" in data:
                try:
                    self._web_cfg["batch_size"] = max(1, int(data["batch_size"]))
                except Exception:
                    pass
            if "auto_generate_pdf" in data:
                self._web_cfg["auto_generate_pdf"] = bool(data["auto_generate_pdf"])
            if isinstance(data.get("ui_state"), dict):
                cur_ui = self._web_cfg.get("ui_state")
                merged = dict(cur_ui) if isinstance(cur_ui, dict) else {}
                merged.update(data["ui_state"])
                self._web_cfg["ui_state"] = merged

            # Keep sender email/name synced only when omitted
            if s.email_smtp_user and "sender_email" not in data and not self._web_cfg.get("sender_email"):
                self._web_cfg["sender_email"] = s.email_smtp_user
            if s.email_from_name and "sender_name" not in data and not self._web_cfg.get("sender_name"):
                self._web_cfg["sender_name"] = s.email_from_name

            # Keep single default pool entry aligned when pool was seeded from primary SMTP
            accounts = get_sender_accounts()
            if accounts and len(accounts) == 1 and accounts[0].id == "default":
                accounts[0].email = s.email_smtp_user.strip()
                accounts[0].password = s.email_smtp_pass
                accounts[0].name = s.email_from_name
                save_sender_accounts(accounts)
            config_manager.save()
            config_manager.flush()

            self._save_web_cfg()
            self._sync_pdf_sender_db()
            return self.get_state()["settings"]

    def _sync_pdf_sender_db(self) -> None:
        db_path = get_memory_db_path()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path), timeout=5.0)
        try:
            conn.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
            pairs = [
                ("sender_name", self._web_cfg.get("sender_name", "")),
                ("sender_email", self._web_cfg.get("sender_email", "") or config_manager.settings.email_smtp_user),
                ("sender_phone", self._web_cfg.get("sender_phone", "")),
                ("sender_address", self._web_cfg.get("sender_address", "")),
                ("sender_city", self._web_cfg.get("sender_city", "")),
                ("sender_beruf", self._web_cfg.get("sender_beruf", "")),
                ("signature_image_path", self._web_cfg.get("signature_image_path", "")),
            ]
            conn.executemany("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", pairs)
            conn.commit()
        finally:
            conn.close()

    def test_connection(self, override: dict[str, Any] | None = None) -> tuple[bool, str]:
        if override:
            self.save_settings(override)
        provider = self._web_cfg.get("delivery_provider", "smtp")
        if provider == "resend":
            api_key = self._decrypted_resend_key().strip()
            if not api_key:
                return False, "Resend API key is required."
            try:
                resp = httpx.get(
                    "https://api.resend.com/domains",
                    headers={"Authorization": f"Bearer {api_key}"},
                    timeout=10.0,
                )
                if resp.status_code in (200, 201):
                    self._log("SUCCESS", "Resend HTTPS API connection verified")
                    return True, "Resend HTTPS API verified."
                return False, f"Resend API returned HTTP {resp.status_code}: {resp.text[:160]}"
            except Exception as e:
                return False, f"Resend connection error: {e}"
        if provider == "brevo":
            api_key = self._decrypted_brevo_key().strip()
            if not api_key:
                return False, "Brevo API key is required."
            base_url = os.getenv("ZUGZWANG_BREVO_URL", "https://api.brevo.com").rstrip("/")
            try:
                resp = httpx.get(
                    f"{base_url}/v3/account",
                    headers={"api-key": api_key, "Accept": "application/json"},
                    timeout=10.0,
                )
                if resp.status_code == 200:
                    self._log("SUCCESS", "Brevo HTTPS API connection verified")
                    return True, "Brevo HTTPS API verified."
                return False, f"Brevo API returned HTTP {resp.status_code}: {resp.text[:160]}"
            except Exception as e:
                return False, f"Brevo connection error: {e}"

        s = config_manager.settings
        try:
            port = int(s.email_smtp_port or 587)
        except ValueError:
            port = 587
        smtp_pass = self._decrypted_smtp_pass()
        if s.email_smtp_tls or s.email_smtp_ssl or port == 465:
            acc = SenderAccount(
                id="test",
                email=s.email_smtp_user.strip(),
                password=smtp_pass,
                name=s.email_from_name,
            )
            ok, msg = test_smtp_account(
                acc,
                host=s.email_smtp_host.strip(),
                port=port,
                use_ssl=bool(s.email_smtp_ssl or port == 465),
                timeout=10.0,
            )
        else:
            try:
                srv = smtplib.SMTP(s.email_smtp_host.strip(), port, timeout=10.0)
                srv.ehlo()
                if s.email_smtp_user and smtp_pass:
                    srv.login(s.email_smtp_user.strip(), smtp_pass)
                srv.quit()
                ok, msg = True, "Plain SMTP connection verified."
            except Exception as e:
                ok, msg = False, f"Connection failed: {e}"
        self._log("SUCCESS" if ok else "ERROR", f"SMTP test ({s.email_smtp_user.strip()}): {msg}")
        return ok, msg

    # ── Sender Pool ───────────────────────────────────────────────────────────

    def pool_add(self, email: str, password: str, name: str = "", daily_limit: int = 100) -> list[dict]:
        add_sender_account(
            email=email,
            password=self._encrypt_secret(password),
            name=name,
            daily_limit=int(daily_limit or 100),
        )
        config_manager.flush()
        self._log("INFO", f"Saved pool sender {email.strip()}")
        return self._serialize_pool()

    def pool_toggle(self, acc_id: str, enabled: bool) -> list[dict]:
        accounts = get_sender_accounts()
        for a in accounts:
            if a.id == acc_id:
                a.is_enabled = bool(enabled)
        save_sender_accounts(accounts)
        return self._serialize_pool()

    def pool_delete(self, acc_id: str) -> list[dict]:
        delete_sender_account(acc_id)
        return self._serialize_pool()

    # ── Attachments & Profile PDFs ────────────────────────────────────────────

    def list_attachments(self) -> dict[str, Any]:
        s = config_manager.settings
        zeug_paths: list[str] = []
        try:
            zeug_paths = json.loads(s.bewerbung_zeugnisse_paths or "[]")
        except Exception:
            zeug_paths = []
        extras = sorted(
            f.name for f in self._attachments_dir().iterdir()
            if f.is_file()
        )
        sig_p = self._web_cfg.get("signature_image_path", "")
        return {
            "deckblatt": Path(s.bewerbung_deckblatt_path).name if s.bewerbung_deckblatt_path and Path(s.bewerbung_deckblatt_path).exists() else "",
            "lebenslauf": Path(s.bewerbung_lebenslauf_path).name if s.bewerbung_lebenslauf_path and Path(s.bewerbung_lebenslauf_path).exists() else "",
            "zeugnisse": [Path(p).name for p in zeug_paths if p and Path(p).exists()],
            "extra": extras,
            "signature": Path(sig_p).name if sig_p and Path(sig_p).exists() else "",
        }

    def get_signature_file(self) -> Optional[Path]:
        sig_p = self._web_cfg.get("signature_image_path", "")
        if sig_p and Path(sig_p).is_file():
            return Path(sig_p)
        return None

    def export_queue_rows(self) -> list[dict[str, Any]]:
        with self._lock:
            return self._serialize_queue()

    def save_attachment(self, kind: str, filename: str, raw_bytes: bytes) -> dict[str, Any]:
        safe_name = re.sub(r'[<>:"/\\|?*]', "_", Path(filename).name).strip() or "attachment.pdf"
        s = config_manager.settings
        with self._lock:
            if kind == "signature":
                dest = self._docs_dir() / f"signature_{safe_name}"
                dest.write_bytes(raw_bytes)
                self._web_cfg["signature_image_path"] = str(dest)
                self._save_web_cfg()
                self._sync_pdf_sender_db()
                self._sync_local(dest, immediate=True)
            elif kind in ("deckblatt", "lebenslauf", "zeugnis"):
                dest = self._docs_dir() / safe_name
                dest.write_bytes(raw_bytes)
                if kind == "deckblatt":
                    s.bewerbung_deckblatt_path = str(dest)
                elif kind == "lebenslauf":
                    s.bewerbung_lebenslauf_path = str(dest)
                else:
                    try:
                        cur = json.loads(s.bewerbung_zeugnisse_paths or "[]")
                    except Exception:
                        cur = []
                    if str(dest) not in cur:
                        cur.append(str(dest))
                    s.bewerbung_zeugnisse_paths = json.dumps(cur)
                config_manager.save()
                self._sync_local(dest, immediate=True)
            else:
                dest = self._attachments_dir() / safe_name
                dest.write_bytes(raw_bytes)
                self._sync_local(dest, immediate=True)
            self._log("INFO", f"Uploaded {kind} document: {safe_name}")
            return self.list_attachments()

    def delete_attachment(self, kind: str, filename: str = "") -> dict[str, Any]:
        s = config_manager.settings
        with self._lock:
            if kind == "signature":
                self._web_cfg["signature_image_path"] = ""
                self._save_web_cfg()
                self._sync_pdf_sender_db()
            elif kind == "deckblatt":
                s.bewerbung_deckblatt_path = ""
            elif kind == "lebenslauf":
                s.bewerbung_lebenslauf_path = ""
            elif kind == "zeugnis":
                try:
                    cur = json.loads(s.bewerbung_zeugnisse_paths or "[]")
                except Exception:
                    cur = []
                cur = [p for p in cur if Path(p).name != filename]
                s.bewerbung_zeugnisse_paths = json.dumps(cur)
            elif kind == "extra" and filename:
                target = self._attachments_dir() / Path(filename).name
                if target.exists():
                    target.unlink()
                    get_cloud_sync().delete_file(target, _default_base_app_data_dir())
            config_manager.save()
            return self.list_attachments()

    # ── Leads DB & File Import ────────────────────────────────────────────────

    def _load_db_records(self) -> list[LeadRecord]:
        db_path = get_memory_db_path()
        if not db_path.exists():
            return []
        try:
            _, records = self._export.load_project(str(db_path))
            return records
        except Exception as e:
            logger.warning("Failed loading leads DB: %s", e)
            return []

    def list_leads(
        self,
        query: str = "",
        source: str = "",
        has_email: bool = False,
        email_filter: str = "",
        limit: int = 300,
    ) -> list[dict[str, Any]]:
        records = self._load_db_records()
        q = query.strip().lower()
        src = source.strip().lower()
        ef = email_filter.strip().lower() or ("has" if has_email else "all")
        out: list[dict[str, Any]] = []
        for r in records:
            if ef == "has" and not r.email:
                continue
            if ef == "missing" and r.email:
                continue
            r_src = r.source_type.value.lower()
            if src:
                if src in ("import", "file") and r_src not in ("file", "manual"):
                    continue
                elif src not in ("import", "file") and r_src != src:
                    continue
            if q:
                hay = " ".join([
                    r.company_name or "", r.email or "", r.city or "",
                    r.job_title or "", r.contact_person or "",
                ]).lower()
                if q not in hay:
                    continue
            out.append({
                "id": r.id or r.stable_id(),
                "company_name": r.company_name or "",
                "job_title": r.job_title or r.category or "",
                "email": r.email or "",
                "phone": r.phone or "",
                "contact_person": r.contact_person or "",
                "address": r.address or "",
                "city": r.city or "",
                "postal_code": r.postal_code or "",
                "website": r.website or "",
                "source_type": r.source_type.value,
                "status": getattr(r, "status", None) or "new",
            })
            if len(out) >= limit:
                break
        return out

    def import_leads_upload(self, filename: str, raw_bytes: bytes, also_queue: bool = False) -> dict[str, Any]:
        ext = Path(filename).suffix.lower()
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
            tf.write(raw_bytes)
            tmp_path = tf.name
        try:
            if ext in (".db", ".sqlite", ".sqlite3"):
                _, imported = self._export.load_project(tmp_path)
            else:
                imported = self._importer.import_from_file(tmp_path)
            if imported:
                self._export.save_records_to_db(imported, str(get_memory_db_path()))
                self._sync_local(get_memory_db_path())
            added_q = 0
            if also_queue and imported:
                added_q = self.queue_add_records(imported)
            self._log("INFO", f"Imported {len(imported)} lead(s) from {Path(filename).name}")
            return {"imported": len(imported), "queued": added_q}
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    def add_manual_lead(self, payload: dict[str, Any]) -> dict[str, Any]:
        rec = LeadRecord(
            source_type=SourceType.MANUAL,
            company_name=(payload.get("company_name") or "").strip() or None,
            job_title=(payload.get("job_title") or "").strip() or None,
            email=(payload.get("email") or "").strip() or None,
            phone=(payload.get("phone") or "").strip() or None,
            contact_person=(payload.get("contact_person") or "").strip() or None,
            address=(payload.get("address") or "").strip() or None,
            city=(payload.get("city") or "").strip() or None,
            postal_code=(payload.get("postal_code") or "").strip() or None,
            website=(payload.get("website") or "").strip() or None,
        ).normalize()
        self._export.save_records_to_db([rec], str(get_memory_db_path()))
        self._sync_local(get_memory_db_path())
        if payload.get("also_queue"):
            self.queue_add_records([rec])
        return {"id": rec.id or rec.stable_id()}

    def add_manual_leads_batch(self, rows: list[dict[str, Any]], also_queue: bool = False) -> dict[str, Any]:
        records: list[LeadRecord] = []
        for row in rows or []:
            if not isinstance(row, dict):
                continue
            comp = str(row.get("company_name") or "").strip()
            mail = str(row.get("email") or "").strip()
            if not comp and not mail:
                continue
            rec = LeadRecord(
                source_type=SourceType.MANUAL,
                company_name=comp or None,
                job_title=str(row.get("job_title") or "").strip() or None,
                email=mail or None,
                phone=str(row.get("phone") or "").strip() or None,
                contact_person=str(row.get("contact_person") or "").strip() or None,
                address=str(row.get("address") or "").strip() or None,
                city=str(row.get("city") or "").strip() or None,
                postal_code=str(row.get("postal_code") or "").strip() or None,
                website=str(row.get("website") or "").strip() or None,
            ).normalize()
            records.append(rec)
        if not records:
            raise ValueError("Enter at least one company name or email address")
        self._export.save_records_to_db(records, str(get_memory_db_path()))
        self._sync_local(get_memory_db_path())
        queued = 0
        if also_queue:
            queued = int(self.queue_add_records(records) or 0)
        self._log("INFO", f"Saved {len(records)} manually entered company/companies")
        return {"count": len(records), "queued": queued, "ids": [r.id or r.stable_id() for r in records]}

    def update_lead(self, payload: dict[str, Any]) -> dict[str, Any]:
        lead_id = str(payload.get("id") or "").strip()
        if not lead_id:
            raise ValueError("Missing lead id")
        records = self._load_db_records()
        target = next((r for r in records if (r.id or r.stable_id()) == lead_id), None)
        if not target:
            raise ValueError("Lead not found")
        for field in (
            "company_name", "job_title", "email", "phone",
            "contact_person", "address", "city", "postal_code", "website",
        ):
            if field in payload:
                setattr(target, field, str(payload[field] or "").strip() or None)
        target.normalize()
        new_id = target.stable_id()
        target.id = new_id
        if new_id != lead_id:
            self.delete_leads([lead_id])
        self._export.save_records_to_db([target], str(get_memory_db_path()))
        self._sync_local(get_memory_db_path())
        self._log("INFO", f"Updated lead {target.company_name or target.email or new_id}")
        out = target.to_dict()
        out["id"] = new_id
        return out

    def delete_leads(self, lead_ids: list[str]) -> int:
        clean_ids = [str(x).strip() for x in (lead_ids or []) if str(x).strip()]
        if not clean_ids:
            return 0
        db_path = get_memory_db_path()
        if not db_path.exists():
            return 0
        conn = sqlite3.connect(str(db_path), timeout=10.0)
        try:
            placeholders = ",".join("?" for _ in clean_ids)
            cur = conn.execute(f"DELETE FROM leads WHERE id IN ({placeholders})", clean_ids)
            conn.commit()
            deleted = cur.rowcount or 0
            if deleted:
                self._log("INFO", f"Deleted {deleted} lead(s) from database")
            return deleted
        finally:
            conn.close()
            if deleted:
                self._sync_local(db_path)

    def _persist_and_serialize(self, records: list[LeadRecord], limit: int = 1000) -> list[dict[str, Any]]:
        if not records:
            return []
        for r in records:
            r.normalize()
            r.id = r.stable_id()
        self._export.save_records_to_db(records, str(get_memory_db_path()))
        self._sync_local(get_memory_db_path())
        out: list[dict[str, Any]] = []
        for r in records[:limit]:
            d = r.to_dict()
            d["id"] = r.id
            out.append(d)
        self._web_cfg["last_search_results"] = out[:250]
        self._save_web_cfg()
        return out

    def _record_search(self, source: str, query: str, count: int, found_emails: int) -> None:
        hist = list(self._web_cfg.get("recent_searches") or [])
        hist.insert(0, {
            "source": source,
            "query": query,
            "count": count,
            "found_emails": found_emails,
            "ts": datetime.now().strftime("%H:%M"),
        })
        self._web_cfg["recent_searches"] = hist[:15]
        self._save_web_cfg()

    def search_jobsuche(
        self,
        job_title: str,
        city: str = "",
        offer_type: str = "Arbeit",
        max_results: int = 30,
        radius: int = 25,
        published_days: int = 0,
    ) -> dict[str, Any]:
        target_id = self._license_target_id()
        if not LicenseManager.can_extract(bound_id=target_id, cm=self._cm):
            raise ValueError(f"Daily free trial search quota reached ({MAX_FREE_TRIAL_SCRAPS}/day). Activate ZUGZWANG Pro in Settings.")
        trial_cap = None if self.is_license_active() else LicenseManager.get_trial_status(bound_id=target_id, cm=self._cm)["remaining"]
        req_limit = max(1, min(1000, int(max_results or 30)))
        if trial_cap is not None:
            req_limit = max(1, min(req_limit, trial_cap))
        cfg = SearchConfig(
            job_title=job_title.strip(),
            city=city.strip(),
            country="Germany",
            source_type=SourceType.JOBSUCHE,
            offer_type=offer_type,
            radius=max(5, min(200, int(radius or 25))),
            published_days=int(published_days) if int(published_days or 0) > 0 else None,
            max_results=req_limit,
        )
        client = JobsucheAPIClient()
        records = asyncio.run(client.fetch_records(cfg, include_details=True))
        target_id = self._license_target_id()
        for _ in records:
            LicenseManager.record_extraction(bound_id=target_id, cm=self._cm)
        leads = self._persist_and_serialize(records, limit=1000)
        found_mail = sum(1 for r in records if r.email)
        self._record_search("Jobsuche", f"{cfg.job_title} · {cfg.city}".strip(" ·"), len(records), found_mail)
        self._log("INFO", f"Jobsuche search returned {len(records)} listing(s) for '{cfg.job_title}'")
        return {"count": len(records), "leads": leads}

    def search_dasoertliche(
        self,
        keyword: str,
        city: str = "",
        max_results: int = 25,
        crawl_websites: bool = True,
    ) -> dict[str, Any]:
        kw = keyword.strip()
        ci = city.strip()
        if not kw:
            raise ValueError("Search keyword is required")
        target_id = self._license_target_id()
        if not LicenseManager.can_extract(bound_id=target_id, cm=self._cm):
            raise ValueError(f"Daily free trial search quota reached ({MAX_FREE_TRIAL_SCRAPS}/day). Activate ZUGZWANG Pro in Settings.")
        limit = max(1, min(200, int(max_results or 25)))
        if not self.is_license_active():
            limit = max(1, min(limit, LicenseManager.get_trial_status(bound_id=target_id, cm=self._cm)["remaining"]))
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        }

        async def _runner() -> list[LeadRecord]:
            async with httpx.AsyncClient(headers=headers, follow_redirects=True, verify=False, timeout=httpx.Timeout(6.5, connect=3.5)) as client:
                resp = await client.get(
                    "https://www.dasoertliche.de/Controller",
                    params={"form_name": "search_nat_ext", "kw": kw, "ci": ci},
                )
                resp.raise_for_status()
                soup = BeautifulSoup(resp.text, "html.parser")
                hits = soup.select(".hit")[:limit]
                sem = asyncio.Semaphore(16)
                site_cache: dict[str, asyncio.Task[dict[str, Any]]] = {}
                deadline = time.monotonic() + 22.0

                async def _parse_hit(hit) -> Optional[LeadRecord]:
                    link = hit.select_one(".hitlnk_name")
                    if not link:
                        return None
                    name = link.get_text(" ", strip=True)
                    detail_url = link.get("href") or link.get("data-href") or ""
                    cat_el = hit.select_one(".category")
                    category = cat_el.get_text(" ", strip=True) if cat_el else ""
                    addr_el = hit.select_one("address")
                    addr_lines = [ln.strip() for ln in (addr_el.get_text("\n", strip=True).splitlines() if addr_el else []) if ln.strip()]
                    street = addr_lines[0] if addr_lines else ""
                    plz = ""
                    hit_city = ci
                    if len(addr_lines) >= 2:
                        m = re.match(r"^(\d{5})\s+(.+)$", addr_lines[1])
                        if m:
                            plz = m.group(1)
                            hit_city = m.group(2).split(",")[0].strip()
                    phone_el = hit.select_one(".phoneblock span")
                    phone = re.sub(r"^Tel\.\s*", "", phone_el.get_text(" ", strip=True)).strip() if phone_el else ""

                    email = ""
                    website = ""
                    contact_person = ""

                    if detail_url:
                        async with sem:
                            try:
                                dr = await client.get(detail_url)
                                if dr.status_code == 200:
                                    ds = BeautifulSoup(dr.text, "html.parser")
                                    home_a = ds.select_one("a.det_home[href^=http]")
                                    if home_a:
                                        website = (home_a.get("href") or "").strip()
                                    else:
                                        for a in ds.select("a[href^=http]"):
                                            href = (a.get("href") or "").strip()
                                            if not any(b in href.lower() for b in ("dasoertliche.de", "tvg-verlag.de", "facebook.com", "instagram.com")):
                                                website = href
                                                break
                                    mails = deduplicate_emails(extract_emails_from_html(dr.text))
                                    if mails:
                                        email = max(mails, key=_role_score)
                                    cp = extract_contact_person_from_html(dr.text)
                                    if cp:
                                        contact_person = cp
                            except Exception:
                                pass

                    if not email and website and crawl_websites and time.monotonic() < deadline:
                        crawled = await self._crawl_cached(client, sem, website, site_cache)
                        if crawled["email"]:
                            email = crawled["email"]
                        if not contact_person and crawled["contact_person"]:
                            contact_person = crawled["contact_person"]

                    return LeadRecord(
                        source_type=SourceType.DAS_OERTLICHE,
                        source_url=detail_url or None,
                        search_query=f"{kw} · {ci}".strip(" ·"),
                        company_name=name or None,
                        category=category or None,
                        job_title=category or kw,
                        email=email or None,
                        phone=phone or None,
                        website=normalize_website(website) if website else None,
                        contact_person=contact_person or None,
                        address=street or None,
                        postal_code=plz or None,
                        city=hit_city or None,
                        country="Germany",
                    ).normalize()

                parsed = await asyncio.gather(*(_parse_hit(h) for h in hits))
                return [r for r in parsed if r is not None]

        records = asyncio.run(_runner())
        target_id = self._license_target_id()
        for _ in records:
            LicenseManager.record_extraction(bound_id=target_id, cm=self._cm)
        leads = self._persist_and_serialize(records, limit=100)
        found_mail = sum(1 for r in records if r.email)
        self._record_search("Das Örtliche", f"{kw} · {ci}".strip(" ·"), len(records), found_mail)
        self._log("INFO", f"Directory search found {len(records)} business(es) ({found_mail} with email)")
        return {"count": len(records), "found_emails": found_mail, "leads": leads}

    def _prepare_search_limit(
        self, keyword: str, max_results: int, default_max: int = 25, hard_cap: int = 200
    ) -> int:
        if not keyword.strip():
            raise ValueError("Search keyword is required")
        target_id = self._license_target_id()
        if not LicenseManager.can_extract(bound_id=target_id, cm=self._cm):
            raise ValueError(f"Daily free trial search quota reached ({MAX_FREE_TRIAL_SCRAPS}/day). Activate ZUGZWANG Pro in Settings.")
        limit = max(1, min(hard_cap, int(max_results or default_max)))
        if not self.is_license_active():
            limit = max(1, min(limit, LicenseManager.get_trial_status(bound_id=target_id, cm=self._cm)["remaining"]))
        return limit

    def _finalize_search(
        self, source_label: str, query_label: str, records: list[LeadRecord], persist_limit: int = 200
    ) -> dict[str, Any]:
        target_id = self._license_target_id()
        for _ in records:
            LicenseManager.record_extraction(bound_id=target_id, cm=self._cm)
        leads = self._persist_and_serialize(records, limit=persist_limit)
        found_mail = sum(1 for r in records if r.email)
        self._record_search(source_label, query_label, len(records), found_mail)
        self._log("INFO", f"{source_label} search found {len(records)} result(s) ({found_mail} with email)")
        return {"count": len(records), "found_emails": found_mail, "leads": leads}

    @staticmethod
    def _slugify_de(text: str) -> str:
        s = (text or "").strip().lower()
        s = s.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
        return re.sub(r"[^a-z0-9]+", "-", s).strip("-")

    @staticmethod
    def _looks_like_challenge(html: str) -> bool:
        low = (html or "")[:6000].lower()
        return any(
            sig in low
            for sig in ("cf-browser-verification", "g-recaptcha", "h-captcha", "turnstile/v0", "verify you are human")
        )

    @staticmethod
    def _parse_jsonld_jobposting(soup: BeautifulSoup) -> dict[str, str]:
        out: dict[str, str] = {}
        for sc in soup.find_all("script", type="application/ld+json"):
            try:
                raw = json.loads(sc.string or "{}")
            except Exception:
                continue
            nodes = raw.get("@graph", [raw]) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
            for node in nodes:
                if not isinstance(node, dict) or node.get("@type") != "JobPosting":
                    continue
                out["title"] = str(node.get("title") or node.get("name") or "").strip()
                org = node.get("hiringOrganization")
                if isinstance(org, dict):
                    out["company"] = str(org.get("name") or "").strip()
                    same_as = str(org.get("sameAs") or "").strip()
                    org_id = str(org.get("@id") or "").split("#")[0].strip()
                    out["company_url"] = same_as or org_id
                loc = node.get("jobLocation")
                if isinstance(loc, list) and loc:
                    loc = loc[0]
                addr = loc.get("address") if isinstance(loc, dict) else None
                if isinstance(addr, dict):
                    out["street"] = str(addr.get("streetAddress") or "").strip()
                    out["postal_code"] = str(addr.get("postalCode") or "").strip()
                    out["city"] = str(addr.get("addressLocality") or "").strip()
                break
            if out:
                break
        return out

    def search_ausbildung(
        self,
        keyword: str,
        city: str = "",
        radius: int = 25,
        max_results: int = 25,
        crawl_websites: bool = True,
    ) -> dict[str, Any]:
        """Search Ausbildung.de over HTTP + JSON-LD + website email crawling (no Playwright)."""
        kw = keyword.strip()
        ci = city.strip()
        limit = self._prepare_search_limit(kw, max_results, default_max=25, hard_cap=300)
        rad = max(5, min(200, int(radius or 25)))
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        }
        q_str = f"{kw}|{ci}" if ci else kw

        async def _runner() -> list[LeadRecord]:
            async with httpx.AsyncClient(headers=headers, follow_redirects=True, verify=False, timeout=httpx.Timeout(6.5, connect=3.5)) as client:
                page_sem = asyncio.Semaphore(8)

                async def _fetch_search_page(offset: int) -> list[str]:
                    async with page_sem:
                        try:
                            params: dict[str, Any] = {"search": q_str, "radius": rad}
                            if offset > 0:
                                params["from"] = offset
                            resp = await client.get("https://www.ausbildung.de/suche/", params=params)
                            if resp.status_code >= 400 or self._looks_like_challenge(resp.text):
                                return []
                            soup = BeautifulSoup(resp.text, "html.parser")
                            return [
                                urljoin("https://www.ausbildung.de", str(a.get("href") or ""))
                                for a in soup.select('a[href*="/stellen/"]')
                                if "/suche/" not in str(a.get("href") or "")
                            ]
                        except Exception:
                            return []

                offsets = list(range(0, limit, 20))
                page_lists = await asyncio.gather(*(_fetch_search_page(off) for off in offsets))
                detail_urls: list[str] = []
                seen_u: set[str] = set()
                for urls in page_lists:
                    for href in urls:
                        if href not in seen_u:
                            seen_u.add(href)
                            detail_urls.append(href)
                            if len(detail_urls) >= limit:
                                break
                    if len(detail_urls) >= limit:
                        break

                sem = asyncio.Semaphore(24)
                profile_cache: dict[str, asyncio.Task[str]] = {}
                site_cache: dict[str, asyncio.Task[dict[str, Any]]] = {}
                deadline = time.monotonic() + 22.0

                async def _fetch_profile_website(comp_url: str) -> str:
                    try:
                        async with sem:
                            cr = await client.get(comp_url)
                        if cr.status_code == 200:
                            cs = BeautifulSoup(cr.text, "html.parser")
                            for a in cs.select("a[href^='http']"):
                                href = str(a.get("href") or "").strip()
                                low = href.lower()
                                if not any(b in low for b in (
                                    "ausbildung.de", "meinpraktikum.de", "trainee.de",
                                    "youtube.", "instagram.", "facebook.", "linkedin.", "tiktok.", "xing.",
                                )):
                                    return href
                    except Exception:
                        pass
                    return ""

                async def _parse_one(url: str) -> Optional[LeadRecord]:
                    async with sem:
                        try:
                            dr = await client.get(url)
                            if dr.status_code >= 400 or self._looks_like_challenge(dr.text):
                                return None
                        except Exception:
                            return None
                    ds = BeautifulSoup(dr.text, "html.parser")
                    jp = self._parse_jsonld_jobposting(ds)
                    company = jp.get("company") or ""
                    if not company and ds.title and ds.title.string:
                        m_co = re.search(r"\sbei\s+(.+?)(?:\s+in\s+.+)?$", ds.title.string.strip())
                        if m_co:
                            company = m_co.group(1).strip()
                    if not company and ds.select_one("h2"):
                        company = ds.select_one("h2").get_text(" ", strip=True)
                    title = jp.get("title") or (ds.select_one("h1").get_text(" ", strip=True) if ds.select_one("h1") else kw)
                    email = ""
                    mail_el = ds.select_one("a#t-link-email-contact, a[href^='mailto:']")
                    if mail_el and mail_el.get("href"):
                        cand = str(mail_el["href"]).replace("mailto:", "").split("?")[0].strip()
                        if cand and "@" in cand and "ausbildung.de" not in cand.lower():
                            email = cand
                    if not email:
                        mails = [
                            m for m in deduplicate_emails(extract_emails_from_html(dr.text))
                            if not any(b in m.lower() for b in ("ausbildung.de", "sentry", "cookie"))
                        ]
                        if mails:
                            email = max(mails, key=_role_score)
                    phone = ""
                    tel_el = ds.select_one("a[href^='tel:']")
                    if tel_el:
                        phone = tel_el.get_text(" ", strip=True)
                    cp_el = ds.select_one(".job-posting-contact-person__name")
                    contact_person = cp_el.get_text(" ", strip=True) if cp_el else extract_contact_person_from_html(dr.text)

                    website = ""
                    comp_profile = jp.get("company_url") or ""
                    if comp_profile.startswith("http") and "ausbildung.de" not in comp_profile.lower():
                        website = comp_profile
                    elif not email and crawl_websites and comp_profile.startswith("https://www.ausbildung.de/unternehmen/") and time.monotonic() < deadline:
                        task = profile_cache.get(comp_profile)
                        if task is None:
                            task = asyncio.create_task(_fetch_profile_website(comp_profile))
                            profile_cache[comp_profile] = task
                        website = await task

                    if not email and website and crawl_websites and time.monotonic() < deadline:
                        crawled = await self._crawl_cached(client, sem, website, site_cache)
                        if crawled["email"]:
                            email = crawled["email"]
                        if not contact_person and crawled["contact_person"]:
                            contact_person = crawled["contact_person"]

                    if not company and not email:
                        return None
                    return LeadRecord(
                        source_type=SourceType.AUSBILDUNG_DE,
                        source_url=url,
                        search_query=f"{kw} · {ci}".strip(" ·"),
                        company_name=company or None,
                        job_title=title or kw,
                        email=email or None,
                        phone=phone or None,
                        website=normalize_website(website) if website else None,
                        contact_person=contact_person or None,
                        address=jp.get("street") or None,
                        postal_code=jp.get("postal_code") or None,
                        city=jp.get("city") or ci or None,
                        country="Germany",
                    ).normalize()

                parsed = await asyncio.gather(*(_parse_one(u) for u in detail_urls))
                return [r for r in parsed if r is not None]

        records = asyncio.run(_runner())
        return self._finalize_search("Ausbildung.de", f"{kw} · {ci}".strip(" ·"), records, persist_limit=max(200, len(records)))

    def search_azubiyo(
        self,
        keyword: str,
        city: str = "",
        max_results: int = 25,
        crawl_websites: bool = True,
    ) -> dict[str, Any]:
        """Search Azubiyo.de Ausbildung listings over HTTP + JSON-LD + website crawling."""
        kw = keyword.strip()
        ci = city.strip()
        limit = self._prepare_search_limit(kw, max_results, default_max=25, hard_cap=100)
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        }
        kw_slug = self._slugify_de(kw)
        ci_slug = self._slugify_de(re.sub(r"\s+(?:am\s+Main|a\.M\.|im\s+.*)$", "", ci, flags=re.IGNORECASE)) if ci else ""
        candidates = (
            [f"https://www.azubiyo.de/ausbildung/{ci_slug}/{kw_slug}/", f"https://www.azubiyo.de/stellenmarkt/?query={quote(kw)}&location={quote(ci)}"]
            if ci_slug
            else [f"https://www.azubiyo.de/ausbildung/{kw_slug}/", f"https://www.azubiyo.de/stellenmarkt/?query={quote(kw)}"]
        )

        async def _runner() -> list[LeadRecord]:
            async with httpx.AsyncClient(headers=headers, follow_redirects=True, verify=False, timeout=httpx.Timeout(6.5, connect=3.5)) as client:
                detail_urls: list[str] = []
                seen_u: set[str] = set()
                for base_url in candidates:
                    if detail_urls:
                        break
                    try:
                        resp = await client.get(base_url)
                        if resp.status_code >= 400 or self._looks_like_challenge(resp.text):
                            continue
                        soup = BeautifulSoup(resp.text, "html.parser")
                        for a in soup.select('a[href*="/stellenanzeigen/"]'):
                            href = urljoin("https://www.azubiyo.de", str(a.get("href") or "")).split("#")[0]
                            if href not in seen_u:
                                seen_u.add(href)
                                detail_urls.append(href)
                                if len(detail_urls) >= limit:
                                    break
                    except Exception:
                        continue

                sem = asyncio.Semaphore(20)
                site_cache: dict[str, asyncio.Task[dict[str, Any]]] = {}
                deadline = time.monotonic() + 22.0

                async def _parse_one(url: str) -> Optional[LeadRecord]:
                    async with sem:
                        try:
                            dr = await client.get(url)
                            if dr.status_code >= 400 or self._looks_like_challenge(dr.text):
                                return None
                        except Exception:
                            return None
                    ds = BeautifulSoup(dr.text, "html.parser")
                    jp = self._parse_jsonld_jobposting(ds)
                    company = jp.get("company") or ""
                    if not company and ds.title and ds.title.string:
                        m_co = re.search(r"\sbei\s+(.+?)(?:\s+in\s+.+)?$", ds.title.string.strip())
                        if m_co:
                            company = m_co.group(1).strip()
                    if not company and ds.select_one("h2"):
                        company = ds.select_one("h2").get_text(" ", strip=True)
                    title = jp.get("title") or (ds.select_one("h1").get_text(" ", strip=True) if ds.select_one("h1") else kw)
                    email = ""
                    mail_el = ds.select_one("a[href^='mailto:']")
                    if mail_el and mail_el.get("href"):
                        cand = str(mail_el["href"]).replace("mailto:", "").split("?")[0].strip()
                        if cand and "@" in cand and "azubiyo.de" not in cand.lower():
                            email = cand
                    if not email:
                        mails = [
                            m for m in deduplicate_emails(extract_emails_from_html(dr.text))
                            if not any(b in m.lower() for b in ("azubiyo.de", "funkeworks", "sentry", "consentmanager"))
                        ]
                        if mails:
                            email = max(mails, key=_role_score)
                    phone = ""
                    tel_el = ds.select_one("a[href^='tel:']")
                    if tel_el:
                        phone = tel_el.get_text(" ", strip=True)
                    contact_person = extract_contact_person_from_html(dr.text)

                    website = jp.get("company_url") or ""
                    if "azubiyo.de" in website.lower():
                        website = ""
                    if not website:
                        for a in ds.select("a[href^='http']"):
                            href = str(a.get("href") or "").strip()
                            low = href.lower()
                            if not any(b in low for b in (
                                "azubiyo.de", "funkeworks.de", "consentmanager", "facebook.", "instagram.",
                                "linkedin.", "youtube.", "tiktok.", "twitter.", "x.com", "schema.org", "google.", "apple.",
                            )):
                                website = href
                                break

                    if not email and website and crawl_websites and time.monotonic() < deadline:
                        crawled = await self._crawl_cached(client, sem, website, site_cache)
                        if crawled["email"]:
                            email = crawled["email"]
                        if not contact_person and crawled["contact_person"]:
                            contact_person = crawled["contact_person"]

                    if not company and not email:
                        return None
                    return LeadRecord(
                        source_type=SourceType.AZUBIYO,
                        source_url=url,
                        search_query=f"{kw} · {ci}".strip(" ·"),
                        company_name=company or None,
                        job_title=title or kw,
                        email=email or None,
                        phone=phone or None,
                        website=normalize_website(website) if website else None,
                        contact_person=contact_person or None,
                        address=jp.get("street") or None,
                        postal_code=jp.get("postal_code") or None,
                        city=jp.get("city") or ci or None,
                        country="Germany",
                    ).normalize()

                parsed = await asyncio.gather(*(_parse_one(u) for u in detail_urls))
                return [r for r in parsed if r is not None]

        records = asyncio.run(_runner())
        return self._finalize_search("Azubiyo", f"{kw} · {ci}".strip(" ·"), records, persist_limit=100)

    def search_aubiplus(
        self,
        keyword: str,
        city: str = "",
        radius: int = 25,
        max_results: int = 25,
        crawl_websites: bool = True,
    ) -> dict[str, Any]:
        """Search Aubi-Plus.de apprenticeships over HTTP + Nominatim geocoding."""
        kw = keyword.strip()
        ci = city.strip()
        limit = self._prepare_search_limit(kw, max_results, default_max=25, hard_cap=100)
        rad = max(5, min(200, int(radius or 25)))
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        }

        async def _runner() -> list[LeadRecord]:
            async with httpx.AsyncClient(headers=headers, follow_redirects=True, verify=False, timeout=httpx.Timeout(7.5, connect=3.5)) as client:
                lat_s, lon_s = "", ""
                if ci:
                    try:
                        geo = await client.get(
                            "https://nominatim.openstreetmap.org/search",
                            params={"q": f"{ci}, Germany", "format": "json", "limit": 1},
                        )
                        if geo.status_code == 200:
                            arr = geo.json()
                            if arr:
                                lat_s = f"{float(arr[0]['lat']):.4f}"
                                lon_s = f"{float(arr[0]['lon']):.4f}"
                    except Exception:
                        pass

                params_list: list[tuple[str, str]] = [
                    ("mSuggest", kw),
                    ("aSuggest", ci),
                    ("fGeo", str(rad if ci else 0)),
                    ("fLimit", str(min(max(limit, 20), 50))),
                ]
                if lat_s and lon_s:
                    params_list.extend([("aSuggestLat", lat_s), ("aSuggestLon", lon_s)])

                detail_urls: list[str] = []
                seen_u: set[str] = set()
                try:
                    resp = await client.get("https://www.aubi-plus.de/suchmaschine/suche/", params=params_list)
                    if resp.status_code < 400 and not self._looks_like_challenge(resp.text):
                        soup = BeautifulSoup(resp.text, "html.parser")
                        for a in soup.select('a[href*="/ausbildung/"], a[href*="/duales-studium/"]'):
                            href = urljoin("https://www.aubi-plus.de", str(a.get("href") or "")).split("#")[0]
                            if not re.search(r"-\d+/?$", href):
                                continue
                            if href not in seen_u:
                                seen_u.add(href)
                                detail_urls.append(href)
                                if len(detail_urls) >= limit:
                                    break
                except Exception:
                    pass

                sem = asyncio.Semaphore(16)
                site_cache: dict[str, asyncio.Task[dict[str, Any]]] = {}
                deadline = time.monotonic() + 22.0

                async def _parse_one(url: str) -> Optional[LeadRecord]:
                    async with sem:
                        try:
                            dr = await client.get(url)
                            if dr.status_code >= 400 or self._looks_like_challenge(dr.text):
                                return None
                        except Exception:
                            return None
                    ds = BeautifulSoup(dr.text, "html.parser")
                    jp = self._parse_jsonld_jobposting(ds)
                    company = jp.get("company") or ""
                    if not company and ds.title and ds.title.string:
                        m_co = re.search(r"\sbei\s+(.+?)(?:\s+in\s+.+)?$", ds.title.string.strip())
                        if m_co:
                            company = m_co.group(1).strip()
                    if not company and ds.select_one("h2"):
                        company = ds.select_one("h2").get_text(" ", strip=True)
                    title = jp.get("title") or (ds.select_one("h1").get_text(" ", strip=True) if ds.select_one("h1") else kw)
                    email = ""
                    mail_el = ds.select_one("a[href^='mailto:']")
                    if mail_el and mail_el.get("href"):
                        cand = str(mail_el["href"]).replace("mailto:", "").split("?")[0].strip()
                        if cand and "@" in cand and "aubi-plus.de" not in cand.lower():
                            email = cand
                    if not email:
                        mails = [
                            m for m in deduplicate_emails(extract_emails_from_html(dr.text))
                            if not any(b in m.lower() for b in ("aubi-plus.de", "sentry", "usercentrics"))
                        ]
                        if mails:
                            email = max(mails, key=_role_score)
                    tel_el = ds.select_one("a[href^='tel:']")
                    phone = tel_el.get_text(" ", strip=True) if tel_el else ""
                    contact_person = extract_contact_person_from_html(dr.text)
                    website = jp.get("company_url") or ""
                    if "aubi-plus.de" in website.lower():
                        website = ""
                    if not website:
                        for a in ds.select("a[href^='http']"):
                            href = str(a.get("href") or "").strip()
                            low = href.lower()
                            if not any(b in low for b in (
                                "aubi-plus.de", "facebook.", "instagram.", "linkedin.", "youtube.",
                                "tiktok.", "twitter.", "x.com", "schema.org", "google.", "apple.", "spotify.",
                            )):
                                website = href
                                break
                    if not email and website and crawl_websites and time.monotonic() < deadline:
                        crawled = await self._crawl_cached(client, sem, website, site_cache)
                        if crawled["email"]:
                            email = crawled["email"]
                        if not contact_person and crawled["contact_person"]:
                            contact_person = crawled["contact_person"]
                    if not company and not email:
                        return None
                    return LeadRecord(
                        source_type=SourceType.AUBIPLUS_DE,
                        source_url=url,
                        search_query=f"{kw} · {ci}".strip(" ·"),
                        company_name=company or None,
                        job_title=title or kw,
                        email=email or None,
                        phone=phone or None,
                        website=normalize_website(website) if website else None,
                        contact_person=contact_person or None,
                        address=jp.get("street") or None,
                        postal_code=jp.get("postal_code") or None,
                        city=jp.get("city") or ci or None,
                        country="Germany",
                    ).normalize()

                parsed = await asyncio.gather(*(_parse_one(u) for u in detail_urls))
                return [r for r in parsed if r is not None]

        tid, _cancel = self._start_task("search", f"Aubi-Plus: {kw}")
        try:
            records = asyncio.run(_runner())
            return self._finalize_search("Aubi-Plus", f"{kw} · {ci}".strip(" ·"), records, persist_limit=100)
        finally:
            self._finish_task(tid)

    def _start_task(self, kind: str, label: str) -> tuple[str, threading.Event]:
        tid = f"{kind}-{uuid.uuid4().hex[:8]}"
        cancel = threading.Event()
        with self._lock:
            self._active_tasks[tid] = {
                "id": tid,
                "kind": kind,
                "label": label,
                "started_at": datetime.now().strftime("%H:%M:%S"),
            }
            self._task_cancel_events[tid] = cancel
        return tid, cancel

    def _finish_task(self, tid: str) -> None:
        with self._lock:
            self._active_tasks.pop(tid, None)
            self._task_cancel_events.pop(tid, None)

    def list_active_tasks(self) -> list[dict[str, Any]]:
        with self._lock:
            tasks = list(self._active_tasks.values())
            if self._broadcast_running:
                tasks.insert(0, {
                    "id": "broadcast",
                    "kind": "broadcast",
                    "label": (
                        f"Auto-pause ({max(1, int((self._pause_until_ts - time.time()) // 60))}m left)"
                        if self._pause_until_ts > time.time()
                        else f"Broadcast ({self._progress_done}/{self._progress_total})"
                    ),
                    "started_at": "live",
                })
            sched = self._web_cfg.get("scheduled_broadcast")
            if isinstance(sched, dict) and sched.get("run_at_ts"):
                tasks.append({
                    "id": "scheduled_broadcast",
                    "kind": "schedule",
                    "label": f"Scheduled Send ({sched.get('run_at_iso', '')})",
                    "started_at": sched.get("run_at_iso", ""),
                })
            return tasks

    def cancel_task(self, task_id: str) -> bool:
        tid = (task_id or "").strip()
        if tid == "broadcast":
            self.stop_broadcast()
            return True
        if tid == "scheduled_broadcast":
            self.cancel_scheduled_broadcast()
            return True
        with self._lock:
            ev = self._task_cancel_events.get(tid)
            if ev is not None:
                ev.set()
                self._active_tasks.pop(tid, None)
                return True
        return False

    def search_multi(
        self,
        sources: list[str],
        keyword: str,
        city: str = "",
        offer_type: str = "Arbeit",
        radius: int = 25,
        max_results: int = 25,
        crawl_websites: bool = True,
        domain_hint: str = "",
    ) -> dict[str, Any]:
        """Run selected search engines in sequence, merge, and prioritize optional domain hint."""
        kw = keyword.strip()
        ci = city.strip()
        if not kw:
            raise ValueError("Search keyword is required")
        valid = [s for s in sources if s in ("jobsuche", "ausbildung", "aubiplus", "azubiyo", "dasoertliche", "maps")]
        if not valid:
            raise ValueError("Select at least one search source.")
        per_limit = max(5, min(200, int(max_results or 25)))
        tid, cancel_ev = self._start_task("search", f"Multi-search ({len(valid)}): {kw}")
        combined: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        hint_tokens = [t.strip().lower() for t in re.split(r"[\s,;]+", domain_hint or "") if t.strip()]
        try:
            for src in valid:
                if cancel_ev.is_set():
                    break
                try:
                    if src == "jobsuche":
                        r = self.search_jobsuche(kw, ci, offer_type, per_limit, radius)
                    elif src == "ausbildung":
                        r = self.search_ausbildung(kw, ci, radius, per_limit, crawl_websites)
                    elif src == "aubiplus":
                        r = self.search_aubiplus(kw, ci, radius, per_limit, crawl_websites)
                    elif src == "azubiyo":
                        r = self.search_azubiyo(kw, ci, per_limit, crawl_websites)
                    elif src == "dasoertliche":
                        r = self.search_dasoertliche(kw, ci, per_limit, crawl_websites)
                    else:
                        r = self.search_maps(kw, ci, per_limit, crawl_websites)
                    for item in r.get("leads") or []:
                        lid = str(item.get("id") or "")
                        if lid and lid in seen_ids:
                            continue
                        if lid:
                            seen_ids.add(lid)
                        combined.append(item)
                except Exception as exc:
                    self._log("WARNING", f"Source {src} error: {exc}")
            if hint_tokens:
                def _hint_score(it: dict[str, Any]) -> tuple[int, int]:
                    blob = f"{it.get('email', '')} {it.get('website', '')} {it.get('company_name', '')}".lower()
                    hit = 1 if any(h in blob for h in hint_tokens) else 0
                    has_mail = 1 if it.get("email") else 0
                    return (hit, has_mail)
                combined.sort(key=_hint_score, reverse=True)
            with self._lock:
                self._web_cfg["last_search_results"] = combined[:250]
                self._save_web_cfg()
            found_emails = sum(1 for it in combined if it.get("email"))
            return {"count": len(combined), "found_emails": found_emails, "leads": combined}
        finally:
            self._finish_task(tid)

    def search_maps(
        self,
        keyword: str,
        city: str = "",
        max_results: int = 25,
        crawl_websites: bool = True,
    ) -> dict[str, Any]:
        """Search OpenStreetMap Nominatim + Gelbe Seiten directory without Playwright or CAPTCHAs."""
        kw = keyword.strip()
        ci = city.strip()
        limit = self._prepare_search_limit(kw, max_results, default_max=25, hard_cap=100)
        headers = {
            "User-Agent": "ZugzwangWeb/1.5 (business-directory-lookup)",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        }

        async def _runner() -> list[LeadRecord]:
            items: list[dict[str, str]] = []
            seen_keys: set[str] = set()
            async with httpx.AsyncClient(headers=headers, follow_redirects=True, verify=False, timeout=httpx.Timeout(6.5, connect=3.5)) as client:
                # 1. Gelbe Seiten (Germany local businesses)
                try:
                    gs_kw = quote(kw.lower())
                    gs_ci = quote(ci.lower()) if ci else "bundesweit"
                    gs_resp = await client.get(f"https://www.gelbeseiten.de/suche/{gs_kw}/{gs_ci}")
                    if gs_resp.status_code == 200 and not self._looks_like_challenge(gs_resp.text):
                        gs_soup = BeautifulSoup(gs_resp.text, "html.parser")
                        for art in gs_soup.select("article.mod-Treffer")[:limit]:
                            link = art.select_one("a[href*='/gsbiz/']")
                            name_el = art.select_one("h2")
                            name = (name_el.get_text(" ", strip=True) if name_el else (link.get_text(" ", strip=True) if link else "")).strip()
                            if not name:
                                continue
                            detail_url = urljoin("https://www.gelbeseiten.de", str(link.get("href") or "")) if link else ""
                            tel_el = art.select_one("a[href^='tel:'], [data-wipe-name='Telefon']")
                            phone = re.sub(r"^Tel\.?\s*", "", tel_el.get_text(" ", strip=True)).strip() if tel_el else ""
                            addr_el = art.select_one("address, .mod-AdresseKompakt")
                            addr = addr_el.get_text(" ", strip=True) if addr_el else ""
                            key = name.lower()
                            if key not in seen_keys:
                                seen_keys.add(key)
                                items.append({
                                    "name": name,
                                    "detail_url": detail_url,
                                    "phone": phone,
                                    "address": addr,
                                    "city": ci,
                                    "postal_code": "",
                                    "website": "",
                                    "email": "",
                                })
                except Exception:
                    pass

                # 2. OpenStreetMap Nominatim (POIs with address, phone & website worldwide)
                if len(items) < limit:
                    try:
                        q_parts = [kw] + ([ci] if ci else [])
                        nom_resp = await client.get(
                            "https://nominatim.openstreetmap.org/search",
                            params={
                                "q": " ".join(q_parts),
                                "format": "jsonv2",
                                "addressdetails": 1,
                                "extratags": 1,
                                "limit": min(40, limit),
                            },
                        )
                        if nom_resp.status_code == 200:
                            for poi in nom_resp.json():
                                name = str(poi.get("name") or "").strip()
                                if not name:
                                    continue
                                extra = poi.get("extratags") or {}
                                addr_d = poi.get("address") or {}
                                street = " ".join(x for x in (addr_d.get("road"), addr_d.get("house_number")) if x).strip()
                                poi_city = str(addr_d.get("city") or addr_d.get("town") or addr_d.get("village") or ci).strip()
                                plz = str(addr_d.get("postcode") or "").strip()
                                website = str(extra.get("website") or extra.get("contact:website") or extra.get("url") or "").strip()
                                phone = str(extra.get("phone") or extra.get("contact:phone") or "").strip()
                                email = str(extra.get("email") or extra.get("contact:email") or "").strip()
                                key = name.lower()
                                if key not in seen_keys:
                                    seen_keys.add(key)
                                    items.append({
                                        "name": name,
                                        "detail_url": f"https://www.openstreetmap.org/{poi.get('osm_type', 'node')}/{poi.get('osm_id', '')}",
                                        "phone": phone,
                                        "address": street or str(poi.get("display_name") or "").split(",")[0].strip(),
                                        "city": poi_city,
                                        "postal_code": plz,
                                        "website": website,
                                        "email": email,
                                    })
                                if len(items) >= limit:
                                    break
                    except Exception:
                        pass

                sem = asyncio.Semaphore(20)
                site_cache: dict[str, asyncio.Task[dict[str, Any]]] = {}
                deadline = time.monotonic() + 22.0

                async def _enrich_item(it: dict[str, str]) -> LeadRecord:
                    email = it["email"]
                    website = it["website"]
                    phone = it["phone"]
                    contact_person = ""
                    detail = it["detail_url"]

                    if "gelbeseiten.de/gsbiz/" in detail and (not website or not email):
                        async with sem:
                            try:
                                dr = await client.get(detail)
                                if dr.status_code == 200:
                                    ds = BeautifulSoup(dr.text, "html.parser")
                                    for a in ds.select("a[href^='mailto:']"):
                                        cand = str(a.get("href") or "").replace("mailto:", "").split("?")[0].strip()
                                        if cand and "@" in cand and "gelbeseiten" not in cand.lower():
                                            email = cand
                                            break
                                    for a in ds.select("a[href^='http']"):
                                        href = str(a.get("href") or "").strip()
                                        if not any(b in href.lower() for b in ("gelbeseiten.de", "golocal.de", "facebook.", "instagram.", "twitter.", "linkedin.")):
                                            website = href
                                            break
                                    if not phone:
                                        tel = ds.select_one("a[href^='tel:']")
                                        if tel:
                                            phone = tel.get_text(" ", strip=True)
                                    cp = extract_contact_person_from_html(dr.text)
                                    if cp:
                                        contact_person = cp
                            except Exception:
                                pass

                    if not email and website and crawl_websites and time.monotonic() < deadline:
                        crawled = await self._crawl_cached(client, sem, website, site_cache)
                        if crawled["email"]:
                            email = crawled["email"]
                        if not contact_person and crawled["contact_person"]:
                            contact_person = crawled["contact_person"]

                    return LeadRecord(
                        source_type=SourceType.GOOGLE_MAPS,
                        source_url=detail or None,
                        search_query=f"{kw} · {ci}".strip(" ·"),
                        company_name=it["name"],
                        job_title=kw,
                        email=email or None,
                        phone=phone or None,
                        website=normalize_website(website) if website else None,
                        contact_person=contact_person or None,
                        address=it["address"] or None,
                        postal_code=it["postal_code"] or None,
                        city=it["city"] or ci or None,
                        country="Germany",
                    ).normalize()

                return list(await asyncio.gather(*(_enrich_item(it) for it in items[:limit])))

        records = asyncio.run(_runner())
        return self._finalize_search("Maps", f"{kw} · {ci}".strip(" ·"), records, persist_limit=100)

    async def _crawl_cached(
        self,
        client: httpx.AsyncClient,
        sem: asyncio.Semaphore,
        raw_url: str,
        cache: dict[str, asyncio.Task[dict[str, Any]]],
    ) -> dict[str, Any]:
        """Deduplicate in-flight company website crawls per domain within a search."""
        norm = normalize_website(raw_url)
        key = urlparse(norm).netloc.lower() if norm else raw_url.strip().lower()
        task = cache.get(key)
        if task is None:
            task = asyncio.create_task(self._crawl_single_site(client, sem, raw_url, fast_mode=True))
            cache[key] = task
        return await task

    async def _crawl_single_site(
        self,
        client: httpx.AsyncClient,
        sem: asyncio.Semaphore,
        raw_url: str,
        fast_mode: bool = False,
    ) -> dict[str, Any]:
        norm = normalize_website(raw_url)
        if not norm:
            return {"url": raw_url, "email": "", "contact_person": "", "company_name": ""}
        parsed_u = urlparse(norm)
        host = parsed_u.netloc.lower()
        blacklist = [
            b.strip().lower()
            for b in re.split(r"[\s,;]+", self._web_cfg.get("domain_blacklist", ""))
            if b.strip()
        ]
        if any(b in host for b in blacklist):
            return {"url": norm, "email": "", "contact_person": "", "company_name": ""}
        root_base = f"{parsed_u.scheme}://{parsed_u.netloc}" if parsed_u.scheme and parsed_u.netloc else norm.rstrip("/")
        raw_paths = [
            p.strip().lstrip("/")
            for p in re.split(r"[\s,;]+", self._web_cfg.get("discovery_paths", "impressum, kontakt, contact, karriere, jobs"))
            if p.strip()
        ]
        candidate_paths = [""] + [f"/{p}" for p in raw_paths[:(2 if fast_mode else 10)]]
        found_emails: list[str] = []
        contact_person = ""
        title_guess = ""

        async with sem:
            for path in candidate_paths:
                target_url = f"{root_base}{path}" if path else norm
                try:
                    resp = await client.get(target_url)
                    if resp.status_code >= 400 or "text/html" not in (resp.headers.get("content-type") or "text/html"):
                        continue
                    html = resp.text
                    if not title_guess:
                        soup = BeautifulSoup(html, "html.parser")
                        if soup.title and soup.title.string:
                            raw_t = soup.title.string.strip()
                            title_guess = re.split(r"\s*[|\-–—]\s*", raw_t)[0][:80].strip()
                    emails = deduplicate_emails(extract_emails_from_html(html))
                    if emails:
                        found_emails.extend(emails)
                    if not contact_person:
                        cp = extract_contact_person_from_html(html)
                        if cp:
                            contact_person = cp
                    if found_emails and (fast_mode or path in ("/impressum", "/kontakt") or len(found_emails) >= 2):
                        break
                except Exception:
                    continue

        unique = deduplicate_emails(found_emails)
        chosen = max(unique, key=_role_score) if unique else ""
        return {
            "url": norm,
            "email": chosen,
            "contact_person": contact_person,
            "company_name": title_guess,
        }

    def crawl_websites(self, urls_text: str, also_queue: bool = False) -> dict[str, Any]:
        target_id = self._license_target_id()
        if not LicenseManager.can_extract(bound_id=target_id, cm=self._cm):
            raise ValueError(f"Daily free trial crawler quota reached ({MAX_FREE_TRIAL_SCRAPS}/day). Activate ZUGZWANG Pro in Settings.")
        tokens = [t.strip() for t in re.split(r"[\s,;]+", urls_text or "") if t.strip()]
        seen_urls: list[str] = []
        for t in tokens:
            nu = normalize_website(t)
            if nu and nu not in seen_urls:
                seen_urls.append(nu)
        max_urls = 30 if self.is_license_active() else max(1, min(30, LicenseManager.get_trial_status(bound_id=target_id, cm=self._cm)["remaining"]))
        seen_urls = seen_urls[:max_urls]
        if not seen_urls:
            return {"count": 0, "found_emails": 0, "queued": 0, "leads": []}

        async def _runner():
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            }
            sem = asyncio.Semaphore(6)
            async with httpx.AsyncClient(
                headers=headers, follow_redirects=True, verify=False, timeout=10.0
            ) as client:
                return await asyncio.gather(*(self._crawl_single_site(client, sem, u) for u in seen_urls))

        results = asyncio.run(_runner())
        records: list[LeadRecord] = []
        for res in results:
            if not res["email"] and not res["company_name"]:
                continue
            from urllib.parse import urlparse
            host = urlparse(res["url"]).netloc.lstrip("www.")
            rec = LeadRecord(
                source_type=SourceType.MANUAL,
                company_name=res["company_name"] or host,
                email=res["email"] or None,
                contact_person=res["contact_person"] or None,
                website=res["url"],
            ).normalize()
            records.append(rec)

        target_id = self._license_target_id()
        for _ in records:
            LicenseManager.record_extraction(bound_id=target_id, cm=self._cm)
        leads = self._persist_and_serialize(records, limit=100)
        queued = self.queue_add_records(records) if (also_queue and records) else 0
        found_cnt = sum(1 for r in records if r.email)
        self._record_search("Crawler", f"{len(seen_urls)} site(s)", len(records), found_cnt)
        self._log("INFO", f"Crawled {len(seen_urls)} site(s): extracted {found_cnt} contact email(s)")
        return {
            "count": len(records),
            "found_emails": found_cnt,
            "queued": queued,
            "leads": leads,
        }

    def enrich_missing_lead_emails(self, lead_ids: list[str] | None = None) -> dict[str, int]:
        records = self._load_db_records()
        wanted = set(lead_ids or [])
        targets = [
            r for r in records
            if (not wanted or (r.id or r.stable_id()) in wanted)
            and r.website and not r.email
        ][:25]
        if not targets:
            return {"checked": 0, "enriched": 0}

        async def _runner():
            headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
            sem = asyncio.Semaphore(6)
            async with httpx.AsyncClient(
                headers=headers, follow_redirects=True, verify=False, timeout=10.0
            ) as client:
                return await asyncio.gather(*(self._crawl_single_site(client, sem, r.website or "") for r in targets))

        results = asyncio.run(_runner())
        updated: list[LeadRecord] = []
        for rec, res in zip(targets, results):
            if res["email"]:
                rec.email = res["email"]
                if not rec.contact_person and res["contact_person"]:
                    rec.contact_person = res["contact_person"]
                updated.append(rec)
        if updated:
            self._export.save_records_to_db(updated, str(get_memory_db_path()))
            self._sync_local(get_memory_db_path())
            self._log("SUCCESS", f"Enriched {len(updated)}/{len(targets)} lead(s) with website emails")
        return {"checked": len(targets), "enriched": len(updated)}

    def get_dashboard_stats(self) -> dict[str, Any]:
        records = self._load_db_records()
        sources: dict[str, int] = {}
        with_email = 0
        with_phone = 0
        with_site = 0
        for r in records:
            src = r.source_type.value if hasattr(r.source_type, "value") else str(r.source_type)
            sources[src] = sources.get(src, 0) + 1
            if r.email:
                with_email += 1
            if r.phone:
                with_phone += 1
            if r.website:
                with_site += 1
        accounts = get_sender_accounts()
        active_accs = [a for a in accounts if getattr(a, "is_enabled", True)]
        daily_cap = sum(int(a.daily_limit or 0) for a in active_accs)
        sent_today = sum(int(a.sent_today or 0) for a in active_accs)
        sync_diag = get_cloud_sync().diagnostic_status()
        return {
            "total_leads": len(records),
            "with_email": with_email,
            "with_phone": with_phone,
            "with_website": with_site,
            "sources": sources,
            "queue_pending": sum(1 for q in self._queue if q.status == "pending"),
            "queue_sent": sum(1 for q in self._queue if q.status == "sent"),
            "queue_failed": sum(1 for q in self._queue if q.status == "failed"),
            "history_total": len(self._history),
            "recent_history": list(reversed(self._history[-6:])),
            "pool_active": len(active_accs),
            "pool_daily_limit": daily_cap,
            "pool_sent_today": sent_today,
            "recent_searches": list(self._web_cfg.get("recent_searches") or []),
            "recent_logs": list(self._logs)[-12:],
            "auth_enabled": self.is_pin_required(),
            "security": self.get_security_status(),
            "cloud_sync": sync_diag["mode"],
            "sync_ok": sync_diag["ok"],
            "sync_error": sync_diag["error"],
            "sync_bucket": sync_diag["bucket"],
            "restored_files": sync_diag["restored_files"],
            "uploaded_files": sync_diag["uploaded_files"],
            "data_dir": str(get_app_data_dir()),
        }

    def clear_all_leads(self) -> int:
        db_path = get_memory_db_path()
        if not db_path.exists():
            return 0
        conn = sqlite3.connect(str(db_path), timeout=10.0)
        try:
            cur = conn.execute("DELETE FROM leads")
            conn.commit()
            cnt = cur.rowcount or 0
            self._log("INFO", f"Cleared {cnt} lead(s) from database")
            return cnt
        finally:
            conn.close()
            self._sync_local(db_path)

    def export_backup_json(self) -> bytes:
        with self._lock:
            settings_snap = dict(self.get_state()["settings"])
            settings_snap["email_smtp_pass"] = self._decrypted_smtp_pass()
            settings_snap["resend_api_key"] = self._decrypted_resend_key()
            settings_snap["brevo_api_key"] = self._decrypted_brevo_key()
            payload = {
                "app": "ZUGZWANG_WEB",
                "version": APP_VERSION,
                "exported_at": datetime.now().isoformat(),
                "settings": settings_snap,
                "queue": [asdict(q) for q in self._queue],
                "history": list(self._history),
                "leads": [r.to_dict() for r in self._load_db_records()],
            }
            return json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")

    def restore_backup_json(self, payload: dict[str, Any]) -> dict[str, int]:
        if not isinstance(payload, dict):
            raise ValueError("Invalid backup JSON")
        if isinstance(payload.get("settings"), dict):
            self.save_settings(payload["settings"])
        restored_leads = 0
        if isinstance(payload.get("leads"), list) and payload["leads"]:
            recs = [LeadRecord.from_dict(d).normalize() for d in payload["leads"] if isinstance(d, dict)]
            if recs:
                restored_leads = self._export.save_records_to_db(recs, str(get_memory_db_path()))
                self._sync_local(get_memory_db_path())
        restored_queue = 0
        if isinstance(payload.get("queue"), list):
            with self._lock:
                self._queue = [
                    QueueRecipient(**{
                        k: row.get(k, getattr(QueueRecipient, k, ""))
                        for k in QueueRecipient.__dataclass_fields__
                        if k in row or k == "email"
                    })
                    for row in payload["queue"]
                    if isinstance(row, dict) and row.get("email")
                ]
                self._save_queue()
                restored_queue = len(self._queue)
        if isinstance(payload.get("history"), list):
            with self._lock:
                self._history = [h for h in payload["history"] if isinstance(h, dict) and h.get("email")][-500:]
                self._save_history()
        self._log("SUCCESS", f"Restored backup ({restored_leads} leads, {restored_queue} queued)")
        return {"leads": restored_leads, "queue": restored_queue}

    # ── Queue Management ──────────────────────────────────────────────────────

    def _record_to_queue_item(self, r: LeadRecord) -> Optional[QueueRecipient]:
        if not r.email:
            return None
        return QueueRecipient(
            email=r.email.strip(),
            company_name=r.company_name or "",
            contact_person=r.contact_person or "",
            job_title=r.job_title or r.category or "",
            address=r.address or "",
            city=r.city or "",
            postal_code=r.postal_code or "",
            website=r.website or "",
            lead_id=r.id or r.stable_id(),
            status="pending",
        )

    def queue_add_records(self, records: list[LeadRecord]) -> int:
        with self._lock:
            existing = {q.email.lower() for q in self._queue}
            added = 0
            for r in records:
                item = self._record_to_queue_item(r)
                if item and item.email.lower() not in existing:
                    existing.add(item.email.lower())
                    self._queue.append(item)
                    added += 1
            self._save_queue()
            if added:
                self._log("INFO", f"Added {added} recipient(s) to broadcast queue")
            return added

    def queue_add_text(self, text: str) -> int:
        emails = deduplicate_emails(extract_emails_from_text(text or ""))
        if not emails:
            # Also support manual single email lines if relaxed
            for token in re.split(r"[\s,;]+", text or ""):
                token = token.strip()
                if "@" in token and "." in token.split("@", 1)[-1]:
                    emails.append(token)
        with self._lock:
            existing = {q.email.lower() for q in self._queue}
            added = 0
            for em in emails:
                if em.lower() not in existing:
                    existing.add(em.lower())
                    self._queue.append(QueueRecipient(email=em))
                    added += 1
            self._save_queue()
            if added:
                self._log("INFO", f"Queued {added} email address(es)")
            return added

    def queue_add_lead_ids(self, ids: list[str]) -> int:
        wanted = set(ids)
        records = self._load_db_records()
        matched = [r for r in records if (r.id or r.stable_id()) in wanted]
        seen_ids = {r.id or r.stable_id() for r in matched}
        missing = wanted - seen_ids
        if missing:
            for item in self._web_cfg.get("last_search_results") or []:
                if not isinstance(item, dict):
                    continue
                sid = str(item.get("id") or "")
                if sid in missing and item.get("email"):
                    matched.append(LeadRecord(
                        id=sid,
                        source_type=SourceType.JOBSUCHE,
                        company_name=item.get("company_name") or None,
                        job_title=item.get("job_title") or None,
                        email=item.get("email") or None,
                        contact_person=item.get("contact_person") or None,
                        address=item.get("address") or None,
                        city=item.get("city") or None,
                        postal_code=item.get("postal_code") or None,
                        website=item.get("website") or None,
                    ))
        return self.queue_add_records(matched)

    def update_queue_item(self, email: str, fields: dict[str, Any]) -> list[dict[str, Any]]:
        target = email.strip().lower()
        with self._lock:
            for q in self._queue:
                if q.email.lower() == target:
                    for k in ("company_name", "contact_person", "job_title", "city", "address", "postal_code"):
                        if k in fields and fields[k] is not None:
                            setattr(q, k, str(fields[k]).strip())
                    break
            self._save_queue()
            return self._serialize_queue()

    def queue_remove(self, email: str) -> list[dict[str, Any]]:
        target = email.strip().lower()
        with self._lock:
            self._queue = [q for q in self._queue if q.email.lower() != target]
            self._save_queue()
            return self._serialize_queue()

    def queue_clear(self) -> list[dict[str, Any]]:
        with self._lock:
            self._queue.clear()
            self._save_queue()
            self._log("INFO", "Cleared broadcast queue")
            return []

    def queue_purge_sent(self) -> list[dict[str, Any]]:
        with self._lock:
            before = len(self._queue)
            self._queue = [q for q in self._queue if q.status != "sent"]
            self._save_queue()
            removed = before - len(self._queue)
            if removed:
                self._log("INFO", f"Purged {removed} sent recipient(s)")
            return self._serialize_queue()

    def queue_retry_failed(self) -> list[dict[str, Any]]:
        with self._lock:
            retried = 0
            for q in self._queue:
                if q.status == "failed":
                    q.status = "pending"
                    q.error = ""
                    retried += 1
            self._save_queue()
            if retried:
                self._log("INFO", f"Reset {retried} failed recipient(s) back to pending")
            return self._serialize_queue()

    def queue_requeue_email(self, email: str) -> list[dict[str, Any]]:
        target = email.strip().lower()
        with self._lock:
            for q in self._queue:
                if q.email.lower() == target:
                    q.status = "pending"
                    q.error = ""
                    break
            self._save_queue()
            return self._serialize_queue()

    def queue_deduplicate(self) -> dict[str, Any]:
        with self._lock:
            before = len(self._queue)
            invalid_removed = 0
            exact_removed = 0
            domain_removed = 0

            seen_exact: set[str] = set()
            valid_pass: list[QueueRecipient] = []
            for q in self._queue:
                em = q.email.strip()
                if not _is_valid_email(em):
                    invalid_removed += 1
                    continue
                low = em.lower()
                if low in seen_exact:
                    exact_removed += 1
                    continue
                seen_exact.add(low)
                valid_pass.append(q)

            # Corporate domain dedup preserving best contact role
            by_domain: dict[str, QueueRecipient] = {}
            final_list: list[QueueRecipient] = []
            for q in valid_pass:
                domain = q.email.split("@", 1)[1].lower()
                if domain in _PUBLIC_WEBMAIL_DOMAINS:
                    final_list.append(q)
                    continue
                if domain not in by_domain:
                    by_domain[domain] = q
                    final_list.append(q)
                else:
                    domain_removed += 1
                    cur = by_domain[domain]
                    if _role_score(q.email) > _role_score(cur.email):
                        idx = final_list.index(cur)
                        final_list[idx] = q
                        by_domain[domain] = q

            self._queue = final_list
            self._save_queue()
            summary = {
                "before": before,
                "after": len(final_list),
                "invalid_removed": invalid_removed,
                "exact_removed": exact_removed,
                "domain_removed": domain_removed,
            }
            self._log(
                "INFO",
                f"Queue cleaned: {before} → {len(final_list)} "
                f"({invalid_removed} invalid, {exact_removed} duplicates, {domain_removed} same-domain)",
            )
            return summary

    # ── Placeholders & PDF Generation ─────────────────────────────────────────

    def _substitute_placeholders(self, template: str, rec: QueueRecipient) -> str:
        firma = rec.company_name or ""
        ort = rec.city or ""
        plz = rec.postal_code or ""
        street = clean_street_address(rec.address, plz, ort) if rec.address else ""
        beruf = rec.job_title or self._web_cfg.get("sender_beruf", "Pflegefachkraft (m/w/d)")
        anrede = _format_salutation(rec.contact_person)
        empf = f"z. Hd. {rec.contact_person}" if rec.contact_person else "Personalabteilung"

        sender_name = self._web_cfg.get("sender_name", "") or config_manager.settings.email_from_name or ""
        sender_email = self._web_cfg.get("sender_email", "") or config_manager.settings.email_smtp_user or ""
        sender_phone = self._web_cfg.get("sender_phone", "")
        sender_addr = self._web_cfg.get("sender_address", "")
        sender_city = self._web_cfg.get("sender_city", "")

        replacements = {
            "{{FIRMA}}": firma or "Ihr Unternehmen",
            "{{ANSPRECHPARTNER}}": rec.contact_person or "Personalabteilung",
            "{{ANREDE}}": anrede,
            "{{EMPFAENGER_ZEILE}}": empf,
            "{{ADRESSE}}": street or rec.address or "",
            "{{ORT}}": ort,
            "{{STADT}}": ort,
            "{{PLZ}}": plz,
            "{{BERUF}}": beruf,
            "{{DATUM}}": _german_today(),
            "{{DATE}}": _german_today(),
            "{{SENDER_NAME}}": sender_name,
            "{{SENDER_EMAIL}}": sender_email,
            "{{SENDER_PHONE}}": sender_phone,
            "{{SENDER_ADDRESS}}": sender_addr,
            "{{SENDER_CITY}}": sender_city,
            "{{EINRICHTUNGS_SATZ}}": f"Auf {firma} bin ich mit großem Interesse aufmerksam geworden." if firma else "",
        }
        out = template or ""
        for k, v in replacements.items():
            out = out.replace(k, v)
        # Clean stray separators & whitespace left by empty optional fields
        out = re.sub(r"(?m)^[ \t]*\|[ \t]*$", "", out)
        out = re.sub(r"(?m)^[ \t]*,[ \t]+", "", out)
        out = re.sub(r"[ \t]+\|[ \t]*$", "", out, flags=re.MULTILINE)
        out = re.sub(r"^[ \t]*\|[ \t]+", "", out, flags=re.MULTILINE)
        out = "\n".join(line.strip(" \t") for line in out.splitlines())
        # Drop excess blank lines while keeping paragraph breaks
        out = re.sub(r"\n{3,}", "\n\n", out).strip()
        return out

    def clear_logs(self) -> None:
        with self._lock:
            self._logs.clear()

    def preview_email(
        self,
        email: str = "",
        lead_id: str = "",
        subject_override: str | None = None,
        body_override: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            target: Optional[QueueRecipient] = None
            if email:
                target = next((q for q in self._queue if q.email.lower() == email.strip().lower()), None)
            if not target and lead_id:
                target = next((q for q in self._queue if q.lead_id == lead_id), None)
                if not target:
                    rec = next((r for r in self._load_db_records() if (r.id or r.stable_id()) == lead_id), None)
                    if rec:
                        target = self._record_to_queue_item(rec)
            if not target and self._queue:
                target = self._queue[0]
            if not target:
                target = QueueRecipient(
                    email="info@diakonie-altensteig.de",
                    company_name="Diakoniestation Altensteig",
                    contact_person="Herr Roland Sackmann",
                    job_title=self._web_cfg.get("sender_beruf", "Pflegefachkraft (m/w/d)"),
                    address="Am Brunnenhäusle 3",
                    city="Altensteig",
                    postal_code="72213",
                )
            subj_tpl = subject_override if subject_override is not None else config_manager.settings.email_subject
            body_tpl = body_override if body_override is not None else config_manager.settings.email_body
            return {
                "recipient": asdict(target),
                "subject": self._substitute_placeholders(subj_tpl, target),
                "body": self._substitute_placeholders(body_tpl, target),
            }

    def _resolve_preview_recipient(self, lead_id: str = "") -> QueueRecipient:
        records = self._load_db_records()
        target_rec = None
        if lead_id:
            target_rec = next((r for r in records if (r.id or r.stable_id()) == lead_id), None)
        if not target_rec and records:
            target_rec = records[0]
        if not target_rec and self._queue:
            return self._queue[0]
        if not target_rec:
            return QueueRecipient(
                email="info@diakonie-altensteig.de",
                company_name="Diakoniestation Altensteig",
                job_title=self._web_cfg.get("sender_beruf", "Pflegefachkraft (m/w/d)"),
                contact_person="Herr Roland Sackmann",
                address="Am Brunnenhäusle 3",
                city="Altensteig",
                postal_code="72213",
            )
        return QueueRecipient(
            email=target_rec.email or "",
            company_name=target_rec.company_name or "",
            contact_person=target_rec.contact_person or "",
            job_title=target_rec.job_title or "",
            address=target_rec.address or "",
            city=target_rec.city or "",
            postal_code=target_rec.postal_code or "",
            lead_id=target_rec.id or target_rec.stable_id(),
        )

    def preview_letter_data(self, lead_id: str = "") -> dict[str, Any]:
        with self._lock:
            q_item = self._resolve_preview_recipient(lead_id)
            rendered = self._substitute_placeholders(
                self._web_cfg.get("letter_template", _DEFAULT_LETTER_TEMPLATE),
                q_item,
            )
            return {
                "recipient": asdict(q_item),
                "sender_name": self._web_cfg.get("sender_name", "") or config_manager.settings.email_from_name or "",
                "sender_address": self._web_cfg.get("sender_address", ""),
                "sender_city": self._web_cfg.get("sender_city", ""),
                "sender_email": self._web_cfg.get("sender_email", "") or config_manager.settings.email_smtp_user or "",
                "sender_phone": self._web_cfg.get("sender_phone", ""),
                "rendered_text": rendered,
            }

    def preview_pdf_bytes(self, lead_id: str = "", letter_only: bool = False) -> bytes:
        self._sync_pdf_sender_db()
        q_item = self._resolve_preview_recipient(lead_id)
        target_rec = LeadRecord(
            source_type=SourceType.MANUAL,
            company_name=q_item.company_name or None,
            job_title=q_item.job_title or None,
            email=q_item.email or None,
            contact_person=q_item.contact_person or None,
            address=q_item.address or None,
            city=q_item.city or None,
            postal_code=q_item.postal_code or None,
        )
        letter_text = self._substitute_placeholders(
            self._web_cfg.get("letter_template", _DEFAULT_LETTER_TEMPLATE),
            q_item,
        )
        if not letter_only:
            with tempfile.TemporaryDirectory() as tmp:
                paths = export_bewerbungsmappe(
                    record=target_rec,
                    letter_text=letter_text,
                    output_dir=Path(tmp),
                    pdf_settings={"style": str(self._web_cfg.get("letter_style", "classic") or "classic")},
                    signature_image_path=self._web_cfg.get("signature_image_path", ""),
                    allow_local_override=False,
                )
                if paths and paths[0].exists():
                    return paths[0].read_bytes()
        return render_letter_as_pdf_page(
            letter_text,
            sender_name=self._web_cfg.get("sender_name", ""),
            signature_image_path=self._web_cfg.get("signature_image_path", ""),
            pdf_settings={"style": str(self._web_cfg.get("letter_style", "classic") or "classic")},
            record=target_rec,
            allow_local_override=False,
        )

    def export_dossiers_zip(
        self,
        lead_ids: Optional[list[str]] = None,
        filename_pattern: str = "Bewerbung_{{FIRMA}}",
        letter_only: bool = False,
    ) -> bytes:
        self._sync_pdf_sender_db()
        records = self._load_db_records()
        id_set = {str(x).strip() for x in (lead_ids or []) if str(x).strip()}
        targets = [r for r in records if (r.id or r.stable_id()) in id_set] if id_set else records[:50]
        if not targets:
            raise ValueError("No companies available to export")

        pattern = (filename_pattern or "Bewerbung_{{FIRMA}}").strip() or "Bewerbung_{{FIRMA}}"
        buf = io.BytesIO()
        used_names: dict[str, int] = {}
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for idx, rec in enumerate(targets[:100]):
                    q_item = QueueRecipient(
                        email=rec.email or "",
                        company_name=rec.company_name or "",
                        job_title=rec.job_title or "",
                        contact_person=rec.contact_person or "",
                        city=rec.city or "",
                        postal_code=rec.postal_code or "",
                        address=rec.address or "",
                        lead_id=rec.id or rec.stable_id(),
                    )
                    letter_text = self._substitute_placeholders(
                        self._web_cfg.get("letter_template", _DEFAULT_LETTER_TEMPLATE),
                        q_item,
                    )
                    if not letter_only:
                        out_dir = tmp_dir / f"item_{idx}"
                        out_dir.mkdir(parents=True, exist_ok=True)
                        paths = export_bewerbungsmappe(
                            record=rec,
                            letter_text=letter_text,
                            output_dir=out_dir,
                            pdf_settings={"style": str(self._web_cfg.get("letter_style", "classic") or "classic")},
                            signature_image_path=self._web_cfg.get("signature_image_path", ""),
                            allow_local_override=False,
                        )
                        pdf_bytes = paths[0].read_bytes() if paths and paths[0].exists() else render_letter_as_pdf_page(
                            letter_text,
                            sender_name=self._web_cfg.get("sender_name", ""),
                            signature_image_path=self._web_cfg.get("signature_image_path", ""),
                            pdf_settings={"style": str(self._web_cfg.get("letter_style", "classic") or "classic")},
                            record=rec,
                            allow_local_override=False,
                        )
                    else:
                        pdf_bytes = render_letter_as_pdf_page(
                            letter_text,
                            sender_name=self._web_cfg.get("sender_name", ""),
                            signature_image_path=self._web_cfg.get("signature_image_path", ""),
                            pdf_settings={"style": str(self._web_cfg.get("letter_style", "classic") or "classic")},
                            record=rec,
                            allow_local_override=False,
                        )

                    raw_stem = self._substitute_placeholders(pattern, q_item)
                    safe_stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", raw_stem).strip(" ._") or f"Bewerbung_{idx + 1}"
                    if safe_stem.lower().endswith(".pdf"):
                        safe_stem = safe_stem[:-4]
                    count = used_names.get(safe_stem.lower(), 0) + 1
                    used_names[safe_stem.lower()] = count
                    final_name = f"{safe_stem}.pdf" if count == 1 else f"{safe_stem}_{count}.pdf"
                    zf.writestr(final_name, pdf_bytes)
        return buf.getvalue()

    def parse_skip_file(self, filename: str, raw: bytes) -> list[str]:
        ext = Path(filename or "").suffix.lower()
        entries: list[str] = []
        seen: set[str] = set()

        def _collect_token(val: str) -> None:
            for part in re.split(r"[\s,;]+", str(val or "").strip().lower()):
                tok = part.strip("<>\"'()[]")
                if not tok:
                    continue
                if "@" in tok or ("." in tok and not tok.startswith(".")):
                    if tok not in seen:
                        seen.add(tok)
                        entries.append(tok)

        if ext in (".xlsx", ".xlsm"):
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            try:
                for ws in wb.worksheets:
                    for row in ws.iter_rows(values_only=True):
                        for cell in row:
                            if cell is not None:
                                _collect_token(str(cell))
            finally:
                wb.close()
        else:
            text = raw.decode("utf-8", errors="ignore")
            _collect_token(text)
        return entries

    def _static_doc_paths(self) -> list[Path]:
        s = config_manager.settings
        out: list[Path] = []
        for raw_p in (s.bewerbung_deckblatt_path, s.bewerbung_lebenslauf_path):
            if raw_p and Path(raw_p).is_file():
                out.append(Path(raw_p))
        try:
            zeug_list = json.loads(s.bewerbung_zeugnisse_paths or "[]")
        except Exception:
            zeug_list = []
        for zp in zeug_list:
            if zp and Path(zp).is_file():
                out.append(Path(zp))
        return out

    def _build_attachments_for_recipient(self, rec: QueueRecipient, tmp_dir: Path) -> list[Path]:
        files: list[Path] = []
        export_mode = getattr(config_manager.settings, "bewerbung_export_mode", "full") or "full"
        auto_pdf = bool(self._web_cfg.get("auto_generate_pdf"))

        if auto_pdf:
            self._sync_pdf_sender_db()
            lead = LeadRecord(
                id=rec.lead_id,
                source_type=SourceType.MANUAL,
                company_name=rec.company_name or None,
                job_title=rec.job_title or None,
                email=rec.email,
                contact_person=rec.contact_person or None,
                address=rec.address or None,
                city=rec.city or None,
                postal_code=rec.postal_code or None,
            )
            letter_text = self._substitute_placeholders(
                self._web_cfg.get("letter_template", _DEFAULT_LETTER_TEMPLATE),
                rec,
            )
            try:
                if export_mode == "letter_only":
                    pdf_bytes = render_letter_as_pdf_page(
                        letter_text,
                        sender_name=self._web_cfg.get("sender_name", ""),
                        signature_image_path=self._web_cfg.get("signature_image_path", ""),
                        pdf_settings={"style": str(self._web_cfg.get("letter_style", "classic") or "classic")},
                        record=lead,
                        allow_local_override=False,
                    )
                    safe_co = re.sub(r'[<>:"/\\|?*]', "_", rec.company_name or "Bewerbung").strip()[:60] or "Bewerbung"
                    dest = tmp_dir / f"Anschreiben - {safe_co}.pdf"
                    dest.write_bytes(pdf_bytes)
                    files.append(dest)
                    files.extend(self._static_doc_paths())
                else:
                    generated = export_bewerbungsmappe(
                        record=lead,
                        letter_text=letter_text,
                        output_dir=tmp_dir,
                        pdf_settings={"style": str(self._web_cfg.get("letter_style", "classic") or "classic")},
                        signature_image_path=self._web_cfg.get("signature_image_path", ""),
                        allow_local_override=False,
                    )
                    files.extend(generated)
            except Exception as e:
                self._log("WARNING", f"PDF generation skipped for {rec.email}: {e}")
                files.extend(self._static_doc_paths())
        else:
            files.extend(self._static_doc_paths())

        seen_names = {p.name.lower() for p in files}
        for p in sorted(self._attachments_dir().iterdir()):
            if p.is_file() and p.name.lower() not in seen_names:
                files.append(p)
                seen_names.add(p.name.lower())
        return files

    # ── Broadcast Sending Engine ──────────────────────────────────────────────

    def get_broadcast_status(self, since_log_id: int = 0) -> dict[str, Any]:
        with self._lock:
            pending = sum(1 for q in self._queue if q.status == "pending")
            sent = sum(1 for q in self._queue if q.status == "sent")
            failed = sum(1 for q in self._queue if q.status == "failed")
            logs = [entry for entry in self._logs if entry["id"] > since_log_id]
            pause_rem = max(0, int(self._pause_until_ts - time.time()))
            sched = self._web_cfg.get("scheduled_broadcast")
            sched_in = 0
            if isinstance(sched, dict) and sched.get("run_at_ts"):
                sched_in = max(0, int(float(sched["run_at_ts"]) - time.time()))
            return {
                "running": self._broadcast_running,
                "paused": pause_rem > 0 and self._broadcast_running,
                "pause_remaining_sec": pause_rem,
                "done": self._progress_done,
                "total": self._progress_total,
                "session_sent": self._progress_sent,
                "session_failed": self._progress_failed,
                "queue_pending": pending,
                "queue_sent": sent,
                "queue_failed": failed,
                "scheduled": sched if isinstance(sched, dict) and sched.get("run_at_ts") else None,
                "scheduled_in_sec": sched_in,
                "active_tasks": self.list_active_tasks(),
                "logs": logs,
            }

    def _run_schedule_watcher(self) -> None:
        while not self._scheduler_stop.wait(10.0):
            try:
                with self._lock:
                    sched = self._web_cfg.get("scheduled_broadcast")
                    if not isinstance(sched, dict) or not sched.get("run_at_ts"):
                        continue
                    due = time.time() >= float(sched["run_at_ts"])
                    if not due or self._broadcast_running:
                        continue
                    batch_sz = int(sched.get("batch_size") or 0)
                    self._web_cfg.pop("scheduled_broadcast", None)
                    self._save_web_cfg()
                with self.workspace_ctx():
                    ok, msg = self.start_broadcast(send_one=False, batch_size=batch_sz)
                    self._log("INFO" if ok else "WARNING", f"Scheduled broadcast trigger: {msg}")
            except Exception as exc:
                logger.debug("Schedule watcher iteration error: %s", exc)

    def schedule_broadcast(self, run_at: str, batch_size: int = 0) -> tuple[bool, str, dict[str, Any]]:
        raw = (run_at or "").strip()
        if not raw:
            return False, "Select a date and time to schedule.", self.get_broadcast_status()
        try:
            if raw.replace(".", "", 1).isdigit():
                ts = float(raw)
                dt = datetime.fromtimestamp(ts)
            else:
                norm = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
                dt = datetime.fromisoformat(norm)
                ts = dt.timestamp()
        except Exception:
            return False, "Invalid schedule date/time format.", self.get_broadcast_status()

        if ts <= time.time() + 10:
            return False, "Choose a time at least 1 minute in the future.", self.get_broadcast_status()

        with self._lock:
            pending = [q for q in self._queue if q.status != "sent"]
            if not pending:
                return False, "Queue is empty — add recipients before scheduling.", self.get_broadcast_status()
            if not self._has_ready_sender():
                return False, "Configure SMTP credentials, Sender Pool, Resend, or Brevo first.", self.get_broadcast_status()
            iso_disp = dt.strftime("%Y-%m-%d %H:%M")
            self._web_cfg["scheduled_broadcast"] = {
                "run_at_iso": iso_disp,
                "run_at_ts": ts,
                "batch_size": max(0, int(batch_size or 0)),
            }
            self._save_web_cfg()
            self._log("INFO", f"Scheduled broadcast for {iso_disp} ({len(pending)} pending)")
            return True, f"Scheduled for {iso_disp}", self.get_broadcast_status()

    def cancel_scheduled_broadcast(self) -> dict[str, Any]:
        with self._lock:
            self._web_cfg.pop("scheduled_broadcast", None)
            self._save_web_cfg()
            self._log("INFO", "Cancelled scheduled broadcast")
            return self.get_broadcast_status()

    def _has_ready_sender(self) -> bool:
        provider = self._web_cfg.get("delivery_provider", "smtp")
        if provider == "resend":
            return bool(self._decrypted_resend_key().strip())
        if provider == "brevo":
            return bool(self._decrypted_brevo_key().strip())
        if config_manager.settings.email_smtp_user and self._decrypted_smtp_pass():
            return True
        return bool(get_active_pool(config_manager.settings.email_rotation_mode))

    def _filter_skipped_targets(self, pending: list[QueueRecipient]) -> tuple[list[QueueRecipient], int]:
        skip_sent = bool(self._web_cfg.get("skip_sent_enabled", True))
        skip_scope = str(self._web_cfg.get("skip_sent_scope", "all") or "all")
        current_beruf = (self._web_cfg.get("sender_beruf") or "").strip().lower()
        sent_emails: set[str] = set()
        if skip_sent:
            for h in self._history:
                em = str(h.get("email") or "").strip().lower()
                if not em:
                    continue
                if skip_scope == "beruf" and current_beruf:
                    h_job = str(h.get("job_title") or "").strip().lower()
                    if h_job and h_job != current_beruf:
                        continue
                sent_emails.add(em)

        raw_skip = str(self._web_cfg.get("skip_domains_text") or "")
        skip_exact: set[str] = set()
        skip_domains: set[str] = set()
        for tok in re.split(r"[\s,;]+", raw_skip):
            t = tok.strip().lower()
            if not t:
                continue
            if "@" in t and not t.startswith("@"):
                skip_exact.add(t)
            else:
                skip_domains.add(t.lstrip("@"))

        kept: list[QueueRecipient] = []
        skipped = 0
        for rec in pending:
            em_low = rec.email.strip().lower()
            dom = em_low.split("@", 1)[1] if "@" in em_low else ""
            if em_low in sent_emails or em_low in skip_exact or (dom and dom in skip_domains):
                skipped += 1
                continue
            kept.append(rec)
        return kept, skipped

    def start_broadcast(self, send_one: bool = False, batch_size: int = 0) -> tuple[bool, str]:
        with self._lock:
            if self._broadcast_running:
                return False, "A broadcast is already running."
            pending = [q for q in self._queue if q.status != "sent"]
            if not pending:
                return False, "No unsent recipients in the queue."
            target_id = self._license_target_id()
            if not LicenseManager.can_send_email(1, bound_id=target_id, cm=self._cm):
                return False, f"Daily free trial email limit ({MAX_FREE_TRIAL_EMAILS}/day) reached. Activate ZUGZWANG Pro in Settings."
            provider = self._web_cfg.get("delivery_provider", "smtp")
            if provider == "resend":
                if not self._decrypted_resend_key().strip():
                    return False, "Resend API key is not configured."
            elif provider == "brevo":
                if not self._decrypted_brevo_key().strip():
                    return False, "Brevo API key is not configured."
            else:
                if not config_manager.settings.email_smtp_user or not self._decrypted_smtp_pass():
                    if not get_active_pool(config_manager.settings.email_rotation_mode):
                        return False, "Configure SMTP credentials or a Sender Pool account first."

            if not send_one:
                pending, skipped_count = self._filter_skipped_targets(pending)
                if not pending:
                    return False, f"All {skipped_count} pending recipient(s) matched your Skip Rules / Sent History."
                if skipped_count:
                    self._log("INFO", f"Skip Rules excluded {skipped_count} recipient(s) before sending")

            if send_one:
                targets = pending[:1]
            elif batch_size and batch_size > 0:
                targets = pending[:batch_size]
            else:
                cfg_bs = int(self._web_cfg.get("batch_size", 0) or 0)
                targets = pending[:cfg_bs] if cfg_bs > 0 else pending

            target_id = self._license_target_id()
            if not self.is_license_active():
                rem = LicenseManager.get_email_trial_status(bound_id=target_id, cm=self._cm)["remaining"]
                targets = targets[:rem]

            self._stop_event.clear()
            self._pause_until_ts = 0.0
            self._broadcast_running = True
            self._progress_done = 0
            self._progress_total = len(targets)
            self._progress_sent = 0
            self._progress_failed = 0

            self._worker = threading.Thread(
                target=self._run_broadcast_loop,
                args=(targets, send_one),
                daemon=True,
                name="WebBroadcastWorker",
            )
            self._worker.start()
            return True, f"Started sending to {len(targets)} recipient(s)."

    def stop_broadcast(self) -> str:
        self._pause_until_ts = 0.0
        self._stop_event.set()
        self._log("WARNING", "Stop requested by user — halting after active message")
        return "Stopping..."

    def _run_broadcast_loop(self, targets: list[QueueRecipient], send_one: bool = False) -> None:
        with self.workspace_ctx():
            self._run_broadcast_loop_inner(targets, send_one=send_one)

    def _run_broadcast_loop_inner(self, targets: list[QueueRecipient], send_one: bool = False) -> None:
        s = config_manager.settings
        provider = self._web_cfg.get("delivery_provider", "smtp")
        rotation_mode = s.email_rotation_mode or "pairs"
        is_rotating = provider == "smtp" and rotation_mode != "none"
        chunk_size = 2 if rotation_mode == "pairs" else 1
        lo_s, hi_s = _parse_interval_bounds(s.email_interval)

        pool = get_active_pool(rotation_mode) if provider == "smtp" else []
        pool_idx = 0
        sent_on_current = 0
        current_acc: Optional[SenderAccount] = None

        self._log("INFO", f"Broadcast started: {len(targets)} recipient(s) via {provider.upper()}")
        try:
            for idx, rec in enumerate(targets):
                if self._stop_event.is_set():
                    break

                if is_rotating:
                    pool = [a for a in get_active_pool(rotation_mode) if a.can_send()]
                    if not pool:
                        self._log("ERROR", "All sender pool accounts hit their daily quota.")
                        break
                    if current_acc and sent_on_current >= chunk_size:
                        pool_idx = (pool_idx + 1) % len(pool)
                        sent_on_current = 0
                    chosen = pool[pool_idx % len(pool)]
                    if current_acc is None or chosen.id != current_acc.id:
                        current_acc = chosen
                        self._log("INFO", f"Active sender: {current_acc.email} ({current_acc.remaining_today()} left today)")
                else:
                    current_acc = SenderAccount(
                        id="primary",
                        email=s.email_smtp_user.strip(),
                        password=self._decrypted_smtp_pass(),
                        name=s.email_from_name,
                    )

                with tempfile.TemporaryDirectory() as tmp_str:
                    tmp_dir = Path(tmp_str)
                    try:
                        att_paths = self._build_attachments_for_recipient(rec, tmp_dir)
                        subj = self._substitute_placeholders(s.email_subject, rec)
                        body = self._substitute_placeholders(s.email_body, rec)
                        from_email = current_acc.email if current_acc else s.email_smtp_user.strip()
                        from_name = (current_acc.name if current_acc and current_acc.name else s.email_from_name).strip()

                        if provider in ("resend", "brevo"):
                            api_from = (self._web_cfg.get("sender_email") or from_email or s.email_smtp_user).strip()
                            sender_fn = self._send_via_brevo if provider == "brevo" else self._send_via_resend
                            sender_fn(
                                to_email=rec.email,
                                from_email=api_from,
                                from_name=from_name,
                                reply_to=s.email_reply_to.strip(),
                                subject=subj,
                                body_text=body,
                                is_html=bool(s.email_body_html),
                                attachments=att_paths,
                            )
                        else:
                            self._send_via_smtp(
                                host=s.email_smtp_host.strip(),
                                port=int(s.email_smtp_port or 587),
                                use_ssl=bool(s.email_smtp_ssl),
                                user=current_acc.email,
                                password=self._decrypt_secret(current_acc.password),
                                from_name=from_name,
                                reply_to=s.email_reply_to.strip(),
                                to_email=rec.email,
                                subject=subj,
                                body_text=body,
                                is_html=bool(s.email_body_html),
                                attachments=att_paths,
                            )
                            record_account_send(current_acc.email)

                        sent_on_current += 1
                        target_id = self._license_target_id()
                        LicenseManager.record_email_send(1, bound_id=target_id, cm=self._cm)
                        if bool(self._web_cfg.get("auto_generate_pdf", True)):
                            LicenseManager.record_pdf_export(1, bound_id=target_id, cm=self._cm)
                        with self._lock:
                            rec.status = "sent"
                            rec.error = ""
                            self._progress_sent += 1
                            self._save_queue()
                        self._mark_lead_contacted(rec.email)
                        self._record_sent_history(rec, subj, provider)
                        self._log("SUCCESS", f"[{idx + 1}/{len(targets)}] Sent to {rec.email}")
                    except Exception as exc:
                        with self._lock:
                            rec.status = "failed"
                            rec.error = str(exc)
                            self._progress_failed += 1
                            self._save_queue()
                        self._log("ERROR", f"[{idx + 1}/{len(targets)}] Failed {rec.email}: {exc}")

                with self._lock:
                    self._progress_done = idx + 1

                if idx < len(targets) - 1 and not self._stop_event.is_set():
                    auto_pause = bool(self._web_cfg.get("auto_pause_enabled", False)) and not send_one
                    pause_every = max(1, int(self._web_cfg.get("auto_pause_every", 50) or 50))
                    if auto_pause and ((idx + 1) % pause_every == 0):
                        base_mins = max(1, int(self._web_cfg.get("auto_pause_minutes", 30) or 30))
                        mode = str(self._web_cfg.get("auto_pause_mode", "fixed") or "fixed")
                        pause_secs = float(base_mins * 60)
                        if mode == "random":
                            pause_secs *= random.uniform(0.75, 1.25)
                        self._pause_until_ts = time.time() + pause_secs
                        self._log("WARNING", f"Auto-pause active: resting ~{max(1, round(pause_secs / 60))} min after {idx + 1} emails")
                        self._stop_event.wait(pause_secs)
                        self._pause_until_ts = 0.0
                    else:
                        delay = lo_s if lo_s == hi_s else random.uniform(lo_s, hi_s)
                        self._stop_event.wait(delay)
        finally:
            self._pause_until_ts = 0.0
            with self._lock:
                self._broadcast_running = False
            get_cloud_sync().flush(timeout=8.0)
            self._log(
                "INFO",
                f"Broadcast finished ({self._progress_sent} sent, {self._progress_failed} failed)",
            )

    def send_test_email(self, override: dict[str, Any] | None = None) -> tuple[bool, str]:
        if override:
            self.save_settings(override)
        s = config_manager.settings
        provider = self._web_cfg.get("delivery_provider", "smtp")
        to_email = (
            self._web_cfg.get("sender_email")
            or s.email_reply_to
            or s.email_smtp_user
            or ""
        ).strip()
        if not to_email or "@" not in to_email:
            return False, "Enter your sender email first so we know where to send the test message."
        from_name = (self._web_cfg.get("sender_name") or s.email_from_name or "ZUGZWANG").strip()
        subj = "[ZUGZWANG Test] Delivery & Attachment Verification"
        body = (
            f"This is a live test email from ZUGZWANG Web via {provider.upper()}.\n\n"
            f"If you received this message in your inbox, your sender settings are working properly."
        )
        try:
            if provider in ("resend", "brevo"):
                api_key = self._decrypted_brevo_key().strip() if provider == "brevo" else self._decrypted_resend_key().strip()
                if not api_key:
                    label = "Brevo" if provider == "brevo" else "Resend"
                    return False, f"{label} API key is required."
                sender_fn = self._send_via_brevo if provider == "brevo" else self._send_via_resend
                sender_fn(
                    to_email=to_email,
                    from_email=to_email,
                    from_name=from_name,
                    reply_to=s.email_reply_to.strip(),
                    subject=subj,
                    body_text=body,
                    is_html=False,
                    attachments=[],
                )
            else:
                smtp_pass = self._decrypted_smtp_pass()
                if not s.email_smtp_user or not smtp_pass:
                    return False, "SMTP email and password are required."
                self._send_via_smtp(
                    host=s.email_smtp_host.strip(),
                    port=int(s.email_smtp_port or 587),
                    use_ssl=bool(s.email_smtp_ssl),
                    user=s.email_smtp_user.strip(),
                    password=smtp_pass,
                    from_name=from_name,
                    reply_to=s.email_reply_to.strip(),
                    to_email=to_email,
                    subject=subj,
                    body_text=body,
                    is_html=False,
                    attachments=[],
                )
            self._log("SUCCESS", f"Test email delivered to {to_email}")
            return True, f"Test email sent to {to_email}"
        except Exception as exc:
            self._log("ERROR", f"Test email failed: {exc}")
            return False, f"Test email failed: {exc}"

    def _build_mime(
        self,
        *,
        from_email: str,
        from_name: str,
        reply_to: str,
        to_email: str,
        subject: str,
        body_text: str,
        is_html: bool,
        attachments: list[Path],
    ) -> MIMEMultipart:
        msg = MIMEMultipart("mixed", policy=SMTPUTF8)
        msg["From"] = formataddr((from_name, from_email)) if from_name else from_email
        if reply_to:
            msg["Reply-To"] = reply_to
        msg["To"] = to_email
        msg["Subject"] = subject

        alt = MIMEMultipart("alternative")
        alt.attach(MIMEText(body_text, "plain", "utf-8"))
        if is_html:
            html_paragraphs = "".join(
                f"<p style='margin:0 0 10px 0;'>{html_lib.escape(line) or '&nbsp;'}</p>"
                for line in body_text.splitlines()
            )
            html_doc = (
                "<!doctype html><html><body style=\"font-family:-apple-system,Segoe UI,Arial,sans-serif;"
                f"font-size:14px;line-height:1.55;color:#111;\">{html_paragraphs}</body></html>"
            )
            alt.attach(MIMEText(html_doc, "html", "utf-8"))
        msg.attach(alt)

        for path in attachments:
            if not path.exists() or not path.is_file():
                continue
            part = MIMEBase("application", "octet-stream")
            part.set_payload(path.read_bytes())
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", "attachment", filename=path.name)
            msg.attach(part)
        return msg

    def _send_via_smtp(
        self,
        *,
        host: str,
        port: int,
        use_ssl: bool,
        user: str,
        password: str,
        from_name: str,
        reply_to: str,
        to_email: str,
        subject: str,
        body_text: str,
        is_html: bool,
        attachments: list[Path],
    ) -> None:
        msg = self._build_mime(
            from_email=user,
            from_name=from_name,
            reply_to=reply_to,
            to_email=to_email,
            subject=subject,
            body_text=body_text,
            is_html=is_html,
            attachments=attachments,
        )
        ctx = ssl.create_default_context()
        if use_ssl or port == 465:
            server = smtplib.SMTP_SSL(host, port, context=ctx, timeout=25)
            server.ehlo()
        else:
            server = smtplib.SMTP(host, port, timeout=25)
            server.ehlo()
            if config_manager.settings.email_smtp_tls:
                server.starttls(context=ctx)
                server.ehlo()
        try:
            server.login(user, password)
            server.send_message(msg)
        finally:
            try:
                server.quit()
            except Exception:
                pass

    def _text_to_html(self, body_text: str) -> str:
        """Convert plain-text body lines into escaped HTML paragraphs."""
        html_paragraphs = "".join(
            f"<p>{html_lib.escape(line) or '&nbsp;'}</p>"
            for line in body_text.splitlines()
        )
        return f"<div>{html_paragraphs}</div>"

    def _send_via_resend(
        self,
        *,
        to_email: str,
        from_email: str,
        from_name: str,
        reply_to: str,
        subject: str,
        body_text: str,
        is_html: bool,
        attachments: list[Path],
    ) -> None:
        api_key = self._decrypted_resend_key().strip()
        sender = f"{from_name} <{from_email}>" if from_name else from_email
        payload: dict[str, Any] = {
            "from": sender,
            "to": [to_email],
            "subject": subject,
            "text": body_text,
        }
        if is_html:
            payload["html"] = self._text_to_html(body_text)
        if reply_to:
            payload["reply_to"] = reply_to
        if attachments:
            payload["attachments"] = [
                {
                    "filename": p.name,
                    "content": base64.b64encode(p.read_bytes()).decode("ascii"),
                }
                for p in attachments
                if p.exists() and p.is_file()
            ]
        resp = httpx.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=25.0,
        )
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"Resend HTTP {resp.status_code}: {resp.text[:200]}")

    def _send_via_brevo(
        self,
        *,
        to_email: str,
        from_email: str,
        from_name: str,
        reply_to: str,
        subject: str,
        body_text: str,
        is_html: bool,
        attachments: list[Path],
    ) -> None:
        """Send an email through the Brevo v3 HTTPS transactional API."""
        api_key = self._decrypted_brevo_key().strip()
        base_url = os.getenv("ZUGZWANG_BREVO_URL", "https://api.brevo.com").rstrip("/")
        payload: dict[str, Any] = {
            "sender": {"name": from_name or from_email, "email": from_email},
            "to": [{"email": to_email}],
            "subject": subject,
            "textContent": body_text,
        }
        if is_html:
            payload["htmlContent"] = self._text_to_html(body_text)
        if reply_to:
            payload["replyTo"] = {"email": reply_to}
        att_list = [
            {
                "name": p.name,
                "content": base64.b64encode(p.read_bytes()).decode("ascii"),
            }
            for p in attachments
            if p.exists() and p.is_file()
        ]
        if att_list:
            payload["attachment"] = att_list
        resp = httpx.post(
            f"{base_url}/v3/smtp/email",
            headers={
                "api-key": api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json=payload,
            timeout=25.0,
        )
        if resp.status_code not in (200, 201, 202):
            raise RuntimeError(f"Brevo HTTP {resp.status_code}: {resp.text[:200]}")

    def _mark_lead_contacted(self, email: str) -> None:
        db_path = get_memory_db_path()
        if not db_path.exists():
            return
        try:
            conn = sqlite3.connect(str(db_path), timeout=5.0)
            now_iso = datetime.now().isoformat()
            with conn:
                conn.execute(
                    "UPDATE leads SET status = 'contacted', last_contacted_at = ? WHERE LOWER(email) = ?",
                    (now_iso, email.strip().lower()),
                )
            conn.close()
            self._sync_local(db_path)
        except Exception:
            pass


_SERVICES_LOCK = threading.RLock()
_SERVICES: dict[tuple[str, str], WebMailerService] = {}
_ACCOUNTS_LOCK = threading.RLock()


def is_multiuser_enabled() -> bool:
    return os.environ.get("ZUGZWANG_MULTIUSER", "").strip().lower() in ("1", "true", "yes")


def _accounts_path() -> Path:
    return _default_base_app_data_dir() / "web_accounts.json"


def _load_accounts() -> dict[str, dict[str, Any]]:
    p = _accounts_path()
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_accounts(accounts: dict[str, dict[str, Any]]) -> None:
    p = _accounts_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(accounts, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except Exception:
        pass
    get_cloud_sync().sync_file(p, _default_base_app_data_dir(), immediate=True)


def ensure_cloud_pulled() -> None:
    get_cloud_sync().pull_all(_default_base_app_data_dir())


def _master_session_key() -> bytes:
    env_sec = os.environ.get("ZUGZWANG_SECRET", "").strip()
    if env_sec:
        return hashlib.sha256(env_sec.encode("utf-8")).digest()
    ensure_cloud_pulled()
    kp = _default_base_app_data_dir() / "web_master_secret.key"
    if kp.exists():
        try:
            raw = kp.read_bytes().strip()
            if len(raw) >= 64:
                return bytes.fromhex(raw.decode("ascii"))
        except Exception:
            pass
    key = secrets.token_bytes(32)
    try:
        kp.parent.mkdir(parents=True, exist_ok=True)
        kp.write_text(key.hex(), encoding="ascii")
        os.chmod(kp, 0o600)
        get_cloud_sync().sync_file(kp, _default_base_app_data_dir(), immediate=True)
    except Exception:
        pass
    return key


def has_registered_accounts() -> bool:
    ensure_cloud_pulled()
    with _ACCOUNTS_LOCK:
        return len(_load_accounts()) > 0


def register_user(email: str, password: str, client_ip: str = "") -> dict[str, Any]:
    ensure_cloud_pulled()
    clean_email = (email or "").strip()
    low_email = clean_email.lower()
    if not _is_valid_email(clean_email):
        raise ValueError("Enter a valid email address.")
    clean_pw = (password or "").strip()
    if len(clean_pw) < 6:
        raise ValueError("Password must be at least 6 characters.")
    with _ACCOUNTS_LOCK:
        accounts = _load_accounts()
        if low_email in accounts:
            raise ValueError("An account with this email already exists.")
        now = time.time()
        if client_ip:
            recent_same_ip = sum(
                1 for acc in accounts.values()
                if acc.get("signup_ip") == client_ip and (now - float(acc.get("created_ts", 0))) < 86400
            )
            if recent_same_ip >= 5:
                raise ValueError("Too many accounts created from this IP today (limit 5/24h).")
        uid = "u_" + hashlib.sha256(low_email.encode("utf-8")).hexdigest()[:16]
        record = {
            "id": uid,
            "email": clean_email,
            "password_hash": _hash_pin(clean_pw),
            "created_ts": now,
            "created_at": datetime.now().isoformat(),
            "signup_ip": client_ip,
        }
        accounts[low_email] = record
        _save_accounts(accounts)
    # Initialize isolated user workspace immediately
    get_web_mailer_service(uid, owner_email=clean_email)
    return {"id": uid, "email": clean_email}


def authenticate_user(email: str, password: str) -> Optional[dict[str, Any]]:
    ensure_cloud_pulled()
    low_email = (email or "").strip().lower()
    clean_pw = (password or "").strip()
    if not low_email or not clean_pw:
        return None
    with _ACCOUNTS_LOCK:
        acc = _load_accounts().get(low_email)
    if not acc:
        return None
    if not _verify_pin_hash(clean_pw, str(acc.get("password_hash") or "")):
        return None
    return {"id": acc["id"], "email": acc["email"]}


def get_account_by_id(user_id: str) -> Optional[dict[str, Any]]:
    ensure_cloud_pulled()
    with _ACCOUNTS_LOCK:
        for acc in _load_accounts().values():
            if acc.get("id") == user_id:
                return {"id": acc["id"], "email": acc["email"]}
    return None


def sign_user_session(user_id: str) -> str:
    ts = int(time.time())
    payload = f"{user_id}:{ts}"
    sig = hmac.new(_master_session_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def verify_user_session(token: str) -> Optional[dict[str, Any]]:
    if not token or "." not in token or ":" not in token:
        return None
    ensure_cloud_pulled()
    payload, sig = token.rsplit(".", 1)
    user_id, ts_str = payload.split(":", 1)
    try:
        ts = int(ts_str)
    except ValueError:
        return None
    if abs(time.time() - ts) > 30 * 86400:
        return None
    expected = hmac.new(_master_session_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    return get_account_by_id(user_id)


def get_web_mailer_service(workspace_id: str = "default", owner_email: str = "") -> WebMailerService:
    ensure_cloud_pulled()
    base_dir = _default_base_app_data_dir()
    wid = workspace_id or "default"
    key = (str(base_dir.resolve()), wid)
    with _SERVICES_LOCK:
        svc = _SERVICES.get(key)
        if svc is None:
            data_dir = base_dir if wid == "default" else (base_dir / "workspaces" / wid)
            email_val = owner_email
            if wid != "default" and not email_val:
                acc = get_account_by_id(wid)
                email_val = acc["email"] if acc else ""
            svc = WebMailerService(workspace_id=wid, data_dir=data_dir, owner_email=email_val)
            _SERVICES[key] = svc
        return svc


def restore_scheduled_workspaces() -> int:
    """Boot any workspace that has a persisted scheduled_broadcast on server startup."""
    ensure_cloud_pulled()
    base_dir = _default_base_app_data_dir()
    booted = 0
    for wid, cfg_path in [("default", base_dir / "web_settings.json")] + [
        (p.parent.name, p) for p in (base_dir / "workspaces").glob("*/web_settings.json")
    ]:
        if not cfg_path.exists():
            continue
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            sched = data.get("scheduled_broadcast")
            if isinstance(sched, dict) and sched.get("run_at_ts"):
                get_web_mailer_service(wid)
                booted += 1
        except Exception:
            continue
    return booted
