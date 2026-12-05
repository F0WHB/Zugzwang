"""
ZUGZWANG - Optional Cloud Storage Sync (Supabase Storage REST API)
Keeps user accounts, settings, SQLite databases, queues, and uploaded PDFs
persistent across ephemeral free hosts (Render Free, HF Spaces) with zero extra dependencies.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
import threading
import time
from typing import Any, Optional
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)


class CloudSyncManager:
    """Syncs local ZUGZWANG_DATA_DIR files to a private Supabase Storage bucket."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._pending_uploads: dict[str, Path] = {}
        self._pending_deletes: set[str] = set()
        self._wake_event = threading.Event()
        self._worker_started = False
        self._pulled_dir: Optional[str] = None
        self._idle_event = threading.Event()
        self._idle_event.set()

    def _config(self) -> tuple[str, str, str]:
        url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
        key = (
            os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
            or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        )
        bucket = os.environ.get("SUPABASE_BUCKET", "zugzwang-data").strip() or "zugzwang-data"
        return url, key, bucket

    @property
    def enabled(self) -> bool:
        url, key, _ = self._config()
        return bool(url and key)

    def _headers(self, key: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {key}",
            "apikey": key,
        }

    def _ensure_bucket(self, client: httpx.Client, url: str, key: str, bucket: str) -> None:
        hdrs = self._headers(key)
        resp = client.get(f"{url}/storage/v1/bucket/{quote(bucket, safe='')}", headers=hdrs)
        if resp.status_code == 200:
            return
        if resp.status_code in (400, 404):
            create_resp = client.post(
                f"{url}/storage/v1/bucket",
                headers={**hdrs, "Content-Type": "application/json"},
                json={"id": bucket, "name": bucket, "public": False},
            )
            if create_resp.status_code not in (200, 201, 409):
                logger.warning("Supabase bucket creation status %s: %s", create_resp.status_code, create_resp.text[:160])

    def _list_recursive(self, client: httpx.Client, url: str, key: str, bucket: str, prefix: str = "") -> list[str]:
        files: list[str] = []
        offset = 0
        hdrs = {**self._headers(key), "Content-Type": "application/json"}
        while True:
            resp = client.post(
                f"{url}/storage/v1/object/list/{quote(bucket, safe='')}",
                headers=hdrs,
                json={"prefix": prefix, "limit": 200, "offset": offset},
            )
            if resp.status_code != 200:
                break
            rows = resp.json()
            if not isinstance(rows, list) or not rows:
                break
            for item in rows:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name") or "").strip("/")
                if not name:
                    continue
                full = f"{prefix.strip('/')}/{name}".strip("/") if prefix else name
                if item.get("id") is None and item.get("metadata") is None:
                    # Folder entry
                    files.extend(self._list_recursive(client, url, key, bucket, full))
                else:
                    files.append(full)
            if len(rows) < 200:
                break
            offset += 200
        return files

    def pull_all(self, base_dir: Path, force: bool = False) -> int:
        if not self.enabled:
            return 0
        resolved = str(base_dir.resolve())
        with self._lock:
            if not force and self._pulled_dir == resolved:
                return 0
        url, key, bucket = self._config()
        base_dir.mkdir(parents=True, exist_ok=True)
        restored = 0
        try:
            with httpx.Client(timeout=20.0) as client:
                self._ensure_bucket(client, url, key, bucket)
                paths = self._list_recursive(client, url, key, bucket)
                hdrs = self._headers(key)
                for rel in paths:
                    safe_rel = rel.lstrip("/")
                    if ".." in Path(safe_rel).parts:
                        continue
                    target = (base_dir / safe_rel).resolve()
                    if not str(target).startswith(resolved):
                        continue
                    resp = client.get(
                        f"{url}/storage/v1/object/{quote(bucket, safe='')}/{quote(safe_rel, safe='/')}",
                        headers=hdrs,
                    )
                    if resp.status_code == 200:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(resp.content)
                        restored += 1
            with self._lock:
                self._pulled_dir = resolved
            if restored:
                logger.info("Restored %d file(s) from Supabase Storage", restored)
        except Exception as exc:
            logger.warning("Supabase pull_all failed: %s", exc)
        return restored

    def _upload_one(self, rel_path: str, file_path: Path) -> None:
        if not file_path.exists() or not file_path.is_file():
            return
        url, key, bucket = self._config()
        if not url or not key:
            return
        try:
            data = file_path.read_bytes()
            hdrs = {
                **self._headers(key),
                "x-upsert": "true",
                "Content-Type": "application/octet-stream",
            }
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    f"{url}/storage/v1/object/{quote(bucket, safe='')}/{quote(rel_path, safe='/')}",
                    headers=hdrs,
                    content=data,
                )
                if resp.status_code not in (200, 201):
                    logger.warning("Supabase upload failed (%s) HTTP %s: %s", rel_path, resp.status_code, resp.text[:140])
        except Exception as exc:
            logger.warning("Supabase upload error (%s): %s", rel_path, exc)

    def _delete_one(self, rel_path: str) -> None:
        url, key, bucket = self._config()
        if not url or not key:
            return
        try:
            hdrs = {**self._headers(key), "Content-Type": "application/json"}
            with httpx.Client(timeout=15.0) as client:
                client.request(
                    "DELETE",
                    f"{url}/storage/v1/object/{quote(bucket, safe='')}",
                    headers=hdrs,
                    json={"prefixes": [rel_path]},
                )
        except Exception as exc:
            logger.warning("Supabase delete error (%s): %s", rel_path, exc)

    def _ensure_worker(self) -> None:
        if self._worker_started:
            return
        self._worker_started = True
        t = threading.Thread(target=self._worker_loop, daemon=True, name="SupabaseSyncWorker")
        t.start()

    def _worker_loop(self) -> None:
        while True:
            self._wake_event.wait()
            time.sleep(0.35)
            with self._lock:
                self._wake_event.clear()
                uploads = dict(self._pending_uploads)
                deletes = set(self._pending_deletes)
                self._pending_uploads.clear()
                self._pending_deletes.clear()
                self._idle_event.clear()
            try:
                for rel in deletes:
                    self._delete_one(rel)
                for rel, fpath in uploads.items():
                    self._upload_one(rel, fpath)
            finally:
                with self._lock:
                    if not self._pending_uploads and not self._pending_deletes:
                        self._idle_event.set()

    def sync_file(self, file_path: Path, base_dir: Path, immediate: bool = False) -> None:
        if not self.enabled:
            return
        try:
            rel = file_path.resolve().relative_to(base_dir.resolve()).as_posix()
        except Exception:
            return
        if immediate:
            self._upload_one(rel, file_path)
            return
        with self._lock:
            self._pending_deletes.discard(rel)
            self._pending_uploads[rel] = file_path
            self._idle_event.clear()
            self._ensure_worker()
            self._wake_event.set()

    def delete_file(self, file_path: Path, base_dir: Path, immediate: bool = False) -> None:
        if not self.enabled:
            return
        try:
            rel = file_path.resolve().relative_to(base_dir.resolve()).as_posix()
        except Exception:
            return
        if immediate:
            self._delete_one(rel)
            return
        with self._lock:
            self._pending_uploads.pop(rel, None)
            self._pending_deletes.add(rel)
            self._idle_event.clear()
            self._ensure_worker()
            self._wake_event.set()

    def flush(self, timeout: float = 10.0) -> None:
        if not self.enabled:
            return
        self._wake_event.set()
        self._idle_event.wait(timeout=timeout)


_cloud_sync: Optional[CloudSyncManager] = None


def get_cloud_sync() -> CloudSyncManager:
    global _cloud_sync
    if _cloud_sync is None:
        _cloud_sync = CloudSyncManager()
    return _cloud_sync
