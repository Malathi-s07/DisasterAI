from pathlib import Path
import pytest

from app.core.config import Settings
from app.core.exceptions import ValidationError
from app.core.security import (
    classify_and_validate_upload,
    resolve_safe_path,
    sanitize_filename,
    temporary_workspace,
)


def test_sanitize_and_traversal_guard(tmp_path: Path) -> None:
    assert sanitize_filename("../evil/../../shell.php.jpg") == "shell.php.jpg"
    with pytest.raises(ValidationError):
        resolve_safe_path(tmp_path, "../../etc/passwd")


def test_upload_validation_rules() -> None:
    name, cat = classify_and_validate_upload("drone_01.JPG", 2048, 5000, 10000, 2000)
    assert name == "drone_01.JPG"
    assert cat == "image"

    with pytest.raises(ValidationError):
        classify_and_validate_upload("malware.exe", 100, 5000, 10000, 2000)

    with pytest.raises(ValidationError):
        classify_and_validate_upload("big.png", 6000, 5000, 10000, 2000)


def test_temporary_workspace_cleans_up(tmp_path: Path) -> None:
    with temporary_workspace(tmp_path) as ws:
        sample = ws / "notes.txt"
        sample.write_text("ok", encoding="utf-8")
        assert sample.exists()
    assert not ws.exists()


def test_settings_defaults() -> None:
    cfg = Settings(_env_file=None)
    assert cfg.port == 8080
    assert cfg.debug is False
