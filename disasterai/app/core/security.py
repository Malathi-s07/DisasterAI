import re
import uuid
from pathlib import Path
from typing import Set

from app.core.exceptions import SecurityViolationError, ValidationError

ALLOWED_IMAGE_EXTENSIONS: Set[str] = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}
ALLOWED_META_EXTENSIONS: Set[str] = {".json", ".geojson"}

IMAGE_MAGIC_SIGNATURES = (
    b"\xff\xd8\xff",          # JPEG
    b"\x89PNG\r\n\x1a\n",  # PNG
    b"II*\x00",                # TIFF little-endian
    b"MM\x00*",                # TIFF big-endian
    b"RIFF",                    # WEBP (with WEBP header at offset 8)
)


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters, returning a safe filename."""
    if not filename:
        raise ValidationError("Filename cannot be empty.")
    base = Path(filename).name
    cleaned = re.sub(r"[^a-zA-Z0-9._-]", "_", base)
    cleaned = cleaned.lstrip(".")
    if not cleaned:
        cleaned = f"upload_{uuid.uuid4().hex[:8]}"
    return cleaned


def confine_path(base_dir: Path, target_path: Path) -> Path:
    """Ensure target_path resolves strictly inside base_dir to prevent traversal."""
    resolved_base = base_dir.resolve()
    resolved_target = (resolved_base / target_path).resolve() if not target_path.is_absolute() else target_path.resolve()
    if resolved_target != resolved_base and resolved_base not in resolved_target.parents:
        raise SecurityViolationError("Access denied: path escapes permitted storage directory.")
    return resolved_target


def validate_image_upload(filename: str, content: bytes, max_bytes: int) -> str:
    """Validate extension, byte size, and magic header bytes of an uploaded image."""
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(f"Unsupported image extension '{ext}'. Allowed: {sorted(ALLOWED_IMAGE_EXTENSIONS)}")
    if not content:
        raise ValidationError("Uploaded image file is empty.")
    if len(content) > max_bytes:
        raise ValidationError(f"Image size ({len(content)} bytes) exceeds limit ({max_bytes} bytes).")

    valid_magic = any(content.startswith(sig) for sig in IMAGE_MAGIC_SIGNATURES)
    if content.startswith(b"RIFF") and content[8:12] != b"WEBP":
        valid_magic = False
    if not valid_magic:
        raise ValidationError("File content does not match a valid image signature.")

    return f"{uuid.uuid4().hex[:12]}_{safe_name}"


def validate_metadata_upload(filename: str, content: bytes, max_bytes: int) -> str:
    """Validate JSON/GeoJSON metadata upload."""
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_META_EXTENSIONS:
        raise ValidationError(f"Unsupported metadata extension '{ext}'. Allowed: {sorted(ALLOWED_META_EXTENSIONS)}")
    if not content:
        raise ValidationError("Uploaded metadata file is empty.")
    if len(content) > max_bytes:
        raise ValidationError(f"Metadata size ({len(content)} bytes) exceeds limit ({max_bytes} bytes).")
    return f"{uuid.uuid4().hex[:12]}_{safe_name}"
