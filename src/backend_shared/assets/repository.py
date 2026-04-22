from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

from backend_shared.core.config import settings
from backend_shared.core.db import column_exists, connect_dict, index_exists, table_exists


class AssistantAssetsRepository:
    @staticmethod
    def _connect():
        return connect_dict(autocommit=False)

    @staticmethod
    def _column_exists(cur: Any, *, table: str, column: str) -> bool:
        return column_exists(cur, table=table, column=column)

    @staticmethod
    def _table_exists(cur: Any, *, table: str) -> bool:
        return table_exists(cur, table=table)

    @staticmethod
    def _index_exists(cur: Any, *, table: str, index_name: str) -> bool:
        return index_exists(cur, table=table, index_name=index_name)

    def ensure_schema(self) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tenants (
                        id BIGINT PRIMARY KEY AUTO_INCREMENT,
                        tenant_id VARCHAR(64) NOT NULL,
                        label VARCHAR(160) NOT NULL,
                        is_active BOOLEAN NOT NULL DEFAULT TRUE,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        UNIQUE KEY uq_tenants_tenant_id (tenant_id)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS assistants (
                        id BIGINT PRIMARY KEY AUTO_INCREMENT,
                        tenant_id VARCHAR(64) NOT NULL,
                        assistant_id VARCHAR(64) NOT NULL,
                        label VARCHAR(160) NOT NULL,
                        is_active BOOLEAN NOT NULL DEFAULT TRUE,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        UNIQUE KEY uq_assistants_scope (tenant_id, assistant_id)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS assistant_assets (
                        id BIGINT PRIMARY KEY AUTO_INCREMENT,
                        asset_id CHAR(32) NOT NULL,
                        tenant_id VARCHAR(64) NOT NULL,
                        assistant_id VARCHAR(64) NOT NULL,
                        asset_kind VARCHAR(64) NOT NULL,
                        storage_relpath VARCHAR(512) NOT NULL,
                        thumbnail_relpath VARCHAR(512) NULL,
                        poster_relpath VARCHAR(512) NULL,
                        mime_type VARCHAR(128) NULL,
                        title VARCHAR(255) NULL,
                        description TEXT NULL,
                        is_active BOOLEAN NOT NULL DEFAULT TRUE,
                        meta_json JSON NULL,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        UNIQUE KEY uq_assistant_assets_asset_id (asset_id),
                        UNIQUE KEY uq_assistant_assets_scope_path (tenant_id, assistant_id, storage_relpath),
                        KEY idx_assistant_assets_scope_kind (tenant_id, assistant_id, asset_kind, is_active)
                    )
                    """
                )
            conn.commit()
        finally:
            conn.close()

    def ensure_scope_columns(self) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                if self._column_exists(cur, table="gifts_catalog", column="luciana_photo_asset_id"):
                    if self._column_exists(cur, table="gifts_catalog", column="assistant_photo_asset_id"):
                        cur.execute(
                            """
                            UPDATE gifts_catalog
                            SET assistant_photo_asset_id = COALESCE(NULLIF(assistant_photo_asset_id, ''), luciana_photo_asset_id)
                            WHERE luciana_photo_asset_id IS NOT NULL AND luciana_photo_asset_id <> ''
                            """
                        )
                        cur.execute("ALTER TABLE gifts_catalog DROP COLUMN luciana_photo_asset_id")
                    else:
                        cur.execute(
                            "ALTER TABLE gifts_catalog CHANGE COLUMN luciana_photo_asset_id assistant_photo_asset_id CHAR(32) NULL"
                        )
                if self._column_exists(cur, table="gifts_catalog", column="luciana_video_asset_id"):
                    if self._column_exists(cur, table="gifts_catalog", column="assistant_video_asset_id"):
                        cur.execute(
                            """
                            UPDATE gifts_catalog
                            SET assistant_video_asset_id = COALESCE(NULLIF(assistant_video_asset_id, ''), luciana_video_asset_id)
                            WHERE luciana_video_asset_id IS NOT NULL AND luciana_video_asset_id <> ''
                            """
                        )
                        cur.execute("ALTER TABLE gifts_catalog DROP COLUMN luciana_video_asset_id")
                    else:
                        cur.execute(
                            "ALTER TABLE gifts_catalog CHANGE COLUMN luciana_video_asset_id assistant_video_asset_id CHAR(32) NULL"
                        )
            conn.commit()
        finally:
            conn.close()
        scope_tables = {
            "gifts_catalog": [
                ("tenant_id", f"ALTER TABLE gifts_catalog ADD COLUMN tenant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_tenant_id}' AFTER id"),
                ("assistant_id", f"ALTER TABLE gifts_catalog ADD COLUMN assistant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_assistant_id}' AFTER tenant_id"),
                ("gift_image_asset_id", "ALTER TABLE gifts_catalog ADD COLUMN gift_image_asset_id CHAR(32) NULL AFTER gift_image_file"),
                ("assistant_photo_asset_id", "ALTER TABLE gifts_catalog ADD COLUMN assistant_photo_asset_id CHAR(32) NULL AFTER assistant_photo_file"),
                ("assistant_video_asset_id", "ALTER TABLE gifts_catalog ADD COLUMN assistant_video_asset_id CHAR(32) NULL AFTER assistant_video_file"),
            ],
            "gifts_heart_packages": [
                ("tenant_id", f"ALTER TABLE gifts_heart_packages ADD COLUMN tenant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_tenant_id}' AFTER id"),
                ("assistant_id", f"ALTER TABLE gifts_heart_packages ADD COLUMN assistant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_assistant_id}' AFTER tenant_id"),
                ("cover_photo_asset_id", "ALTER TABLE gifts_heart_packages ADD COLUMN cover_photo_asset_id CHAR(32) NULL AFTER cover_photo_file"),
                ("cover_video_asset_id", "ALTER TABLE gifts_heart_packages ADD COLUMN cover_video_asset_id CHAR(32) NULL AFTER cover_video_file"),
                ("package_gift_asset_ids_json", "ALTER TABLE gifts_heart_packages ADD COLUMN package_gift_asset_ids_json JSON NULL AFTER package_gift_files_json"),
                ("package_photo_asset_ids_json", "ALTER TABLE gifts_heart_packages ADD COLUMN package_photo_asset_ids_json JSON NULL AFTER package_photo_files_json"),
                ("package_video_asset_ids_json", "ALTER TABLE gifts_heart_packages ADD COLUMN package_video_asset_ids_json JSON NULL AFTER package_video_files_json"),
            ],
            "gift_wallets": [
                ("tenant_id", f"ALTER TABLE gift_wallets ADD COLUMN tenant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_tenant_id}' AFTER user_id"),
                ("assistant_id", f"ALTER TABLE gift_wallets ADD COLUMN assistant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_assistant_id}' AFTER tenant_id"),
            ],
            "gift_wallet_transactions": [
                ("tenant_id", f"ALTER TABLE gift_wallet_transactions ADD COLUMN tenant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_tenant_id}' AFTER user_id"),
                ("assistant_id", f"ALTER TABLE gift_wallet_transactions ADD COLUMN assistant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_assistant_id}' AFTER tenant_id"),
            ],
            "gift_heart_topups": [
                ("tenant_id", f"ALTER TABLE gift_heart_topups ADD COLUMN tenant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_tenant_id}' AFTER user_id"),
                ("assistant_id", f"ALTER TABLE gift_heart_topups ADD COLUMN assistant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_assistant_id}' AFTER tenant_id"),
            ],
            "gift_purchases": [
                ("tenant_id", f"ALTER TABLE gift_purchases ADD COLUMN tenant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_tenant_id}' AFTER user_id"),
                ("assistant_id", f"ALTER TABLE gift_purchases ADD COLUMN assistant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_assistant_id}' AFTER tenant_id"),
            ],
            "gift_memory_events": [
                ("tenant_id", f"ALTER TABLE gift_memory_events ADD COLUMN tenant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_tenant_id}' AFTER user_id"),
                ("assistant_id", f"ALTER TABLE gift_memory_events ADD COLUMN assistant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_assistant_id}' AFTER tenant_id"),
            ],
            "gift_user_consumed_package_media": [
                ("tenant_id", f"ALTER TABLE gift_user_consumed_package_media ADD COLUMN tenant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_tenant_id}' AFTER user_id"),
                ("assistant_id", f"ALTER TABLE gift_user_consumed_package_media ADD COLUMN assistant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_assistant_id}' AFTER tenant_id"),
            ],
            "media_purchases": [
                ("tenant_id", f"ALTER TABLE media_purchases ADD COLUMN tenant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_tenant_id}' AFTER user_id"),
                ("assistant_id", f"ALTER TABLE media_purchases ADD COLUMN assistant_id VARCHAR(64) NOT NULL DEFAULT '{settings.default_assistant_id}' AFTER tenant_id"),
                ("file_ref", "ALTER TABLE media_purchases ADD COLUMN file_ref VARCHAR(255) NULL AFTER file_url"),
            ],
        }
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                for table, columns in scope_tables.items():
                    if not self._table_exists(cur, table=table):
                        continue
                    for column_name, statement in columns:
                        if not self._column_exists(cur, table=table, column=column_name):
                            cur.execute(statement)
                    if self._column_exists(cur, table=table, column="tenant_id"):
                        idx_name = f"idx_{table}_scope"
                        if not self._index_exists(cur, table=table, index_name=idx_name):
                            cur.execute(f"ALTER TABLE {table} ADD INDEX {idx_name} (tenant_id, assistant_id)")
                if self._table_exists(cur, table="media_purchases") and self._column_exists(cur, table="media_purchases", column="file_ref"):
                    cur.execute("UPDATE media_purchases SET file_ref = file_url WHERE (file_ref IS NULL OR file_ref = '')")
            conn.commit()
        finally:
            conn.close()

    def ensure_workspace(
        self,
        *,
        tenant_id: str,
        assistant_id: str,
        tenant_label: str,
        assistant_label: str,
    ) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tenants (tenant_id, label, is_active)
                    VALUES (%s, %s, TRUE)
                    ON DUPLICATE KEY UPDATE
                        label = VALUES(label),
                        is_active = TRUE,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (tenant_id, tenant_label),
                )
                cur.execute(
                    """
                    INSERT INTO assistants (tenant_id, assistant_id, label, is_active)
                    VALUES (%s, %s, %s, TRUE)
                    ON DUPLICATE KEY UPDATE
                        label = VALUES(label),
                        is_active = TRUE,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (tenant_id, assistant_id, assistant_label),
                )
            conn.commit()
        finally:
            conn.close()

    def upsert_asset(
        self,
        *,
        tenant_id: str,
        assistant_id: str,
        asset_kind: str,
        storage_relpath: str,
        thumbnail_relpath: str | None = None,
        poster_relpath: str | None = None,
        mime_type: str | None = None,
        title: str | None = None,
        description: str | None = None,
        is_active: bool = True,
        meta_json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        conn = self._connect()
        meta_payload = json.dumps(meta_json or {}, ensure_ascii=True)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT *
                    FROM assistant_assets
                    WHERE tenant_id = %s
                      AND assistant_id = %s
                      AND storage_relpath = %s
                    LIMIT 1
                    """,
                    (tenant_id, assistant_id, storage_relpath),
                )
                existing = cur.fetchone()
                if existing:
                    cur.execute(
                        """
                        UPDATE assistant_assets
                        SET asset_kind = %s,
                            thumbnail_relpath = %s,
                            poster_relpath = %s,
                            mime_type = %s,
                            title = %s,
                            description = %s,
                            is_active = %s,
                            meta_json = %s,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                        """,
                        (
                            asset_kind,
                            thumbnail_relpath,
                            poster_relpath,
                            mime_type,
                            title,
                            description,
                            bool(is_active),
                            meta_payload,
                            int(existing["id"]),
                        ),
                    )
                    asset_id = str(existing["asset_id"])
                else:
                    asset_id = uuid4().hex
                    cur.execute(
                        """
                        INSERT INTO assistant_assets (
                            asset_id,
                            tenant_id,
                            assistant_id,
                            asset_kind,
                            storage_relpath,
                            thumbnail_relpath,
                            poster_relpath,
                            mime_type,
                            title,
                            description,
                            is_active,
                            meta_json
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            asset_id,
                            tenant_id,
                            assistant_id,
                            asset_kind,
                            storage_relpath,
                            thumbnail_relpath,
                            poster_relpath,
                            mime_type,
                            title,
                            description,
                            bool(is_active),
                            meta_payload,
                        ),
                    )
            conn.commit()
        finally:
            conn.close()
        return self.get_asset(asset_id=asset_id) or {}

    def get_asset(self, *, asset_id: str) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT *
                    FROM assistant_assets
                    WHERE asset_id = %s
                    LIMIT 1
                    """,
                    (asset_id,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                return row
        finally:
            conn.close()

    def get_asset_by_scope_path(
        self,
        *,
        tenant_id: str,
        assistant_id: str,
        storage_relpath: str,
    ) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT *
                    FROM assistant_assets
                    WHERE tenant_id = %s
                      AND assistant_id = %s
                      AND storage_relpath = %s
                    LIMIT 1
                    """,
                    (tenant_id, assistant_id, storage_relpath),
                )
                row = cur.fetchone()
                if not row:
                    return None
                return row
        finally:
            conn.close()

    def list_assets_by_scope(
        self,
        *,
        tenant_id: str,
        assistant_id: str,
    ) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT *
                    FROM assistant_assets
                    WHERE tenant_id = %s
                      AND assistant_id = %s
                    """,
                    (tenant_id, assistant_id),
                )
                rows = cur.fetchall() or []
                return list(rows)
        finally:
            conn.close()


assistant_assets_repository = AssistantAssetsRepository()

