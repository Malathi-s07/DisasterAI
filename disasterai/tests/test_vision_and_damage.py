import cv2
import numpy as np

from app.ai.damage import DamageAssessor
from app.ai.detector import DisasterDetector


def test_detector_finds_structures_and_flood(sample_png_bytes: bytes, monkeypatch):
    monkeypatch.setattr("app.ai.detector.settings.ALLOW_MODEL_DOWNLOAD", False)
    arr = np.frombuffer(sample_png_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)

    detector = DisasterDetector(confidence_threshold=0.25)
    detections = detector.detect_objects(img)
    flood = detector.segment_flood(img)

    assert len(detections) >= 1
    assert flood.flood_coverage_pct > 10.0
    assert flood.total_pixels == 256 * 256


def test_damage_assessor_paired_vs_single(sample_png_bytes: bytes, pre_png_bytes: bytes):
    post_img = cv2.imdecode(np.frombuffer(sample_png_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    pre_img = cv2.imdecode(np.frombuffer(pre_png_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)

    detector = DisasterDetector()
    detections = detector.detect_objects(post_img)
    assessor = DamageAssessor()

    paired_res = assessor.assess(post_img, detections, flood_coverage_pct=45.0, pre_bgr=pre_img)
    assert paired_res.total_assets_evaluated >= 1
    assert 0.0 <= paired_res.overall_damage_index <= 1.0
    assert paired_res.severity_grade in {"NO_DAMAGE", "MINOR", "MAJOR", "DESTROYED"}
