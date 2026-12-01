from pathlib import Path
import pytest

from app.core.config import Settings
from app.core.exceptions import SecurityViolationError, ValidationError
from app.core.security import (
    confine_path,
    sanitize_filename,
    validate_image_upload,
    validate_metadata_upload,
)


def test_settings_defaults():
    s = Settings()
    assert s.APP_NAME == "DisasterAI"
    assert s.MAX_IMAGE_BYTES > 0


def test_sanitize_filename_strips_traversal():
    assert sanitize_filename("../../etc/passwd.png") == "passwd.png"
    assert sanitize_filename("my flood@map!.jpg") == "my_flood_map_.jpg"


def test_confine_path_blocks_escape(tmp_path: Path):
    safe = confine_path(tmp_path, Path("subdir/file.json"))
    assert tmp_path.resolve() in safe.parents

    with pytest.raises(SecurityViolationError):
        confine_path(tmp_path, Path("../outside.txt"))


def test_validate_image_upload_rejects_bad_magic_and_ext(sample_png_bytes: bytes):
    valid = validate_image_upload("aerial.png", sample_png_bytes, 10_000_000)
    assert valid.endswith("_aerial.png")

    with pytest.raises(ValidationError):
        validate_image_upload("payload.exe", sample_png_bytes, 10_000_000)

    with pytest.raises(ValidationError):
        validate_image_upload("fake.png", b"NOT_A_REAL_PNG_FILE", 10_000_000)


def test_validate_metadata_upload():
    name = validate_metadata_upload("meta.geojson", b'{"type":"FeatureCollection"}', 1024)
    assert name.endswith("_meta.geojson")

    with pytest.raises(ValidationError):
        validate_metadata_upload("meta.xml", b"<xml/>", 1024)
