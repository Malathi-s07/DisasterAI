import io
import numpy as np
import cv2
import pytest
from fastapi.testclient import TestClient

from app.agents.orchestrator import DisasterOrchestrator
from app.main import create_app


@pytest.fixture
def sample_png_bytes() -> bytes:
    img = np.zeros((256, 256, 3), dtype=np.uint8)
    # Muddy floodwater tone (BGR)
    img[:, :] = (60, 110, 140)
    # High-contrast building block
    cv2.rectangle(img, (40, 40), (120, 110), (220, 220, 220), -1)
    cv2.rectangle(img, (150, 130), (220, 200), (200, 200, 210), -1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


@pytest.fixture
def pre_png_bytes() -> bytes:
    img = np.zeros((256, 256, 3), dtype=np.uint8)
    img[:, :] = (50, 140, 60)  # Green pre-disaster terrain
    cv2.rectangle(img, (40, 40), (120, 110), (220, 220, 220), -1)
    cv2.rectangle(img, (150, 130), (220, 200), (200, 200, 210), -1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


@pytest.fixture
def client(tmp_path):
    app = create_app()
    with TestClient(app) as test_client:
        app.state.orchestrator = DisasterOrchestrator(storage_dir=tmp_path)
        yield test_client
