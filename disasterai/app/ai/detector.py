from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import cv2

from app.core.config import settings


@dataclass
class Detection:
    label: str
    confidence: float
    bbox: Tuple[float, float, float, float]  # x1, y1, x2, y2 in pixels
    area_px: float
    category: str = "structure"


@dataclass
class FloodSegmentationResult:
    flood_coverage_pct: float
    flood_mask_area_px: int
    total_pixels: int
    flood_polygons_px: List[List[Tuple[int, int]]] = field(default_factory=list)
    mean_water_confidence: float = 0.0


class DisasterDetector:
    """
    Object detection and flood/water segmentation engine.
    Uses Ultralytics YOLO when weights are available, with deterministic computer-vision
    spectral/structural fallbacks so offline environments and tests run reliably.
    """

    CLASS_MAPPING = {
        "person": "person",
        "car": "vehicle",
        "truck": "vehicle",
        "bus": "vehicle",
        "boat": "rescue_vessel",
        "building": "building",
        "house": "building",
        "bridge": "bridge",
    }

    def __init__(self, confidence_threshold: Optional[float] = None):
        self.confidence_threshold = (
            confidence_threshold if confidence_threshold is not None else settings.CONFIDENCE_THRESHOLD
        )
        self._det_model = None
        self._seg_model = None
        self._models_checked = False

    def _try_load_models(self) -> None:
        if self._models_checked:
            return
        self._models_checked = True
        if not settings.ALLOW_MODEL_DOWNLOAD:
            return
        try:
            from ultralytics import YOLO  # type: ignore

            self._det_model = YOLO(settings.YOLO_MODEL_NAME)
            self._seg_model = YOLO(settings.FLOOD_SEG_MODEL_NAME)
        except Exception:
            self._det_model = None
            self._seg_model = None

    def detect_objects(self, image_bgr: np.ndarray) -> List[Detection]:
        if image_bgr is None or image_bgr.size == 0:
            return []

        self._try_load_models()
        if self._det_model is not None:
            try:
                results = self._det_model.predict(
                    image_bgr, conf=self.confidence_threshold, verbose=False
                )
                detections: List[Detection] = []
                for r in results:
                    names = r.names
                    for box in r.boxes:
                        cls_id = int(box.cls[0])
                        raw_label = names.get(cls_id, "structure").lower()
                        label = self.CLASS_MAPPING.get(raw_label, raw_label)
                        conf = float(box.conf[0])
                        x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                        area = max(0.0, (x2 - x1) * (y2 - y1))
                        detections.append(
                            Detection(
                                label=label,
                                confidence=round(conf, 4),
                                bbox=(round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)),
                                area_px=round(area, 2),
                                category="human" if label == "person" else "asset",
                            )
                        )
                return detections
            except Exception:
                pass

        return self._heuristic_structure_detection(image_bgr)

    def _heuristic_structure_detection(self, image_bgr: np.ndarray) -> List[Detection]:
        """Deterministic structural/edge contour detector when YOLO weights are offline."""
        h, w = image_bgr.shape[:2]
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, 60, 160)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detections: List[Detection] = []
        min_area = max(120.0, (w * h) * 0.002)
        max_area = (w * h) * 0.45

        for cnt in contours:
            x, y, bw, bh = cv2.boundingRect(cnt)
            area = float(bw * bh)
            if area < min_area or area > max_area:
                continue
            aspect = bw / max(float(bh), 1.0)
            if 0.35 <= aspect <= 3.2:
                fill_ratio = cv2.contourArea(cnt) / max(area, 1.0)
                conf = min(0.95, max(self.confidence_threshold, round(0.45 + 0.45 * fill_ratio, 4)))
                label = "building" if area >= (w * h) * 0.01 else "vehicle"
                detections.append(
                    Detection(
                        label=label,
                        confidence=conf,
                        bbox=(float(x), float(y), float(x + bw), float(y + bh)),
                        area_px=round(area, 2),
                        category="asset",
                    )
                )

        detections.sort(key=lambda d: d.area_px, reverse=True)
        return detections[:25]

    def segment_flood(self, image_bgr: np.ndarray) -> FloodSegmentationResult:
        """Segment floodwater / inundated zones using HSV water-index + morphological analysis."""
        if image_bgr is None or image_bgr.size == 0:
            return FloodSegmentationResult(flood_coverage_pct=0.0, flood_mask_area_px=0, total_pixels=0)

        h, w = image_bgr.shape[:2]
        total_px = h * w

        hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
        b, g, r = cv2.split(image_bgr)

        # Blue-dominant clear water OR muddy turbid brown-ochre floodwater
        blue_water = (hsv[:, :, 0] >= 85) & (hsv[:, :, 0] <= 135) & (hsv[:, :, 1] >= 45) & (b > r + 10)
        muddy_water = (
            (hsv[:, :, 0] >= 10)
            & (hsv[:, :, 0] <= 32)
            & (hsv[:, :, 1] >= 40)
            & (hsv[:, :, 1] <= 185)
            & (hsv[:, :, 2] >= 45)
            & (hsv[:, :, 2] <= 200)
        )

        # Low local texture variance characteristic of water surfaces
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        local_mean = cv2.blur(gray, (9, 9))
        local_sq_mean = cv2.blur(gray * gray, (9, 9))
        local_std = np.sqrt(np.maximum(0.0, local_sq_mean - local_mean * local_mean))
        smooth_surface = local_std < 26.0

        mask = ((blue_water | muddy_water) & smooth_surface).astype(np.uint8) * 255
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

        flood_px = int(np.count_nonzero(mask))
        coverage_pct = round((flood_px / max(total_px, 1)) * 100.0, 2)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        polygons: List[List[Tuple[int, int]]] = []
        for cnt in sorted(contours, key=cv2.contourArea, reverse=True)[:10]:
            if cv2.contourArea(cnt) < max(100.0, total_px * 0.002):
                continue
            epsilon = 0.02 * cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, epsilon, True)
            poly = [(int(pt[0][0]), int(pt[0][1])) for pt in approx]
            if len(poly) >= 3:
                polygons.append(poly)

        mean_conf = round(min(0.96, 0.55 + (coverage_pct / 200.0)), 4) if flood_px > 0 else 0.0

        return FloodSegmentationResult(
            flood_coverage_pct=coverage_pct,
            flood_mask_area_px=flood_px,
            total_pixels=total_px,
            flood_polygons_px=polygons,
            mean_water_confidence=mean_conf,
        )
