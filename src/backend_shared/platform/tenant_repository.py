from __future__ import annotations

import json
from typing import Any

from backend_shared.core.db import column_exists, connect_dict, index_exists


class TenantRepository:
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
        conn = connect_dict(autocommit=True)
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tenants (
                        id BIGINT NOT NULL AUTO_INCREMENT,
                        tenant_id VARCHAR(64) NOT NULL,
                        label VARCHAR(128) NOT NULL DEFAULT 'Client',
                        name VARCHAR(128) NOT NULL,
                        description TEXT NULL,
                        status VARCHAR(16) NOT NULL DEFAULT 'active',
                        meta_json JSON NULL,
                        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        deleted_at TIMESTAMP NULL DEFAULT NULL,
                        PRIMARY KEY (id),
                        UNIQUE KEY uq_tenant_id (tenant_id),
                        KEY idx_tenant_status (status, updated_at)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    """
                )
                # Upgrade older minimal office/assets table shape if needed.
                upgrades = (
                    ("label", "ALTER TABLE tenants ADD COLUMN label VARCHAR(128) NOT NULL DEFAULT 'Client' AFTER tenant_id"),
                    ("name", "ALTER TABLE tenants ADD COLUMN name VARCHAR(128) NOT NULL DEFAULT 'Client' AFTER label"),
                    ("description", "ALTER TABLE tenants ADD COLUMN description TEXT NULL AFTER name"),
                    ("status", "ALTER TABLE tenants ADD COLUMN status VARCHAR(16) NOT NULL DEFAULT 'active' AFTER description"),
                    ("meta_json", "ALTER TABLE tenants ADD COLUMN meta_json JSON NULL AFTER status"),
                    ("created_at", "ALTER TABLE tenants ADD COLUMN created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP"),
                    ("updated_at", "ALTER TABLE tenants ADD COLUMN updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
                    ("deleted_at", "ALTER TABLE tenants ADD COLUMN deleted_at TIMESTAMP NULL DEFAULT NULL"),
                )
                for column_name, ddl in upgrades:
                    if not column_exists(cursor, table="tenants", column=column_name):
                        cursor.execute(ddl)
                if not index_exists(cursor, table="tenants", index_name="idx_tenant_status"):
                    cursor.execute("ALTER TABLE tenants ADD INDEX idx_tenant_status (status, updated_at)")
        finally:
            conn.close()

    def _normalize_row(self, row: dict[str, Any] | None) -> dict[str, Any] | None:
        if not row:
            return None
        normalized = dict(row)
        normalized["meta_json"] = self._parse_json(normalized.get("meta_json"))
        return normalized

    def get_tenant(self, tenant_id: str) -> dict[str, Any] | None:
        clean_tenant_id = str(tenant_id or "").strip()
        if not clean_tenant_id:
            return None
        conn = connect_dict(autocommit=True)
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT tenant_id, label, name, description, status, meta_json, created_at, updated_at
                    FROM tenants
                    WHERE tenant_id=%s AND deleted_at IS NULL
                    LIMIT 1
                    """,
                    (clean_tenant_id,),
                )
                row = cursor.fetchone()
        finally:
            conn.close()
        return self._normalize_row(row)

    def list_tenants(self, *, status: str | None = None, limit: int = 200, offset: int = 0) -> list[dict[str, Any]]:
        conn = connect_dict(autocommit=True)
        clauses = ["deleted_at IS NULL"]
        params: list[Any] = []
        clean_status = str(status or "").strip()
        if clean_status:
            clauses.append("status=%s")
            params.append(clean_status)
        params.extend([max(1, min(int(limit or 200), 500)), max(0, int(offset or 0))])
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    f"""
                    SELECT tenant_id, label, name, description, status, meta_json, created_at, updated_at
                    FROM tenants
                    WHERE {' AND '.join(clauses)}
                    ORDER BY updated_at DESC, tenant_id ASC
                    LIMIT %s OFFSET %s
                    """,
                    params,
                )
                rows = cursor.fetchall() or []
        finally:
            conn.close()
        return [self._normalize_row(row) or {} for row in rows]

    def create_tenant(
        self,
        *,
        tenant_id: str,
        name: str,
        description: str | None = None,
        status: str = "active",
        meta_json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        clean_tenant_id = str(tenant_id or "").strip()
        clean_name = str(name or "").strip()
        if not clean_tenant_id:
            raise ValueError("tenant_id is required")
        if not clean_name:
            raise ValueError("name is required")
        conn = connect_dict(autocommit=True)
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO tenants (tenant_id, label, name, description, status, meta_json)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        clean_tenant_id,
                        clean_name,
                        clean_name,
                        description,
                        str(status or "active").strip() or "active",
                        json.dumps(meta_json or {}, ensure_ascii=False),
                    ),
                )
        finally:
            conn.close()
        created = self.get_tenant(clean_tenant_id)
        return created or {}

    def update_tenant(
        self,
        *,
        tenant_id: str,
        name: str | None = None,
        description: str | None = None,
        status: str | None = None,
        meta_json: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        current = self.get_tenant(tenant_id)
        if not current:
            return None
        updates: list[str] = []
        values: list[Any] = []
        if name is not None:
            clean_name = str(name).strip()
            updates.extend(["name=%s", "label=%s"])
            values.extend([clean_name or str(current.get("name") or tenant_id), clean_name or str(current.get("label") or tenant_id)])
        if description is not None:
            updates.append("description=%s")
            values.append(description)
        if status is not None:
            updates.append("status=%s")
            values.append(str(status).strip() or "active")
        if meta_json is not None:
            updates.append("meta_json=%s")
            values.append(json.dumps(meta_json, ensure_ascii=False))
        if not updates:
            return current
        values.append(str(tenant_id or "").strip())
        conn = connect_dict(autocommit=True)
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    f"""
                    UPDATE tenants
                    SET {', '.join(updates)}
                    WHERE tenant_id=%s AND deleted_at IS NULL
                    """,
                    values,
                )
        finally:
            conn.close()
        return self.get_tenant(tenant_id)


tenant_repository = TenantRepository()
