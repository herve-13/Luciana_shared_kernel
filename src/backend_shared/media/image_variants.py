from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Iterable

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".m4v", ".avi", ".mkv"}


def _load_image_module():
    try:
        from PIL import Image
    except ModuleNotFoundError:
        return None
    return Image


def is_image_file(path: Path) -> bool:
    return path.suffix.lower() in IMAGE_EXTENSIONS


def is_video_file(path: Path) -> bool:
    return path.suffix.lower() in VIDEO_EXTENSIONS


def thumbnail_path_for(source_path: Path) -> Path:
    return source_path.parent / ".thumbs" / f"{source_path.stem}.webp"


def video_poster_path_for(source_path: Path) -> Path:
    return source_path.parent / ".thumbs" / f"{source_path.stem}.jpg"


def ensure_thumbnail(source_path: Path, *, max_size: tuple[int, int] = (320, 320), quality: int = 82) -> Path | None:
    if not source_path.exists() or not source_path.is_file() or not is_image_file(source_path):
        return None
    image_module = _load_image_module()
    if image_module is None:
        return None

    thumb_path = thumbnail_path_for(source_path)
    thumb_path.parent.mkdir(parents=True, exist_ok=True)

    source_stat = source_path.stat()
    if thumb_path.exists():
        thumb_stat = thumb_path.stat()
        if thumb_stat.st_mtime >= source_stat.st_mtime and thumb_stat.st_size > 0:
            return thumb_path

    with image_module.open(source_path) as image:
        if image.mode not in {"RGB", "RGBA"}:
            image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
        image.thumbnail(max_size)
        image.save(thumb_path, format="WEBP", quality=quality, method=6)
    return thumb_path


def ensure_avatar_thumbnail(avatar_path: Path, *, max_size: tuple[int, int] = (512, 512), quality: int = 85) -> Path | None:
    if not avatar_path.exists() or not avatar_path.is_file():
        return None
    image_module = _load_image_module()
    if image_module is None:
        return None
    thumb_path = avatar_path.with_name("avatar_thumb.webp")
    avatar_stat = avatar_path.stat()
    if thumb_path.exists():
        thumb_stat = thumb_path.stat()
        if thumb_stat.st_mtime >= avatar_stat.st_mtime and thumb_stat.st_size > 0:
            return thumb_path

    with image_module.open(avatar_path) as image:
        if image.mode not in {"RGB", "RGBA"}:
            image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
        image.thumbnail(max_size)
        image.save(thumb_path, format="WEBP", quality=quality, method=6)
    return thumb_path


def ensure_video_poster(source_path: Path, *, width: int = 480) -> Path | None:
    if not source_path.exists() or not source_path.is_file() or not is_video_file(source_path):
        return None

    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        return None

    poster_path = video_poster_path_for(source_path)
    poster_path.parent.mkdir(parents=True, exist_ok=True)

    source_stat = source_path.stat()
    if poster_path.exists():
        poster_stat = poster_path.stat()
        if poster_stat.st_mtime >= source_stat.st_mtime and poster_stat.st_size > 0:
            return poster_path

    command = [
        ffmpeg_path,
        "-y",
        "-ss",
        "00:00:00.5",
        "-i",
        str(source_path),
        "-frames:v",
        "1",
        "-vf",
        f"scale={width}:-1",
        str(poster_path),
    ]
    try:
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        return None
    return poster_path if poster_path.exists() else None


def prewarm_media_variants(roots: Iterable[Path]) -> dict[str, int]:
    stats = {
        "images": 0,
        "videos": 0,
        "image_thumbs": 0,
        "video_posters": 0,
    }
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if ".thumbs" in path.parts:
                continue
            if is_image_file(path):
                stats["images"] += 1
                if ensure_thumbnail(path) is not None:
                    stats["image_thumbs"] += 1
            elif is_video_file(path):
                stats["videos"] += 1
                if ensure_video_poster(path) is not None:
                    stats["video_posters"] += 1
    return stats
