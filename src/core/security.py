"""
ZUGZWANG - Security & Licensing Engine
Handles hardware/account binding, Ed25519 asymmetric license verification, and free-tier quotas.
"""

from __future__ import annotations

import base64
import hashlib
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from .config import config_manager, get_app_data_dir
from .logger import get_logger

logger = get_logger(__name__)

# Ed25519 Public Verifying Key (private signing seed lives strictly offline outside source).
_ED25519_PUBLIC_KEY_HEX = "b8c729795cf3a7470a1ecfcba56225f57a5f15c32776fc078b58fd2f18726a5a"

# Optional SHA-256 hex hashes of revoked keys (lowercase) or previously sold legacy keys.
_REVOKED_KEY_HASHES: set[str] = set()
_LEGACY_PAID_KEY_HASHES: set[str] = set()

MAX_FREE_TRIAL_SCRAPS = 5
MAX_FREE_TRIAL_PDFS = 5
MAX_FREE_TRIAL_EMAILS = 5

# ── Pure-Python RFC 8032 Ed25519 Verification (zero external deps) ───────────
_ED_Q = 2**255 - 19
_ED_L = 2**252 + 27742317777372353535851937790883648493
_ED_D = -121665 * pow(121666, _ED_Q - 2, _ED_Q) % _ED_Q
_ED_I = pow(2, (_ED_Q - 1) // 4, _ED_Q)


def _ed_xrecover(y: int) -> int:
    xx = (y * y - 1) * pow(_ED_D * y * y + 1, _ED_Q - 2, _ED_Q)
    x = pow(xx, (_ED_Q + 3) // 8, _ED_Q)
    if (x * x - xx) % _ED_Q != 0:
        x = (x * _ED_I) % _ED_Q
    if x % 2 != 0:
        x = _ED_Q - x
    return x


_ED_BY = 4 * pow(5, _ED_Q - 2, _ED_Q) % _ED_Q
_ED_B = (_ed_xrecover(_ED_BY) % _ED_Q, _ED_BY % _ED_Q, 1, (_ed_xrecover(_ED_BY) * _ED_BY) % _ED_Q)


def _ed_add(p: tuple[int, int, int, int], q_pt: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    x1, y1, z1, t1 = p
    x2, y2, z2, t2 = q_pt
    a = (y1 - x1) * (y2 - x2) % _ED_Q
    b = (y1 + x1) * (y2 + x2) % _ED_Q
    c = 2 * _ED_D * t1 * t2 % _ED_Q
    d = 2 * z1 * z2 % _ED_Q
    e = (b - a) % _ED_Q
    f = (d - c) % _ED_Q
    g = (d + c) % _ED_Q
    h = (b + a) % _ED_Q
    return (e * f % _ED_Q, g * h % _ED_Q, f * g % _ED_Q, e * h % _ED_Q)


def _ed_scalarmult(p: tuple[int, int, int, int], e: int) -> tuple[int, int, int, int]:
    q_pt = (0, 1, 1, 0)
    cur = p
    while e > 0:
        if e & 1:
            q_pt = _ed_add(q_pt, cur)
        cur = _ed_add(cur, cur)
        e >>= 1
    return q_pt


def _ed_decodepoint(s: bytes) -> Optional[tuple[int, int, int, int]]:
    if len(s) != 32:
        return None
    y = sum(((s[i // 8] >> (i % 8)) & 1) << i for i in range(255))
    if y >= _ED_Q:
        return None
    x = _ed_xrecover(y)
    if (x & 1) != ((s[31] >> 7) & 1):
        x = _ED_Q - x
    pt = (x, y, 1, (x * y) % _ED_Q)
    if not _ed_isoncurve(pt):
        return None
    return pt


def _ed_isoncurve(p: tuple[int, int, int, int]) -> bool:
    x, y, z, _ = p
    inv_z = pow(z, _ED_Q - 2, _ED_Q)
    xp = (x * inv_z) % _ED_Q
    yp = (y * inv_z) % _ED_Q
    return (-xp * xp + yp * yp - 1 - _ED_D * xp * xp * yp * yp) % _ED_Q == 0


def _ed_encodepoint(p: tuple[int, int, int, int]) -> bytes:
    x, y, z, _ = p
    zi = pow(z, _ED_Q - 2, _ED_Q)
    xp = (x * zi) % _ED_Q
    yp = (y * zi) % _ED_Q
    bits = [(yp >> i) & 1 for i in range(255)] + [xp & 1]
    return bytes(sum(bits[i * 8 + j] << j for j in range(8)) for i in range(32))


def _ed25519_verify(msg: bytes, sig: bytes, pk: bytes) -> bool:
    if len(sig) != 64 or len(pk) != 32:
        return False
    r_pt = _ed_decodepoint(sig[:32])
    a_pt = _ed_decodepoint(pk)
    if r_pt is None or a_pt is None:
        return False
    s_int = int.from_bytes(sig[32:], "little")
    if s_int >= _ED_L:
        return False
    h = int.from_bytes(hashlib.sha512(sig[:32] + pk + msg).digest(), "little") % _ED_L
    left = _ed_scalarmult(_ED_B, s_int)
    right = _ed_add(r_pt, _ed_scalarmult(a_pt, h))
    return _ed_encodepoint(left) == _ed_encodepoint(right)


class LicenseManager:
    """Manages application activation, hardware/account IDs, and trial quotas."""

    @staticmethod
    def _normalize_key(key: str) -> str:
        return (key or "").replace("-", "").replace(" ", "").strip().upper()

    @staticmethod
    def _machine_id_path() -> Path:
        return get_app_data_dir() / "machine_id.txt"

    @staticmethod
    def _format_machine_id(raw_id: str) -> str:
        return hashlib.sha256(raw_id.encode("utf-8")).hexdigest()[:16].upper()

    @staticmethod
    def web_account_id(email: str) -> str:
        """Bind Web App licenses to each registered email instead of shared container hardware."""
        clean = (email or "").strip().lower()
        return hashlib.sha256(f"WEB::{clean}".encode("utf-8")).hexdigest()[:16].upper()

    @staticmethod
    def _emergency_machine_seed() -> str:
        computer = os.environ.get("COMPUTERNAME", "").strip()
        user = os.environ.get("USERNAME", "").strip()
        home = str(Path.home()).strip()
        seed = f"{computer}|{user}|{home}|{os.name}|{uuid.getnode()}"
        return seed or f"fallback|{os.name}|{uuid.getnode()}"

    @staticmethod
    def _get_windows_machine_guid() -> str:
        if os.name != "nt":
            return ""
        try:
            import winreg

            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography")
            value, _ = winreg.QueryValueEx(key, "MachineGuid")
            return str(value).strip()
        except Exception:
            return ""

    @staticmethod
    def _persist_machine_id(machine_id: str) -> None:
        normalized = (machine_id or "").strip().upper()
        if len(normalized) != 16:
            return
        try:
            LicenseManager._machine_id_path().write_text(normalized, encoding="utf-8")
        except Exception:
            logger.warning("Failed to persist machine ID to disk.", exc_info=True)
        try:
            if getattr(config_manager.settings, "machine_id", "") != normalized:
                config_manager.update(machine_id=normalized)
                config_manager.flush()
        except Exception:
            logger.warning("Failed to persist machine ID to settings.", exc_info=True)

    @staticmethod
    def _hardware_machine_ids() -> list[str]:
        """
        Collect genuine hardware-derived IDs only.
        Never trusts arbitrary machine_id.txt/settings.json values copied from another PC.
        """
        candidates: list[str] = []
        try:
            machine_guid = LicenseManager._get_windows_machine_guid()
            if machine_guid:
                candidates.append(LicenseManager._format_machine_id(f"{machine_guid}-{os.name}"))
        except Exception:
            logger.warning("Failed loading MachineGuid candidate.", exc_info=True)

        try:
            legacy_mid = LicenseManager._format_machine_id(f"{uuid.getnode()}-{os.name}")
            if legacy_mid:
                candidates.append(legacy_mid)
        except Exception:
            logger.warning("Failed loading MAC-derived machine ID candidate.", exc_info=True)

        try:
            emergency_mid = LicenseManager._format_machine_id(LicenseManager._emergency_machine_seed())
            if emergency_mid:
                candidates.append(emergency_mid)
        except Exception:
            logger.warning("Failed loading emergency machine ID candidate.", exc_info=True)

        unique: list[str] = []
        seen: set[str] = set()
        for candidate in candidates:
            if candidate and candidate not in seen:
                unique.append(candidate)
                seen.add(candidate)
        return unique

    @staticmethod
    def get_machine_id() -> str:
        """Return this machine's hardware-derived 16-character identifier."""
        try:
            candidates = LicenseManager._hardware_machine_ids()
            machine_id = candidates[0] if candidates else LicenseManager._format_machine_id(
                LicenseManager._emergency_machine_seed()
            )
            LicenseManager._persist_machine_id(machine_id)
            return machine_id
        except Exception:
            logger.error("Machine ID generation failed; using emergency fallback.", exc_info=True)
            fallback = LicenseManager._format_machine_id(LicenseManager._emergency_machine_seed())
            try:
                LicenseManager._persist_machine_id(fallback)
            except Exception:
                pass
            return fallback

    @staticmethod
    def _parse_v2_key(key: str) -> Optional[tuple[str, str, bytes]]:
        """Parse ZUG2-L-<B32> or ZUG2-M<YYYYMMDD>-<B32> into (plan, expiry, sig_bytes)."""
        norm = LicenseManager._normalize_key(key)
        if norm.startswith("ZUG2L"):
            plan = "L"
            expiry = "00000000"
            b32_part = norm[5:]
        elif norm.startswith("ZUG2M") and len(norm) > 13 and norm[5:13].isdigit():
            plan = "M"
            expiry = norm[5:13]
            b32_part = norm[13:]
        else:
            return None

        if not b32_part:
            return None
        pad = "=" * ((8 - len(b32_part) % 8) % 8)
        try:
            sig = base64.b32decode(b32_part + pad, casefold=False)
        except Exception:
            return None
        if len(sig) != 64:
            return None
        if base64.b32encode(sig).decode("ascii").rstrip("=") != b32_part:
            return None
        return plan, expiry, sig

    @staticmethod
    def get_license_info(key: str) -> dict[str, str]:
        """Return human-readable plan metadata for a license key."""
        parsed = LicenseManager._parse_v2_key(key)
        if not parsed:
            return {"plan": "Legacy Pro", "expires": ""}
        plan, expiry, _ = parsed
        if plan == "M":
            fmt_exp = f"{expiry[:4]}-{expiry[4:6]}-{expiry[6:8]}"
            return {"plan": f"Pro Monthly (valid until {fmt_exp})", "expires": fmt_exp}
        return {"plan": "Pro Lifetime", "expires": ""}

    @staticmethod
    def is_banned(key: str = "") -> bool:
        norm = LicenseManager._normalize_key(key)
        if not norm:
            return False
        digest = hashlib.sha256(norm.encode("utf-8")).hexdigest().lower()
        return digest in _REVOKED_KEY_HASHES

    @staticmethod
    def validate_license(key: str, bound_id: Optional[str] = None) -> bool:
        """
        Verify a license key using Ed25519 signature verification (ZUG2-...)
        or an explicit paid legacy hash allowlist. Never relies on client-side keygen secrets.
        """
        if not key or len(key.strip()) < 10:
            return False

        if LicenseManager.is_banned(key):
            return False

        norm = LicenseManager._normalize_key(key)
        key_hash = hashlib.sha256(norm.encode("utf-8")).hexdigest().lower()
        if key_hash in _LEGACY_PAID_KEY_HASHES:
            return True

        parsed = LicenseManager._parse_v2_key(key)
        if parsed is None:
            return False

        plan, expiry, sig = parsed
        if plan == "M":
            today_ymd = datetime.now().strftime("%Y%m%d")
            if today_ymd > expiry:
                logger.info("Monthly Pro license expired (%s < %s).", expiry, today_ymd)
                return False

        try:
            pub_bytes = bytes.fromhex(_ED25519_PUBLIC_KEY_HEX)
        except ValueError:
            return False

        targets = [bound_id.strip().upper()] if bound_id else LicenseManager._hardware_machine_ids()
        for target_id in targets:
            msg = f"{plan}:{expiry}:{target_id}".encode("utf-8")
            if _ed25519_verify(msg, sig, pub_bytes):
                if not bound_id:
                    LicenseManager._persist_machine_id(target_id)
                return True

        return False

    @staticmethod
    def is_active(bound_id: Optional[str] = None, cm: Optional[Any] = None) -> bool:
        """Return True only if the stored key passes cryptographic verification."""
        mgr = cm if cm is not None else config_manager
        settings = mgr.settings
        if LicenseManager.is_banned(settings.license_key):
            return False
        if settings.is_activated and settings.license_key:
            valid = LicenseManager.validate_license(settings.license_key, bound_id=bound_id)
            logger.debug(f"License verification: {valid} (Key: {settings.license_key[:8]}...)")
            return valid
        logger.debug("License status: NOT ACTIVATED (Trial Mode)")
        return False

    @staticmethod
    def activate(key: str, bound_id: Optional[str] = None, cm: Optional[Any] = None) -> bool:
        """Attempt to activate the app with a signed license key."""
        clean = (key or "").strip()
        if LicenseManager.validate_license(clean, bound_id=bound_id):
            mgr = cm if cm is not None else config_manager
            settings = mgr.settings
            updates = {
                "license_key": clean,
                "is_activated": True,
            }
            if (settings.last_search_max_results or 0) <= MAX_FREE_TRIAL_SCRAPS:
                updates["last_search_max_results"] = settings.default_max_results

            mgr.update(**updates)
            if hasattr(mgr, "flush"):
                mgr.flush()
            return True
        return False

    @staticmethod
    def get_trial_status(bound_id: Optional[str] = None, cm: Optional[Any] = None) -> dict:
        if LicenseManager.is_active(bound_id=bound_id, cm=cm):
            return {"used": 0, "remaining": 999999, "total": 999999, "is_active": True}

        mgr = cm if cm is not None else config_manager
        settings = mgr.settings
        today = datetime.now().strftime("%Y-%m-%d")
        if settings.trial_last_reset_date != today:
            mgr.update(trial_scraps_count=0, trial_last_reset_date=today)
            settings = mgr.settings

        used = settings.trial_scraps_count
        remaining = max(0, MAX_FREE_TRIAL_SCRAPS - used)
        return {"used": used, "remaining": remaining, "total": MAX_FREE_TRIAL_SCRAPS, "is_active": False}

    @staticmethod
    def can_extract(bound_id: Optional[str] = None, cm: Optional[Any] = None) -> bool:
        mgr = cm if cm is not None else config_manager
        if LicenseManager.is_banned(mgr.settings.license_key):
            return False
        if LicenseManager.is_active(bound_id=bound_id, cm=mgr):
            return True
        status = LicenseManager.get_trial_status(bound_id=bound_id, cm=mgr)
        return status["remaining"] > 0

    @staticmethod
    def record_extraction(bound_id: Optional[str] = None, cm: Optional[Any] = None) -> None:
        mgr = cm if cm is not None else config_manager
        if not LicenseManager.is_active(bound_id=bound_id, cm=mgr):
            current_count = mgr.settings.trial_scraps_count
            mgr.update(trial_scraps_count=current_count + 1)

    @staticmethod
    def get_pdf_trial_status(bound_id: Optional[str] = None, cm: Optional[Any] = None) -> dict:
        if LicenseManager.is_active(bound_id=bound_id, cm=cm):
            return {"used": 0, "remaining": 999999, "total": 999999, "is_active": True}

        mgr = cm if cm is not None else config_manager
        settings = mgr.settings
        today = datetime.now().strftime("%Y-%m-%d")
        if settings.trial_pdf_last_reset_date != today:
            mgr.update(trial_pdf_export_count=0, trial_pdf_last_reset_date=today)
            settings = mgr.settings

        used = settings.trial_pdf_export_count
        remaining = max(0, MAX_FREE_TRIAL_PDFS - used)
        return {"used": used, "remaining": remaining, "total": MAX_FREE_TRIAL_PDFS, "is_active": False}

    @staticmethod
    def can_export_pdf(count: int = 1, bound_id: Optional[str] = None, cm: Optional[Any] = None) -> bool:
        mgr = cm if cm is not None else config_manager
        if LicenseManager.is_banned(mgr.settings.license_key):
            return False
        if LicenseManager.is_active(bound_id=bound_id, cm=mgr):
            return True
        status = LicenseManager.get_pdf_trial_status(bound_id=bound_id, cm=mgr)
        return status["remaining"] >= count

    @staticmethod
    def record_pdf_export(count: int = 1, bound_id: Optional[str] = None, cm: Optional[Any] = None) -> None:
        mgr = cm if cm is not None else config_manager
        if not LicenseManager.is_active(bound_id=bound_id, cm=mgr):
            current_count = mgr.settings.trial_pdf_export_count
            mgr.update(trial_pdf_export_count=current_count + count)

    @staticmethod
    def get_email_trial_status(bound_id: Optional[str] = None, cm: Optional[Any] = None) -> dict:
        if LicenseManager.is_active(bound_id=bound_id, cm=cm):
            return {"used": 0, "remaining": 999999, "total": 999999, "is_active": True}

        mgr = cm if cm is not None else config_manager
        settings = mgr.settings
        today = datetime.now().strftime("%Y-%m-%d")
        if settings.trial_email_last_reset_date != today:
            mgr.update(trial_email_count=0, trial_email_last_reset_date=today)
            settings = mgr.settings

        used = settings.trial_email_count
        remaining = max(0, MAX_FREE_TRIAL_EMAILS - used)
        return {"used": used, "remaining": remaining, "total": MAX_FREE_TRIAL_EMAILS, "is_active": False}

    @staticmethod
    def can_send_email(count: int = 1, bound_id: Optional[str] = None, cm: Optional[Any] = None) -> bool:
        mgr = cm if cm is not None else config_manager
        if LicenseManager.is_banned(mgr.settings.license_key):
            return False
        if LicenseManager.is_active(bound_id=bound_id, cm=mgr):
            return True
        status = LicenseManager.get_email_trial_status(bound_id=bound_id, cm=mgr)
        return status["remaining"] >= count

    @staticmethod
    def record_email_send(count: int = 1, bound_id: Optional[str] = None, cm: Optional[Any] = None) -> None:
        mgr = cm if cm is not None else config_manager
        if not LicenseManager.is_active(bound_id=bound_id, cm=mgr):
            current_count = mgr.settings.trial_email_count
            mgr.update(trial_email_count=current_count + count)
