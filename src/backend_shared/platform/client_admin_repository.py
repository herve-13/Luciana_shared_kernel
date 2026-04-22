from __future__ import annotations

import json
from typing import Any

from backend_shared.core.db import connect_dict


class ClientAdminRepository:
    def _connect(self):
        return connect_dict(autocommit=True)

    def ensure_schema(self) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS client_admin_accounts (
                        admin_id BIGINT NOT NULL AUTO_INCREMENT,
                        tenant_id VARCHAR(64) NOT NULL,
                        username VARCHAR(64) NOT NULL,
                        email VARCHAR(160) NULL,
                        display_name VARCHAR(128) NOT NULL,
                        password_hash VARCHAR(255) NOT NULL,
                        status VARCHAR(16) NOT NULL DEFAULT 'active',
                        is_primary TINYINT(1) NOT NULL DEFAULT 0,
                        meta_json JSON NULL,
                        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        last_login_at TIMESTAMP NULL DEFAULT NULL,
                        deleted_at TIMESTAMP NULL DEFAULT NULL,
                        PRIMARY KEY (admin_id),
                        UNIQUE KEY uq_client_admin_username (username),
                        UNIQUE KEY uq_client_admin_email (email),
                        KEY idx_client_admin_tenant_status (tenant_id, status, updated_at),
                        KEY idx_client_admin_tenant_primary (tenant_id, is_primary, updated_at)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    """
                )
        finally:
            conn.close()

    @staticmethod
    def _resolve_tenant_id(tenant_id: str | None = None) -> str:
        resolved = str(tenant_id or "").strip()
        if not resolved:
            raise ValueError("tenant_id is required")
        return resolved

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
        normalized.pop("password_hash", None)
        return normalized

    def find_by_username(self, username: str) -> dict[str, Any] | None:
        row = self.get_auth_record_by_username(username)
        return self._normalize_row(row)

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
                    FROM client_admin_accounts
                    WHERE username=%s AND deleted_at IS NULL
                    LIMIT 1
                    """,
                    (clean_username,),
                )
                row = cursor.fetchone()
        finally:
            conn.close()
        if not row:
            return None
        normalized = dict(row)
        normalized["meta_json"] = self._parse_json(normalized.get("meta_json"))
        return normalized

    def create_client_admin(
        self,
        *,
        tenant_id: str,
        username: str,
        email: str | None,
        display_name: str,
        password_hash: str,
        status: str = "active",
        is_primary: bool = True,
        meta_json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        resolved_tenant_id = self._resolve_tenant_id(tenant_id)
        clean_username = str(username or "").strip().lower()
        if not clean_username:
            raise ValueError("username is required")
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                if is_primary:
                    cursor.execute(
                        """
                        UPDATE client_admin_accounts
                        SET is_primary=0
                        WHERE tenant_id=%s AND deleted_at IS NULL
                        """,
                        (resolved_tenant_id,),
                    )
                cursor.execute(
                    """
                    INSERT INTO client_admin_accounts (
                        tenant_id,
                        username,
                        email,
                        display_name,
                        password_hash,
                        status,
                        is_primary,
                        meta_json
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        resolved_tenant_id,
                        clean_username,
                        str(email or "").strip().lower() or None,
                        str(display_name or clean_username).strip() or clean_username,
                        str(password_hash or "").strip(),
                        str(status or "active").strip() or "active",
                        1 if is_primary else 0,
                        json.dumps(meta_json or {}, ensure_ascii=False),
                    ),
                )
                admin_id = int(cursor.lastrowid or 0)
        finally:
            conn.close()
        return self.get_client_admin(tenant_id=resolved_tenant_id, admin_id=admin_id) or {}

    def get_client_admin(self, *, tenant_id: str, admin_id: int) -> dict[str, Any] | None:
        resolved_tenant_id = self._resolve_tenant_id(tenant_id)
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM client_admin_accounts
                    WHERE tenant_id=%s AND admin_id=%s AND deleted_at IS NULL
                    LIMIT 1
                    """,
                    (resolved_tenant_id, int(admin_id)),
                )
                row = cursor.fetchone()
        finally:
            conn.close()
        return self._normalize_row(row)

    def list_client_admins(self, *, tenant_id: str) -> list[dict[str, Any]]:
        resolved_tenant_id = self._resolve_tenant_id(tenant_id)
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM client_admin_accounts
                    WHERE tenant_id=%s AND deleted_at IS NULL
                    ORDER BY is_primary DESC, created_at ASC
                    """,
                    (resolved_tenant_id,),
                )
                rows = cursor.fetchall() or []
        finally:
            conn.close()
        return [self._normalize_row(row) or {} for row in rows]

    def count_client_admins(self, *, tenant_id: str) -> int:
        resolved_tenant_id = self._resolve_tenant_id(tenant_id)
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COUNT(*) AS total
                    FROM client_admin_accounts
                    WHERE tenant_id=%s AND deleted_at IS NULL
                    """,
                    (resolved_tenant_id,),
                )
                row = cursor.fetchone() or {}
        finally:
            conn.close()
        return int(row.get("total") or 0)

    def get_primary_client_admin(self, *, tenant_id: str) -> dict[str, Any] | None:
        resolved_tenant_id = self._resolve_tenant_id(tenant_id)
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM client_admin_accounts
                    WHERE tenant_id=%s AND deleted_at IS NULL
                    ORDER BY is_primary DESC, created_at ASC
                    LIMIT 1
                    """,
                    (resolved_tenant_id,),
                )
                row = cursor.fetchone()
        finally:
            conn.close()
        return self._normalize_row(row)

    def update_client_admin(
        self,
        *,
        tenant_id: str,
        admin_id: int,
        status: str | None = None,
        display_name: str | None = None,
        email: str | None = None,
        is_primary: bool | None = None,
        meta_json: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        resolved_tenant_id = self._resolve_tenant_id(tenant_id)
        existing = self.get_client_admin(tenant_id=resolved_tenant_id, admin_id=admin_id)
        if not existing:
            return None
        updates: list[str] = []
        values: list[Any] = []
        if status is not None:
            updates.append("status=%s")
            values.append(str(status).strip() or "active")
        if display_name is not None:
            updates.append("display_name=%s")
            values.append(str(display_name).strip() or str(existing.get("display_name") or ""))
        if email is not None:
            updates.append("email=%s")
            values.append(str(email).strip().lower() or None)
        if is_primary is not None:
            conn = self._connect()
            try:
                with conn.cursor() as cursor:
                    if is_primary:
                        cursor.execute(
                            """
                            UPDATE client_admin_accounts
                            SET is_primary=0
                            WHERE tenant_id=%s AND deleted_at IS NULL
                            """,
                            (resolved_tenant_id,),
                        )
                    updates.append("is_primary=%s")
                    values.append(1 if is_primary else 0)
                    if meta_json is not None:
                        merged_meta = dict(existing.get("meta_json") or {})
                        merged_meta.update(meta_json)
                        updates.append("meta_json=%s")
                        values.append(json.dumps(merged_meta, ensure_ascii=False))
                    if not updates:
                        return existing
                    values.extend([resolved_tenant_id, int(admin_id)])
                    cursor.execute(
                        f"""
                        UPDATE client_admin_accounts
                        SET {", ".join(updates)}
                        WHERE tenant_id=%s AND admin_id=%s AND deleted_at IS NULL
                        """,
                        values,
                    )
            finally:
                conn.close()
            return self.get_client_admin(tenant_id=resolved_tenant_id, admin_id=admin_id)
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
                values.extend([resolved_tenant_id, int(admin_id)])
                cursor.execute(
                    f"""
                    UPDATE client_admin_accounts
                    SET {", ".join(updates)}
                    WHERE tenant_id=%s AND admin_id=%s AND deleted_at IS NULL
                    """,
                    values,
                )
        finally:
            conn.close()
        return self.get_client_admin(tenant_id=resolved_tenant_id, admin_id=admin_id)


client_admin_repository = ClientAdminRepository()
