from __future__ import annotations

import json
from typing import Any

from backend_shared.core.config import settings


def _connect():
    try:
        import pymysql  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("pymysql is required for schema cutover.") from exc

    return pymysql.connect(
        host=settings.memory_db_host,
        port=int(settings.memory_db_port),
        user=settings.memory_db_user,
        password=settings.memory_db_password,
        database=settings.memory_db_name,
        charset="utf8mb4",
        autocommit=False,
        connect_timeout=int(settings.memory_db_connect_timeout),
        cursorclass=pymysql.cursors.DictCursor,
    )


def _table_exists(cur: Any, *, table: str) -> bool:
    cur.execute(
        """
        SELECT 1
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
        LIMIT 1
        """,
        (table,),
    )
    return bool(cur.fetchone())


def _column_exists(cur: Any, *, table: str, column: str) -> bool:
    cur.execute(
        """
        SELECT 1
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
          AND COLUMN_NAME = %s
        LIMIT 1
        """,
        (table, column),
    )
    return bool(cur.fetchone())


def _index_exists(cur: Any, *, table: str, index_name: str) -> bool:
    cur.execute(
        """
        SELECT 1
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
          AND INDEX_NAME = %s
        LIMIT 1
        """,
        (table, index_name),
    )
    return bool(cur.fetchone())


def _list_indexes(cur: Any, *, table: str) -> dict[str, list[str]]:
    cur.execute(
        """
        SELECT INDEX_NAME, COLUMN_NAME, SEQ_IN_INDEX
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
        ORDER BY INDEX_NAME, SEQ_IN_INDEX
        """,
        (table,),
    )
    indexes: dict[str, list[str]] = {}
    for row in cur.fetchall() or []:
        index_name = str(row.get("INDEX_NAME") or "")
        column_name = str(row.get("COLUMN_NAME") or "")
        if not index_name or not column_name:
            continue
        indexes.setdefault(index_name, []).append(column_name)
    return indexes


def _drop_indexes_using_column(cur: Any, *, table: str, column: str) -> None:
    for index_name, columns in _list_indexes(cur, table=table).items():
        if index_name == "PRIMARY":
            continue
        if column in columns:
            cur.execute(f"ALTER TABLE `{table}` DROP INDEX `{index_name}`")


def _change_or_drop_assistant_column(
    cur: Any,
    *,
    table: str,
    column_type_sql: str,
) -> None:
    old_column = "character" + "_id"
    if not _table_exists(cur, table=table):
        return
    has_old = _column_exists(cur, table=table, column=old_column)
    has_new = _column_exists(cur, table=table, column="assistant_id")
    if not has_old:
        return
    if has_new:
        _drop_indexes_using_column(cur, table=table, column=old_column)
        cur.execute(f"ALTER TABLE `{table}` DROP COLUMN `{old_column}`")
        return
    cur.execute(
        f"ALTER TABLE `{table}` CHANGE COLUMN `{old_column}` `assistant_id` {column_type_sql}"
    )


def _ensure_relationship_scope(cur: Any) -> None:
    table = "user_relationship_states"
    if not _table_exists(cur, table=table):
        return
    stale_name = "uq_user_" + "character"
    if _index_exists(cur, table=table, index_name=stale_name):
        cur.execute(f"ALTER TABLE `{table}` DROP INDEX `{stale_name}`")
    if not _index_exists(cur, table=table, index_name="uq_user_assistant"):
        cur.execute(
            f"ALTER TABLE `{table}` ADD UNIQUE KEY `uq_user_assistant` (`user_id`, `assistant_id`)"
        )


def _canonical_ref_from_storage_relpath(storage_relpath: str) -> str | None:
    raw = str(storage_relpath or "").replace("\\", "/").strip("/")
    if not raw:
        return None
    if raw.startswith("source/photo/"):
        return raw
    if raw.startswith("source/video/"):
        return raw
    if raw.startswith("source/gift/"):
        return "source_gift/" + raw[len("source/gift/"):]
    if raw.startswith("source/package/"):
        return "pack_cover_photo/" + raw[len("source/package/"):]
    marker = "/assets/"
    if marker not in raw:
        return None
    suffix = raw.split(marker, 1)[1]
    parts = [part for part in suffix.split("/") if part]
    if len(parts) < 2:
        return None
    bucket = parts[0]
    rel = "/".join(parts[1:])
    if bucket == "photos":
        return f"source/photo/{rel}"
    if bucket == "videos":
        return f"source/video/{rel}"
    if bucket == "gifts":
        return f"source_gift/{rel}"
    if bucket == "package_covers":
        return f"pack_cover_photo/{rel}"
    return None


def _canonical_ref_from_public_path(value: str) -> str | None:
    raw = str(value or "").replace("\\", "/").strip()
    prefix = "/" + "profiles" + "/" + "assets" + "/"
    if not raw.startswith(prefix):
        return None
    suffix = raw[len(prefix):]
    parts = [part for part in suffix.split("/") if part]
    if len(parts) < 3:
        return None
    scoped = "/".join(parts[1:])
    if scoped.startswith("source/photo/"):
        return scoped
    if scoped.startswith("source/video/"):
        return scoped
    if scoped.startswith("source/gift/"):
        return "source_gift/" + scoped[len("source/gift/"):]
    if scoped.startswith("source/package/"):
        return "pack_cover_photo/" + scoped[len("source/package/"):]
    return None


