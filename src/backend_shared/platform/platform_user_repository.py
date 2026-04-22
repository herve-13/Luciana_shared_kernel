from __future__ import annotations

import json
from typing import Any

from backend_shared.core.db import connect_dict


class PlatformUserRepository:
    def _connect(self):
        return connect_dict(autocommit=True)

    @staticmethod
    def _parse_json(value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return dict(value)
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except Exception:
                return {}
            if isinstance(parsed, dict):
                return parsed
        return {}

    def _normalize_row(self, row: dict[str, Any] | None) -> dict[str, Any] | None:
        if not row:
            return None
        normalized = dict(row)
        normalized["meta_json"] = self._parse_json(normalized.get("meta_json"))
        return normalized

    def ensure_schema(self) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS platform_user_accounts (
                        platform_user_id VARCHAR(64) NOT NULL,
                        username VARCHAR(64) NOT NULL,
                        email VARCHAR(160) NULL,
                        display_name VARCHAR(128) NOT NULL,
                        password_hash VARCHAR(255) NOT NULL,
                        status VARCHAR(16) NOT NULL DEFAULT 'active',
                        meta_json JSON NULL,
                        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        last_login_at TIMESTAMP NULL DEFAULT NULL,
                        deleted_at TIMESTAMP NULL DEFAULT NULL,
                        PRIMARY KEY (platform_user_id),
                        UNIQUE KEY uq_platform_user_username (username),
                        UNIQUE KEY uq_platform_user_email (email),
                        KEY idx_platform_user_status (status, updated_at)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    """
                )
        finally:
            conn.close()

    def get_auth_record_by_username(self, username: str) -> dict[str, Any] | None:
        clean_username = str(username or "").strip().lower()
        if not clean_username:
            return None
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM platform_user_accounts
                    WHERE username=%s AND deleted_at IS NULL
                    LIMIT 1
                    """,
                    (clean_username,),
                )
                row = cursor.fetchone()
        finally:
            conn.close()
        return self._normalize_row(row)

    def get_platform_user(self, platform_user_id: str) -> dict[str, Any] | None:
        clean_user_id = str(platform_user_id or "").strip()
        if not clean_user_id:
            return None
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM platform_user_accounts
                    WHERE platform_user_id=%s AND deleted_at IS NULL
                    LIMIT 1
                    """,
                    (clean_user_id,),
                )
                row = cursor.fetchone()
        finally:
            conn.close()
        return self._normalize_row(row)

    def create_platform_user(
        self,
        *,
        platform_user_id: str,
        username: str,
        email: str | None,
        display_name: str,
        password_hash: str,
        status: str = "active",
        meta_json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        clean_user_id = str(platform_user_id or "").strip()
        clean_username = str(username or "").strip().lower()
        if not clean_user_id:
            raise ValueError("platform_user_id is required")
        if not clean_username:
            raise ValueError("username is required")
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO platform_user_accounts (
                        platform_user_id,
                        username,
                        email,
                        display_name,
                        password_hash,
                        status,
                        meta_json
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        clean_user_id,
                        clean_username,
                        str(email or "").strip().lower() or None,
                        str(display_name or clean_username).strip() or clean_username,
                        str(password_hash or "").strip(),
                        str(status or "active").strip() or "active",
                        json.dumps(meta_json or {}, ensure_ascii=False),
                    ),
                )
        finally:
            conn.close()
        return self.get_platform_user(clean_user_id) or {}

    def update_platform_user(
        self,
        *,
        platform_user_id: str,
        display_name: str | None = None,
        email: str | None = None,
        password_hash: str | None = None,
        status: str | None = None,
        meta_json: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        clean_user_id = str(platform_user_id or "").strip()
        if not clean_user_id:
            raise ValueError("platform_user_id is required")
        existing = self.get_platform_user(clean_user_id)
        if not existing:
            return None
        updates: list[str] = []
        values: list[Any] = []
        if display_name is not None:
            updates.append("display_name=%s")
            values.append(str(display_name).strip() or str(existing.get("display_name") or clean_user_id))
        if email is not None:
            updates.append("email=%s")
            values.append(str(email).strip().lower() or None)
        if password_hash is not None:
            updates.append("password_hash=%s")
            values.append(str(password_hash).strip())
        if status is not None:
            updates.append("status=%s")
            values.append(str(status).strip() or "active")
        if meta_json is not None:
            merged_meta = dict(existing.get("meta_json") or {})
            merged_meta.update(meta_json)
            updates.append("meta_json=%s")
            values.append(json.dumps(merged_meta, ensure_ascii=False))
        if not updates:
            return existing
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                values.append(clean_user_id)
                cursor.execute(
                    f"""
                    UPDATE platform_user_accounts
                    SET {", ".join(updates)}
                    WHERE platform_user_id=%s AND deleted_at IS NULL
                    """,
                    values,
                )
        finally:
            conn.close()
        return self.get_platform_user(clean_user_id)

    def touch_last_login(self, *, platform_user_id: str) -> None:
        clean_user_id = str(platform_user_id or "").strip()
        if not clean_user_id:
            return
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE platform_user_accounts
                    SET last_login_at=CURRENT_TIMESTAMP
                    WHERE platform_user_id=%s AND deleted_at IS NULL
                    """,
                    (clean_user_id,),
                )
        finally:
            conn.close()


platform_user_repository = PlatformUserRepository()
