from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid
import cv2
import numpy as np

from app.agents.specialized import (
    DamageAgent,
    DetectionAgent,
    GeorefAgent,
    ResponseAgent,
    RiskAgent,
)
from app.core.config import settings
from app.core.exceptions import ProcessingError, ResourceNotFoundError
from app.core.security import confine_path
from app.geospatial.georef import GeoReferenceFrame


class DisasterOrchestrator:
    """
    Central workflow coordinator executing Agents 1–5 sequentially, validating cross-agent
    outputs, persisting JSON assessments safely within DATA_DIR, and serving map/export queries.
    """

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or settings.data_path
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.assessments_dir = self.storage_dir / "assessments"
        self.uploads_dir = self.storage_dir / "uploads"
        self.assessments_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)

        self.agent1 = DetectionAgent()
        self.agent2 = DamageAgent()
        self.agent3 = GeorefAgent()
        self.agent4 = RiskAgent()
        self.agent5 = ResponseAgent()

    @staticmethod
    def _decode_image(image_bytes: bytes) -> np.ndarray:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None or img.size == 0:
            raise ProcessingError("Unable to decode uploaded image bytes.")
        return img

    def run_assessment(
        self,
        post_image_bytes: bytes,
        post_filename: str,
        pre_image_bytes: Optional[bytes] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        assessment_id = f"DA-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        post_bgr = self._decode_image(post_image_bytes)
        pre_bgr = self._decode_image(pre_image_bytes) if pre_image_bytes else None
        h, w = post_bgr.shape[:2]

        trace: List[Dict[str, str]] = []

        # Step 1: Detection & Flood Segmentation
        det_out = self.agent1.run(post_bgr)
        flood_pct = float(det_out["flood_segmentation"]["flood_coverage_pct"])
        trace.append({"agent": self.agent1.name, "status": "COMPLETED"})

        # Step 2: Change Detection & Damage Grading
        dmg_out = self.agent2.run(
            post_bgr=post_bgr,
            raw_detections=det_out["raw_detections"],
            flood_coverage_pct=flood_pct,
            pre_bgr=pre_bgr,
        )
        damage_assessment = dmg_out["damage_assessment"]
        trace.append({"agent": self.agent2.name, "status": "COMPLETED"})

        # Step 3: Georeferencing
        geo_out = self.agent3.run(
            img_width=w,
            img_height=h,
            damaged_assets=damage_assessment["damaged_assets"],
            metadata=metadata,
        )
        geo_frame_dict = geo_out["geo_frame"]
        georef_assets = geo_out["georeferenced_assets"]
        trace.append({"agent": self.agent3.name, "status": "COMPLETED"})

        # Step 4: Spatial Vulnerability & Corridor Risk
        frame_obj = GeoReferenceFrame(**geo_frame_dict)
        risk_out = self.agent4.run(
            frame_obj=frame_obj,
            georef_assets=georef_assets,
            flood_coverage_pct=flood_pct,
        )
        spatial_impact = risk_out["spatial_impact"]
        trace.append({"agent": self.agent4.name, "status": "COMPLETED"})

        # Step 5: Response Prioritization
        resp_out = self.agent5.run(
            georef_assets=georef_assets,
            flood_coverage_pct=flood_pct,
            spatial_impact=spatial_impact,
        )
        trace.append({"agent": self.agent5.name, "status": "COMPLETED"})

        report: Dict[str, Any] = {
            "assessment_id": assessment_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "source_image": post_filename,
            "paired_pre_image": pre_bgr is not None,
            "image_dimensions": {"width": w, "height": h},
            "agent_trace": trace,
            "detections": det_out["detections"],
            "flood_segmentation": det_out["flood_segmentation"],
            "damage_assessment": damage_assessment,
            "geo_frame": geo_frame_dict,
            "georeferenced_assets": georef_assets,
            "spatial_impact": spatial_impact,
            "response_plan": resp_out["response_plan"],
            "priority_summary": resp_out["priority_summary"],
        }

        self._save_assessment(assessment_id, report)
        return report

    def _save_assessment(self, assessment_id: str, report: Dict[str, Any]) -> None:
        target = confine_path(self.assessments_dir, Path(f"{assessment_id}.json"))
        target.write_text(json.dumps(report, indent=2), encoding="utf-8")

    def get_assessment(self, assessment_id: str) -> Dict[str, Any]:
        safe_id = Path(assessment_id).name
        target = confine_path(self.assessments_dir, Path(f"{safe_id}.json"))
        if not target.exists():
            raise ResourceNotFoundError(f"Assessment '{assessment_id}' not found.")
        return json.loads(target.read_text(encoding="utf-8"))

    def list_assessments(self) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        for path in sorted(self.assessments_dir.glob("DA-*.json"), reverse=True):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                items.append(
                    {
                        "assessment_id": data.get("assessment_id"),
                        "created_at": data.get("created_at"),
                        "source_image": data.get("source_image"),
                        "severity_grade": data.get("damage_assessment", {}).get("severity_grade"),
                        "flood_coverage_pct": data.get("flood_segmentation", {}).get("flood_coverage_pct"),
                        "priority_summary": data.get("priority_summary", {}),
                    }
                )
            except Exception:
                continue
        return items