def _canonical_ref_from_asset_url(cur: Any, value: str) -> str | None:
    raw = str(value or "").strip()
    if not raw.startswith("/assets/"):
        return None
    path_part = raw.split("?", 1)[0]
    parts = [part for part in path_part.split("/") if part]
    if len(parts) < 3:
        return None
    asset_id = parts[1]
    cur.execute(
        """
        SELECT storage_relpath
        FROM assistant_assets
        WHERE asset_id = %s
        LIMIT 1
        """,
        (asset_id,),
    )
    row = cur.fetchone() or {}
    return _canonical_ref_from_storage_relpath(str(row.get("storage_relpath") or ""))


def _canonical_ref(cur: Any, value: str | None) -> str | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    if raw.startswith(("source/", "source_gift/", "pack_cover_photo/", "pack_photo/", "pack_video/")):
        if raw.startswith("source/package/"):
            return "pack_cover_photo/" + raw[len("source/package/"):]
        return raw
    return _canonical_ref_from_public_path(raw) or _canonical_ref_from_asset_url(cur, raw)


def _normalize_package_json_refs(cur: Any, raw_json: Any) -> str | None:
    if raw_json in (None, ""):
        return None
    values: list[str] = []
    try:
        parsed = json.loads(raw_json if isinstance(raw_json, str) else json.dumps(raw_json))
    except Exception:
        parsed = []
    if isinstance(parsed, list):
        for item in parsed:
            canonical = _canonical_ref(cur, str(item or "").strip())
            values.append(canonical or str(item or "").strip())
    return json.dumps(values, ensure_ascii=True)


def _normalize_persisted_refs(cur: Any) -> None:
    if _table_exists(cur, table="media_assets"):
        cur.execute("SELECT id, file_url FROM media_assets")
        for row in cur.fetchall() or []:
            canonical = _canonical_ref(cur, row.get("file_url"))
            if canonical and canonical != str(row.get("file_url") or ""):
                cur.execute(
                    "UPDATE media_assets SET file_url=%s WHERE id=%s",
                    (canonical, int(row["id"])),
                )
    if _table_exists(cur, table="media_purchases"):
        cur.execute("SELECT id, file_url, file_ref FROM media_purchases")
        for row in cur.fetchall() or []:
            current_url = str(row.get("file_url") or "")
            current_ref = str(row.get("file_ref") or "")
            canonical = _canonical_ref(cur, current_ref or current_url)
            if canonical and (canonical != current_url or canonical != current_ref):
                cur.execute(
                    "UPDATE media_purchases SET file_url=%s, file_ref=%s WHERE id=%s",
                    (canonical, canonical, int(row["id"])),
                )
    if _table_exists(cur, table="gifts_heart_packages"):
        cur.execute(
            """
            SELECT id, cover_photo_file, cover_video_file,
                   package_gift_files_json, package_photo_files_json, package_video_files_json
            FROM gifts_heart_packages
            """
        )
        for row in cur.fetchall() or []:
            cover_photo = _canonical_ref(cur, row.get("cover_photo_file")) or str(row.get("cover_photo_file") or "")
            cover_video = _canonical_ref(cur, row.get("cover_video_file")) or str(row.get("cover_video_file") or "")
            gifts_json = _normalize_package_json_refs(cur, row.get("package_gift_files_json"))
            photos_json = _normalize_package_json_refs(cur, row.get("package_photo_files_json"))
            videos_json = _normalize_package_json_refs(cur, row.get("package_video_files_json"))
            cur.execute(
                """
                UPDATE gifts_heart_packages
                SET cover_photo_file=%s,
                    cover_video_file=%s,
                    package_gift_files_json=%s,
                    package_photo_files_json=%s,
                    package_video_files_json=%s
                WHERE id=%s
                """,
                (
                    cover_photo or None,
                    cover_video or None,
                    gifts_json,
                    photos_json,
                    videos_json,
                    int(row["id"]),
                ),
            )


def apply_backend_schema_cutover() -> None:
    conn = _connect()
    try:
        with conn.cursor() as cur:
            _change_or_drop_assistant_column(
                cur,
                table="simple_memory_archive",
                column_type_sql="VARCHAR(64) NOT NULL",
            )
            _change_or_drop_assistant_column(
                cur,
                table="user_relationship_states",
                column_type_sql="VARCHAR(64) NOT NULL",
            )
            _change_or_drop_assistant_column(
                cur,
                table="durable_memories",
                column_type_sql="VARCHAR(64) NOT NULL",
            )
            for table in (
                "gift_purchases",
                "gift_memory_events",
                "gift_user_consumed_package_media",
                "media_purchases",
            ):
                _change_or_drop_assistant_column(
                    cur,
                    table=table,
                    column_type_sql="VARCHAR(64) NOT NULL",
                )
            _ensure_relationship_scope(cur)
            _normalize_persisted_refs(cur)
        conn.commit()
    finally:
        conn.close()
