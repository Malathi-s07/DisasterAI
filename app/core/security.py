
"""Security utilities for filename sanitization, path safety, and upload checks."""

import re
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.core.exceptions import ValidationError

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4"}
ALLOWED_META_EXTENSIONS = {".csv", ".geojson", ".json"}
ALLOWED_ALL_EXTENSIONS = (
    ALLOWED_IMAGE_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS | ALLOWED_META_EXTENSIONS
)

_SAFE_NAME_PATTERN = re.compile(r"[^A-Za-z0-9._-]")


def sanitize_filename(raw_name: str | None, fallback: str = "upload.bin") -> str:
    """Strip directory components and dangerous characters."""
    if not raw_name:
        return fallback
    basename = raw_name.replace("\\", "/").split("/")[-1]
    cleaned = _SAFE_NAME_PATTERN.sub("_", basename).strip("._")
    if not cleaned:
        return fallback
    return cleaned[:120]


def resolve_safe_path(base_dir: Path, relative_or_name: str) -> Path:
    """Resolve a path strictly inside base_dir to prevent path traversal."""
    normalized_path = relative_or_name.replace("\\", "/")

    if (
        normalized_path.startswith("/")
        or re.match(r"^[A-Za-z]:", normalized_path)
        or ".." in normalized_path.split("/")
    ):
        raise ValidationError("Invalid file path detected.")

    base_resolved = base_dir.resolve()
    safe_rel = Path(sanitize_filename(relative_or_name))
    candidate = (base_resolved / safe_rel).resolve()

    if candidate == base_resolved or base_resolved not in candidate.parents:
        raise ValidationError("Invalid file path detected.")

    return candidate


def classify_and_validate_upload(
    filename: str | None,
    content_size: int,
    max_image_bytes: int,
    max_video_bytes: int,
    max_meta_bytes: int,
) -> tuple[str, str]:
    """Validate file extension and byte size."""
    safe_name = sanitize_filename(filename, fallback="")
    ext = Path(safe_name).suffix.lower()

    if not ext or ext not in ALLOWED_ALL_EXTENSIONS:
        raise ValidationError(
            "Unsupported file type. Allowed formats: JPG, PNG, MP4, CSV, GeoJSON."
        )

    if content_size <= 0:
        raise ValidationError("Uploaded file is empty.")

    if ext in ALLOWED_IMAGE_EXTENSIONS:
        if content_size > max_image_bytes:
            raise ValidationError("Image file exceeds the maximum allowed upload size.")
        category = "image"
    elif ext in ALLOWED_VIDEO_EXTENSIONS:
        if content_size > max_video_bytes:
            raise ValidationError("Video file exceeds the maximum allowed upload size.")
        category = "video"
    else:
        if content_size > max_meta_bytes:
            raise ValidationError("Metadata file exceeds the maximum allowed upload size.")
        category = "metadata"

    return safe_name, category


@contextmanager
def temporary_workspace(parent_dir: Path, prefix: str = "job_") -> Iterator[Path]:
    """Create a temporary directory and clean it up automatically."""
    parent_dir.mkdir(parents=True, exist_ok=True)
    temp_dir = Path(tempfile.mkdtemp(prefix=prefix, dir=str(parent_dir.resolve())))
    try:
        yield temp_dir.resolve()
    finally:
        for item in sorted(temp_dir.rglob("*"), reverse=True):
            if item.is_file() or item.is_symlink():
                item.unlink(missing_ok=True)
            elif item.is_dir():
                item.rmdir()
        temp_dir.rmdir()

