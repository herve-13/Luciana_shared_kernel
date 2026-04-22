from __future__ import annotations

import json
from typing import Any

from backend_shared.core.db import column_exists, connect_dict, index_exists


class AssistantConfigurationRepository:
    def _connect(self):
        return connect_dict(autocommit=True)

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

    def ensure_schema(self) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS assistants (
                        id BIGINT NOT NULL AUTO_INCREMENT,
                        tenant_id VARCHAR(64) NOT NULL,
                        assistant_id VARCHAR(64) NOT NULL,
                        character_id VARCHAR(64) NULL,
                        label VARCHAR(128) NOT NULL DEFAULT 'Assistant',
                        name VARCHAR(128) NOT NULL,
                        description TEXT NULL,
                        status VARCHAR(16) NOT NULL DEFAULT 'active',
                        config_json JSON NULL,
                        meta_json JSON NULL,
                        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        deleted_at TIMESTAMP NULL DEFAULT NULL,
                        PRIMARY KEY (id),
                        UNIQUE KEY uq_tenant_assistant (tenant_id, assistant_id),
                        KEY idx_assistant_tenant_status (tenant_id, status, updated_at)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    """
                )
                upgrades = (
                    ("character_id", "ALTER TABLE assistants ADD COLUMN character_id VARCHAR(64) NULL AFTER assistant_id"),
                    ("label", "ALTER TABLE assistants ADD COLUMN label VARCHAR(128) NOT NULL DEFAULT 'Assistant' AFTER character_id"),
                    ("name", "ALTER TABLE assistants ADD COLUMN name VARCHAR(128) NOT NULL DEFAULT 'Assistant' AFTER label"),
                    ("description", "ALTER TABLE assistants ADD COLUMN description TEXT NULL AFTER name"),
                    ("status", "ALTER TABLE assistants ADD COLUMN status VARCHAR(16) NOT NULL DEFAULT 'active' AFTER description"),
                    ("config_json", "ALTER TABLE assistants ADD COLUMN config_json JSON NULL AFTER status"),
                    ("meta_json", "ALTER TABLE assistants ADD COLUMN meta_json JSON NULL AFTER status"),
                    ("created_at", "ALTER TABLE assistants ADD COLUMN created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP"),
                    ("updated_at", "ALTER TABLE assistants ADD COLUMN updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
                    ("deleted_at", "ALTER TABLE assistants ADD COLUMN deleted_at TIMESTAMP NULL DEFAULT NULL"),
                )
                for column_name, ddl in upgrades:
                    if not column_exists(cursor, table="assistants", column=column_name):
                        cursor.execute(ddl)
                if not index_exists(cursor, table="assistants", index_name="idx_assistant_tenant_status"):
                    cursor.execute("ALTER TABLE assistants ADD INDEX idx_assistant_tenant_status (tenant_id, status, updated_at)")
        finally:
            conn.close()

    def get_assistant_row(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
    ) -> dict[str, Any] | None:
        resolved_tenant_id = self._resolve_tenant_id(tenant_id)
        clean_assistant_id = str(assistant_id or "").strip()
        if not clean_assistant_id:
            raise ValueError("assistant_id is required")
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT tenant_id, assistant_id, name, description, status, config_json, meta_json, created_at, updated_at
                    FROM assistants
                    WHERE tenant_id=%s AND assistant_id=%s AND deleted_at IS NULL
                    LIMIT 1
                    """,
                    (resolved_tenant_id, clean_assistant_id),
                )
                row = cursor.fetchone()
        finally:
            conn.close()
        if not row:
            return None
        row = dict(row)
        row["config_json"] = self._parse_json(row.get("config_json"))
        row["meta_json"] = self._parse_json(row.get("meta_json"))
        return row

    def list_assistants(
        self,
        *,
        tenant_id: str | None = None,
        status: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        conn = self._connect()
        clauses = ["deleted_at IS NULL"]
        params: list[Any] = []
        resolved_tenant_id = str(tenant_id or "").strip()
        if resolved_tenant_id:
            clauses.append("tenant_id=%s")
            params.append(resolved_tenant_id)
        clean_status = str(status or "").strip()
        if clean_status:
            clauses.append("status=%s")
            params.append(clean_status)
        params.extend([max(1, min(int(limit or 200), 500)), max(0, int(offset or 0))])
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    f"""
                    SELECT tenant_id, assistant_id, name, description, status, config_json, meta_json, created_at, updated_at
                    FROM assistants
                    WHERE {' AND '.join(clauses)}
                    ORDER BY updated_at DESC, assistant_id ASC
                    LIMIT %s OFFSET %s
                    """,
                    params,
                )
                rows = cursor.fetchall() or []
        finally:
            conn.close()
        normalized: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["config_json"] = self._parse_json(item.get("config_json"))
            item["meta_json"] = self._parse_json(item.get("meta_json"))
            normalized.append(item)
        return normalized

    def create_assistant(
        self,
        *,
        tenant_id: str,
        assistant_id: str,
        name: str,
        description: str | None = None,
        status: str = "active",
        config_json: dict[str, Any] | None = None,
        meta_json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        resolved_tenant_id = self._resolve_tenant_id(tenant_id)
        clean_assistant_id = str(assistant_id or "").strip().lower()
        clean_name = str(name or "").strip()
        if not clean_assistant_id:
            raise ValueError("assistant_id is required")
        if not clean_name:
            raise ValueError("name is required")
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO assistants (tenant_id, assistant_id, label, name, description, status, config_json, meta_json)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        resolved_tenant_id,
                        clean_assistant_id,
                        clean_name,
                        clean_name,
                        description,
                        str(status or "active").strip() or "active",
                        json.dumps(config_json or {}, ensure_ascii=False),
                        json.dumps(meta_json or {}, ensure_ascii=False),
                    ),
                )
        finally:
            conn.close()
        return self.get_assistant_row(tenant_id=resolved_tenant_id, assistant_id=clean_assistant_id) or {}

    def update_assistant(
        self,
        *,
        tenant_id: str,
        assistant_id: str,
        name: str | None = None,
        description: str | None = None,
        status: str | None = None,
        config_json: dict[str, Any] | None = None,
        meta_json: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        existing = self.get_assistant_row(tenant_id=tenant_id, assistant_id=assistant_id)
        if not existing:
            return None
        updates: list[str] = []
        values: list[Any] = []
        if name is not None:
            clean_name = str(name).strip()
            label = clean_name or str(existing.get("name") or assistant_id)
            updates.extend(["name=%s", "label=%s"])
            values.extend([label, label])
        if description is not None:
            updates.append("description=%s")
            values.append(description)
        if status is not None:
            updates.append("status=%s")
            values.append(str(status).strip() or "active")
        if config_json is not None:
            updates.append("config_json=%s")
            values.append(json.dumps(config_json, ensure_ascii=False))
        if meta_json is not None:
            updates.append("meta_json=%s")
            values.append(json.dumps(meta_json, ensure_ascii=False))
        if not updates:
            return existing
        resolved_tenant_id = self._resolve_tenant_id(tenant_id)
        clean_assistant_id = str(assistant_id or "").strip().lower()
        values.extend([resolved_tenant_id, clean_assistant_id])
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    f"""
                    UPDATE assistants
                    SET {', '.join(updates)}
                    WHERE tenant_id=%s AND assistant_id=%s AND deleted_at IS NULL
                    """,
                    values,
                )
        finally:
            conn.close()
        return self.get_assistant_row(tenant_id=resolved_tenant_id, assistant_id=clean_assistant_id)

    def update_assistant_meta_json(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
        meta_json: dict[str, Any],
    ) -> dict[str, Any] | None:
        resolved_tenant_id = self._resolve_tenant_id(tenant_id)
        clean_assistant_id = str(assistant_id or "").strip()
        if not clean_assistant_id:
            raise ValueError("assistant_id is required")
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE assistants
                    SET meta_json=%s
                    WHERE tenant_id=%s AND assistant_id=%s AND deleted_at IS NULL
                    """,
                    (json.dumps(meta_json, ensure_ascii=False), resolved_tenant_id, clean_assistant_id),
                )
                if int(cursor.rowcount or 0) <= 0:
                    return None
        finally:
            conn.close()
        return self.get_assistant_row(tenant_id=resolved_tenant_id, assistant_id=clean_assistant_id)

    def update_assistant_config_json(
        self,
        *,
        tenant_id: str | None = None,
        assistant_id: str,
        config_json: dict[str, Any],
    ) -> dict[str, Any] | None:
        resolved_tenant_id = self._resolve_tenant_id(tenant_id)
        clean_assistant_id = str(assistant_id or "").strip()
        if not clean_assistant_id:
            raise ValueError("assistant_id is required")
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE assistants
                    SET config_json=%s
                    WHERE tenant_id=%s AND assistant_id=%s AND deleted_at IS NULL
                    """,
                    (json.dumps(config_json, ensure_ascii=False), resolved_tenant_id, clean_assistant_id),
                )
                if int(cursor.rowcount or 0) <= 0:
                    return None
        finally:
            conn.close()
        return self.get_assistant_row(tenant_id=resolved_tenant_id, assistant_id=clean_assistant_id)


assistant_configuration_repository = AssistantConfigurationRepository()
