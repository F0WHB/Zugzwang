"""
ZUGZWANG - Configuration Manager
Handles persistent settings stored in user's AppData directory.
"""

from __future__ import annotations
from contextlib import contextmanager
import contextvars
import json
import logging
import os
import shutil
import tempfile
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Any, Iterator

try:
    from PySide6.QtCore import QObject, Signal
except ImportError:
    class QObject:
        def __init__(self, *args, **kwargs):
            pass

    class _HeadlessSignal:
        def emit(self, *args, **kwargs) -> None:
            pass

        def connect(self, *args, **kwargs) -> None:
            pass

    def Signal(*args, **kwargs):  # type: ignore[no-redef]
        return _HeadlessSignal()
from .models import AppSettings

logger = logging.getLogger(__name__)

APP_NAME = "ZUGZWANG"
APP_VERSION = "2.0.0"
APP_BUILD = 0
APP_AUTHOR = "ZUGZWANG"


def _default_base_app_data_dir() -> Path:
    """Return configured/platform base application data directory."""
    custom = os.environ.get("ZUGZWANG_DATA_DIR")
    if custom:
        app_dir = Path(custom)
        app_dir.mkdir(parents=True, exist_ok=True)
        return app_dir
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path.home() / ".config"
    app_dir = base / APP_NAME
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


_WORKSPACE_DIR: contextvars.ContextVar[Path | None] = contextvars.ContextVar("zugzwang_workspace_dir", default=None)
_WORKSPACE_CM: contextvars.ContextVar[Any] = contextvars.ContextVar("zugzwang_workspace_cm", default=None)


@contextmanager
def workspace_context(data_dir: Path, cm: Any) -> Iterator[None]:
    """Bind per-request / per-worker workspace directory and ConfigManager."""
    t_dir = _WORKSPACE_DIR.set(data_dir)
    t_cm = _WORKSPACE_CM.set(cm)
    try:
        yield
    finally:
        _WORKSPACE_CM.reset(t_cm)
        _WORKSPACE_DIR.reset(t_dir)


def get_app_data_dir() -> Path:
    """Return active workspace data directory (multi-tenant safe via ContextVar)."""
    scoped = _WORKSPACE_DIR.get()
    if scoped is not None:
        scoped.mkdir(parents=True, exist_ok=True)
        return scoped
    return _default_base_app_data_dir()


def get_data_dir() -> Path:
    """Return directory for exports and project files."""
    d = get_app_data_dir() / "data"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_exports_dir() -> Path:
    d = get_data_dir() / "exports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_projects_dir() -> Path:
    d = get_data_dir() / "projects"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_memory_db_path() -> Path:
    return get_data_dir() / "app_memory.db"


def get_logs_dir() -> Path:
    d = get_app_data_dir() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_screenshots_dir() -> Path:
    d = get_app_data_dir() / "screenshots"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _clear_dir_contents(path: Path) -> None:
    """Delete all files and folders inside a directory, preserving the directory itself."""
    path.mkdir(parents=True, exist_ok=True)
    for child in path.iterdir():
        if child.is_dir():
            shutil.rmtree(child, ignore_errors=True)
        else:
            try:
                child.unlink()
            except FileNotFoundError:
                pass
            except PermissionError:
                logger.debug(f"Skipping locked cache file during cleanup: {child}")


