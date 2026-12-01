from dataclasses import asdict
from typing import Any, Dict, List, Optional
import numpy as np

from app.ai.detector import DisasterDetector
from app.ai.damage import DamageAssessor
from app.geospatial.georef import GeoReferencer
from app.geospatial.spatial_analysis import SpatialAnalyzer
from app.response.prioritization import RiskPrioritizer


class DetectionAgent:
    """Agent 1: Object detection & flood/water segmentation."""

    name = "Agent-1-Detection"

    def __init__(self, detector: Optional[DisasterDetector] = None):
        self.detector = detector or DisasterDetector()

    def run(self, post_bgr: np.ndarray) -> Dict[str, Any]:
        detections = self.detector.detect_objects(post_bgr)
        flood = self.detector.segment_flood(post_bgr)
        return {
            "agent": self.name,
            "detections": [asdict(d) for d in detections],
            "raw_detections": detections,
            "flood_segmentation": asdict(flood),
        }


class DamageAgent:
    """Agent 2: Pre/post change detection & structural damage grading."""

    name = "Agent-2-Damage"

    def __init__(self, assessor: Optional[DamageAssessor] = None):
        self.assessor = assessor or DamageAssessor()

    def run(
        self,
        post_bgr: np.ndarray,
        raw_detections: List[Any],
        flood_coverage_pct: float,
        pre_bgr: Optional[np.ndarray] = None,
    ) -> Dict[str, Any]:
        result = self.assessor.assess(
            post_bgr=post_bgr,
            detections=raw_detections,
            flood_coverage_pct=flood_coverage_pct,
            pre_bgr=pre_bgr,
        )
        return {
            "agent": self.name,
            "damage_assessment": asdict(result),
        }


class GeorefAgent:
    """Agent 3: Pixel-to-WGS84 projection & accuracy estimation."""

    name = "Agent-3-Georeferencing"

    def __init__(self, georef: Optional[GeoReferencer] = None):
        self.georef = georef or GeoReferencer()

    def run(
        self,
        img_width: int,
        img_height: int,
        damaged_assets: List[Dict[str, Any]],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        frame = self.georef.build_frame(metadata)
        georef_assets: List[Dict[str, Any]] = []

        for asset in damaged_assets:
            x1, y1, x2, y2 = asset["bbox"]
            cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            lat, lon = self.georef.pixel_to_wgs84(cx, cy, img_width, img_height, frame)
            poly = self.georef.bbox_to_polygon_wgs84((x1, y1, x2, y2), img_width, img_height, frame)
            enriched = dict(asset)
            enriched["lat"] = lat
            enriched["lon"] = lon
            enriched["polygon_wgs84"] = poly
            georef_assets.append(enriched)

        return {
            "agent": self.name,
            "geo_frame": asdict(frame),
            "georeferenced_assets": georef_assets,
        }


class RiskAgent:
    """Agent 4: Spatial infrastructure vulnerability & route impact analysis."""

    name = "Agent-4-SpatialRisk"

    def __init__(self, analyzer: Optional[SpatialAnalyzer] = None):
        self.analyzer = analyzer or SpatialAnalyzer()

    def run(
        self,
        frame_obj: Any,
        georef_assets: List[Dict[str, Any]],
        flood_coverage_pct: float,
    ) -> Dict[str, Any]:
        coords = [(a["lat"], a["lon"]) for a in georef_assets]
        report = self.analyzer.analyze(frame_obj, coords, flood_coverage_pct)
        return {
            "agent": self.name,
            "spatial_impact": asdict(report),
        }


class ResponseAgent:
    """Agent 5: Action prioritization & tactical dispatch synthesis."""

    name = "Agent-5-Response"

    def __init__(self, prioritizer: Optional[RiskPrioritizer] = None):
        self.prioritizer = prioritizer or RiskPrioritizer()

    def run(
        self,
        georef_assets: List[Dict[str, Any]],
        flood_coverage_pct: float,
        spatial_impact: Dict[str, Any],
    ) -> Dict[str, Any]:
        actions = self.prioritizer.build_response_plan(
            georef_assets=georef_assets,
            flood_coverage_pct=flood_coverage_pct,
            spatial_report=spatial_impact,
        )
        tier_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
        for act in actions:
            tier_counts[act.priority_tier] = tier_counts.get(act.priority_tier, 0) + 1

        return {
            "agent": self.name,
            "response_plan": [asdict(a) for a in actions],
            "priority_summary": tier_counts,
        }