class ConfigManager(QObject):
    """
    Singleton-style settings manager.
    Reads/writes AppSettings to a JSON file in the user's AppData folder.
    """
    history_updated = Signal()
    cache_cleanup_finished = Signal(bool, str)

    _instance: "ConfigManager | None" = None
    _settings_path: Path
    _settings: AppSettings

    def __new__(cls) -> "ConfigManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized") and self._initialized:
            return
        super().__init__()
        self._upgrade_state_reset_applied = False
        self._settings_path = get_app_data_dir() / "settings.json"
        self._settings_backup_path = get_app_data_dir() / "settings.backup.json"
        self._settings = self._load()
        if self._upgrade_state_reset_applied:
            self._save_sync()
        self._search_history_cache = []
        self._history_loaded = False
        self._initialized = True
        
        # Initial history load in background
        from .db_worker import db_worker
        db_worker.submit(self._refresh_history_cache_sync)

    @classmethod
    def create_isolated(cls, data_dir: Path) -> "ConfigManager":
        """Create an isolated per-user ConfigManager bound to data_dir."""
        obj = QObject.__new__(cls)
        QObject.__init__(obj)
        obj._isolated = True
        obj._save_lock = threading.RLock()
        obj._upgrade_state_reset_applied = False
        data_dir.mkdir(parents=True, exist_ok=True)
        obj._settings_path = data_dir / "settings.json"
        obj._settings_backup_path = data_dir / "settings.backup.json"
        obj._search_history_cache = []
        obj._history_loaded = False
        with workspace_context(data_dir, obj):
            obj._settings = obj._load()
            if obj._upgrade_state_reset_applied:
                obj._save_sync()
        obj._initialized = True
        return obj

    def _load(self) -> AppSettings:
        sources = [self._settings_path, self._settings_backup_path]
        last_error = None
        for path in sources:
            if not path.exists():
                continue
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                previous_version = str(data.get("app_version", "") or "").strip()
                settings = self._merge_with_defaults(data)
                settings = self._reset_cached_state_for_upgrade(settings, previous_version)
                settings.app_version = APP_VERSION
                settings.app_build = APP_BUILD
                self._recover_persisted_machine_id(settings)
                return settings
            except Exception as e:
                last_error = e
                logger.warning(f"Failed to load settings from {path.name}: {e}")

        settings = AppSettings(app_version=APP_VERSION, app_build=APP_BUILD)
        self._recover_persisted_machine_id(settings)
        if last_error:
            logger.warning("Falling back to default settings after load failure.")
        return settings

    def _merge_with_defaults(self, data: dict) -> AppSettings:
        """Merge saved settings with defaults to handle new fields after upgrades."""
        defaults = asdict(AppSettings())
        defaults.update({k: v for k, v in data.items() if k in defaults})
        try:
            return AppSettings(**{k: defaults[k] for k in AppSettings.__dataclass_fields__})
        except Exception:
            return AppSettings()

    def _recover_persisted_machine_id(self, settings: AppSettings) -> None:
        if getattr(settings, "machine_id", ""):
            return
        try:
            path = get_app_data_dir() / "machine_id.txt"
            if path.exists():
                machine_id = path.read_text(encoding="utf-8").strip().upper()
                if len(machine_id) == 16:
                    settings.machine_id = machine_id
        except Exception as e:
            logger.warning(f"Failed to recover machine ID from disk: {e}")

    @staticmethod
    def _preserved_upgrade_state(settings: AppSettings) -> dict[str, Any]:
        return {
            "trial_scraps_count": settings.trial_scraps_count,
            "trial_last_reset_date": settings.trial_last_reset_date,
            "machine_id": settings.machine_id,
            "license_key": settings.license_key,
            "is_activated": settings.is_activated,
            "security_pin": settings.security_pin,
            "security_enabled": settings.security_enabled,
            "app_language": settings.app_language,
            "theme": settings.theme,
            "email_smtp_host": settings.email_smtp_host,
            "email_smtp_port": settings.email_smtp_port,
            "email_smtp_user": settings.email_smtp_user,
            "email_smtp_pass": settings.email_smtp_pass,
            "email_sender_profiles": list(settings.email_sender_profiles),
            "email_rotation_mode": settings.email_rotation_mode,
            "email_rotation_interval": settings.email_rotation_interval,
            "email_from_name": settings.email_from_name,
            "email_reply_to": settings.email_reply_to,
            "email_smtp_auth": settings.email_smtp_auth,
            "email_smtp_ssl": settings.email_smtp_ssl,
            "email_smtp_tls": settings.email_smtp_tls,
            "email_subject": settings.email_subject,
            "email_body": settings.email_body,
            "email_body_html": settings.email_body_html,
            "email_interval": settings.email_interval,
            "email_recipients": settings.email_recipients,
            "email_attachments": settings.email_attachments,
            "bewerbung_anschreiben_page": settings.bewerbung_anschreiben_page,
            "bewerbung_export_mode": settings.bewerbung_export_mode,
            "bewerbung_deckblatt_path": settings.bewerbung_deckblatt_path,
            "bewerbung_lebenslauf_path": settings.bewerbung_lebenslauf_path,
            "bewerbung_zeugnisse_paths": settings.bewerbung_zeugnisse_paths,
            "bewerbung_doc_order": settings.bewerbung_doc_order,
            "last_search_latest_offers_only": settings.last_search_latest_offers_only,
            "has_seen_tutorial": settings.has_seen_tutorial,
            "last_seen_version": settings.last_seen_version,
            "seen_darija_policy_v": settings.seen_darija_policy_v,
            "column_visibility": settings.column_visibility,
            "results_table_state": settings.results_table_state,
        }

    def _reset_cached_state_for_upgrade(self, settings: AppSettings, previous_version: str) -> AppSettings:
        previous_version = (previous_version or "").strip()
        if not previous_version or previous_version == APP_VERSION:
            return settings

        preserved = self._preserved_upgrade_state(settings)
        refreshed = AppSettings(app_version=APP_VERSION, app_build=APP_BUILD)
        for key, value in preserved.items():
            setattr(refreshed, key, value)

        self._upgrade_state_reset_applied = True
        logger.info(
            "Applied one-time cached state reset for upgrade from %s to %s.",
            previous_version,
            APP_VERSION,
        )
        _clear_dir_contents(get_logs_dir())
        _clear_dir_contents(get_screenshots_dir())
        return refreshed

    def save(self) -> None:
        if getattr(self, "_isolated", False):
            self._save_sync()
            return
        from .db_worker import db_worker
        db_worker.submit(self._save_sync)

    def flush(self) -> None:
        """Synchronously persist settings to disk."""
        self._save_sync()

    def _save_sync(self) -> None:
        lock = getattr(self, "_save_lock", None)
        if lock is not None:
            lock.acquire()
        try:
            payload = asdict(self._settings)
            self._settings_path.parent.mkdir(parents=True, exist_ok=True)

            fd, temp_path = tempfile.mkstemp(
                prefix="settings_",
                suffix=".json.tmp",
                dir=str(self._settings_path.parent),
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(payload, f, indent=2, ensure_ascii=False)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(temp_path, self._settings_path)
            finally:
                try:
                    if os.path.exists(temp_path):
                        os.unlink(temp_path)
                except Exception:
                    pass

            try:
                shutil.copy2(self._settings_path, self._settings_backup_path)
            except Exception as backup_error:
                logger.warning(f"Failed to write settings backup: {backup_error}")
            if getattr(self, "_isolated", False):
                try:
                    from ..services.cloud_sync import get_cloud_sync
                    get_cloud_sync().sync_file(self._settings_path, _default_base_app_data_dir())
                except Exception:
                    pass
        except Exception as e:
            logger.error(f"Failed to save settings: {e}")
        finally:
            if lock is not None:
                lock.release()

    @property
    def settings(self) -> AppSettings:
        return self._settings

    def reload_trial_state(self) -> None:
        """Re-read only the trial counters from disk (thread-safe for UI refresh)."""
        try:
            if self._settings_path.exists():
                raw = json.loads(self._settings_path.read_text(encoding="utf-8"))
                self._settings.trial_scraps_count = raw.get("trial_scraps_count", self._settings.trial_scraps_count)
                self._settings.trial_last_reset_date = raw.get("trial_last_reset_date", self._settings.trial_last_reset_date)
        except Exception:
            pass

    def update(self, **kwargs: Any) -> None:
        for k, v in kwargs.items():
            if hasattr(self._settings, k):
                setattr(self._settings, k, v)
        self.save()

    # ── Search History ────────────────────────────────────────────────────────

    def _get_db(self):
        """Return a sqlite3 connection to app_memory.db."""
        import sqlite3
        conn = sqlite3.connect(str(get_memory_db_path()))
        conn.execute("""
            CREATE TABLE IF NOT EXISTS search_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_title TEXT,
                city TEXT,
                source TEXT,
                offer_type TEXT,
                radius INTEGER DEFAULT 25,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                is_saved INTEGER DEFAULT 0
            )
        """)
        conn.commit()
        return conn

    def save_search(self, job_title: str, city: str, source: str, offer_type: str, radius: int = 25) -> None:
        """Save a search entry to history, keeping at most 10 unsaved entries."""
        from .db_worker import db_worker
        db_worker.submit(self._save_search_sync, job_title, city, source, offer_type, radius)

    def _save_search_sync(self, job_title: str, city: str, source: str, offer_type: str, radius: int = 25) -> None:
        """Internal synchronous save method called by db_worker."""
        try:
            conn = self._get_db()
            with conn:
                existing = conn.execute(
                    "SELECT id FROM search_history "
                    "WHERE LOWER(TRIM(COALESCE(job_title, ''))) = LOWER(TRIM(?)) "
                    "AND LOWER(TRIM(COALESCE(city, ''))) = LOWER(TRIM(?)) "
                    "AND COALESCE(source, '') = ? "
                    "AND COALESCE(offer_type, '') = ? "
                    "AND COALESCE(radius, 25) = ? "
                    "ORDER BY is_saved DESC, timestamp DESC LIMIT 1",
                    (job_title, city, source, offer_type, radius),
                ).fetchone()
                if existing:
                    conn.execute(
                        "UPDATE search_history SET timestamp = CURRENT_TIMESTAMP WHERE id = ?",
                        (existing[0],),
                    )
                else:
                    conn.execute(
                        "INSERT INTO search_history (job_title, city, source, offer_type, radius) VALUES (?, ?, ?, ?, ?)",
                        (job_title, city, source, offer_type, radius),
                    )
                # Prune: keep only 10 most recent unsaved entries
                conn.execute("""
                    DELETE FROM search_history WHERE is_saved = 0 AND id NOT IN (
                        SELECT id FROM search_history WHERE is_saved = 0
                        ORDER BY timestamp DESC, id DESC LIMIT 10
                    )
                """)
            conn.close()
            self._refresh_history_cache_sync()
        except Exception as e:
            logger.warning(f"Failed to save search history: {e}")


    def _refresh_history_cache_sync(self) -> None:
        """Internal refresh called by background worker."""
        try:
            conn = self._get_db()
            cursor = conn.execute(
                "SELECT id, job_title, city, source, offer_type, radius, is_saved FROM search_history "
                "ORDER BY is_saved DESC, timestamp DESC LIMIT 20"
            )
            self._search_history_cache = cursor.fetchall()
            self._history_loaded = True
            conn.close()
            # Signal UI that data changed
            self.history_updated.emit()
        except Exception as e:
            logger.warning(f"Failed to refresh history cache: {e}")

    def get_search_history(self) -> list:
        """Return cached search history (loading once synchronously if needed)."""
        if not getattr(self, "_history_loaded", False):
            self._refresh_history_cache_sync()
        return list(self._search_history_cache)

    def toggle_saved(self, history_id: int) -> None:
        """Toggle is_saved for given history id in background."""
        from .db_worker import db_worker
        db_worker.submit(self._toggle_saved_sync, history_id)

    def _toggle_saved_sync(self, history_id: int) -> None:
        try:
            conn = self._get_db()
            cursor = conn.execute("SELECT is_saved FROM search_history WHERE id = ?", (history_id,))
            row = cursor.fetchone()
            if row:
                new_val = 0 if row[0] else 1
                with conn:
                    conn.execute("UPDATE search_history SET is_saved = ? WHERE id = ?", (new_val, history_id))
            conn.close()
            self._refresh_history_cache_sync()
        except Exception as e:
            logger.warning(f"Failed to toggle saved: {e}")

    def clear_unsaved_history(self) -> None:
        """Delete all unsaved search history entries in background."""
        from .db_worker import db_worker
        db_worker.submit(self._clear_unsaved_history_sync)

    def _clear_unsaved_history_sync(self) -> None:
        try:
            conn = self._get_db()
            with conn:
                conn.execute("DELETE FROM search_history WHERE is_saved = 0")
            conn.close()
            self._refresh_history_cache_sync()
        except Exception as e:
            logger.warning(f"Failed to clear history: {e}")

    def clear_search_history(self) -> None:
        """Delete all search history entries synchronously."""
        self._clear_search_history_sync()

    def _clear_search_history_sync(self) -> None:
        try:
            conn = self._get_db()
            with conn:
                conn.execute("DELETE FROM search_history")
            conn.close()
            self._refresh_history_cache_sync()
        except Exception as e:
            logger.warning(f"Failed to clear all history: {e}")

    def clear_cached_app_data(self) -> None:
        """Reset stale AppData settings/cache while preserving activation and trial state."""
        preserved = self._preserved_upgrade_state(self._settings)

        try:
            if self._settings_path.exists():
                self._settings_path.unlink()
        except Exception as e:
            logger.warning(f"Failed to remove cached settings file: {e}")

        self._settings = AppSettings(app_version=APP_VERSION, app_build=APP_BUILD)
        for key, value in preserved.items():
            setattr(self._settings, key, value)

        self._clear_search_history_sync()
        _clear_dir_contents(get_logs_dir())
        _clear_dir_contents(get_screenshots_dir())
        self._save_sync()

    def clear_cached_app_data_async(self) -> None:
        """Run AppData cleanup on the background DB worker."""
        from .db_worker import db_worker
        db_worker.submit(self._clear_cached_app_data_task)

    def _clear_cached_app_data_task(self) -> None:
        try:
            self.clear_cached_app_data()
            self.cache_cleanup_finished.emit(True, "")
        except Exception as e:
            logger.error(f"Cached AppData cleanup failed: {e}", exc_info=True)
            self.cache_cleanup_finished.emit(False, str(e))

    def reset(self) -> None:
        """Resets configurations to factory defaults, preserving trial usage tracking."""
        # Backup trial & one-time onboarding state
        scraps = self._settings.trial_scraps_count
        last_date = self._settings.trial_last_reset_date
        seen_tutorial = self._settings.has_seen_tutorial
        last_seen_ver = self._settings.last_seen_version
        seen_darija = self._settings.seen_darija_policy_v
        
        # Reset to new AppSettings instance
        self._settings = AppSettings(app_version=APP_VERSION, app_build=APP_BUILD)
        
        # Restore trial & onboarding state
        self._settings.trial_scraps_count = scraps
        self._settings.trial_last_reset_date = last_date
        self._settings.has_seen_tutorial = seen_tutorial
        self._settings.last_seen_version = last_seen_ver
        self._settings.seen_darija_policy_v = seen_darija
        
        self.save()


class _ConfigManagerProxy:
    """Thread/context-safe proxy routing config_manager calls to the active workspace."""

    def __init__(self, default: ConfigManager) -> None:
        object.__setattr__(self, "_default", default)

    def _active(self) -> ConfigManager:
        scoped = _WORKSPACE_CM.get()
        return scoped if scoped is not None else object.__getattribute__(self, "_default")

    def __getattr__(self, name: str) -> Any:
        return getattr(self._active(), name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self._active(), name, value)


# Global singleton access (scoped per-workspace inside workspace_context)
config_manager = _ConfigManagerProxy(ConfigManager())

# 1.5.3
