from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
import numpy as np
import cv2

from app.ai.detector import Detection


@dataclass
class DamagedAsset:
    asset_id: str
    label: str
    bbox: Tuple[float, float, float, float]
    damage_grade: str  # NO_DAMAGE, MINOR, MAJOR, DESTROYED
    damage_score: float  # 0.0 to 1.0
    change_ratio: float
    inundated: bool = False


@dataclass
class DamageAssessmentResult:
    overall_damage_index: float
    severity_grade: str
    total_assets_evaluated: int
    grade_breakdown: Dict[str, int]
    damaged_assets: List[DamagedAsset] = field(default_factory=list)
    structural_change_pct: float = 0.0


class DamageAssessor:
    """
    Pre- and post-disaster image change detection and structural damage grading.
    Supports both paired (pre + post) and single-image (post-only) assessment modes.
    """

    @staticmethod
    def grade_from_score(score: float) -> str:
        if score >= 0.75:
            return "DESTROYED"
        if score >= 0.45:
            return "MAJOR"
        if score >= 0.20:
            return "MINOR"
        return "NO_DAMAGE"

    def assess(
        self,
        post_bgr: np.ndarray,
        detections: List[Detection],
        flood_coverage_pct: float = 0.0,
        pre_bgr: Optional[np.ndarray] = None,
    ) -> DamageAssessmentResult:
        h, w = post_bgr.shape[:2]
        diff_map: Optional[np.ndarray] = None
        structural_change_pct = 0.0

        if pre_bgr is not None and pre_bgr.size > 0:
            pre_resized = cv2.resize(pre_bgr, (w, h), interpolation=cv2.INTER_AREA)
            pre_gray = cv2.GaussianBlur(cv2.cvtColor(pre_resized, cv2.COLOR_BGR2GRAY), (5, 5), 0)
            post_gray = cv2.GaussianBlur(cv2.cvtColor(post_bgr, cv2.COLOR_BGR2GRAY), (5, 5), 0)

            abs_diff = cv2.absdiff(pre_gray, post_gray)
            _, thresh_diff = cv2.threshold(abs_diff, 32, 255, cv2.THRESH_BINARY)
            diff_map = thresh_diff
            structural_change_pct = round((float(np.count_nonzero(thresh_diff)) / max(h * w, 1)) * 100.0, 2)
        else:
            # Post-only debris/entropy proxy
            gray = cv2.cvtColor(post_bgr, cv2.COLOR_BGR2GRAY)
            lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            structural_change_pct = round(min(100.0, (lap_var / 2500.0) * 35.0 + flood_coverage_pct * 0.4), 2)

        breakdown = {"NO_DAMAGE": 0, "MINOR": 0, "MAJOR": 0, "DESTROYED": 0}
        damaged_assets: List[DamagedAsset] = []

        # If no discrete detections exist, evaluate synthetic grid sectors so area damage is still captured
        eval_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        if detections:
            for idx, det in enumerate(detections, start=1):
                eval_boxes.append((det.label, det.bbox))
        else:
            grid_rows, grid_cols = 2, 2
            gw, gh = w / grid_cols, h / grid_rows
            for r_i in range(grid_rows):
                for c_i in range(grid_cols):
                    eval_boxes.append(
                        (
                            "sector",
                            (c_i * gw, r_i * gh, (c_i + 1) * gw, (r_i + 1) * gh),
                        )
                    )

        total_score = 0.0
        for idx, (label, bbox) in enumerate(eval_boxes, start=1):
            x1, y1, x2, y2 = [int(round(v)) for v in bbox]
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(w, max(x1 + 1, x2)), min(h, max(y1 + 1, y2))

            roi_post = post_bgr[y1:y2, x1:x2]
            roi_gray = cv2.cvtColor(roi_post, cv2.COLOR_BGR2GRAY)
            edge_density = float(np.count_nonzero(cv2.Canny(roi_gray, 70, 170))) / max(roi_gray.size, 1)

            if diff_map is not None:
                roi_diff = diff_map[y1:y2, x1:x2]
                change_ratio = float(np.count_nonzero(roi_diff)) / max(roi_diff.size, 1)
            else:
                change_ratio = min(1.0, edge_density * 1.8)

            inundated = flood_coverage_pct >= 20.0
            flood_factor = min(0.35, (flood_coverage_pct / 100.0) * 0.45)
            score = min(1.0, round(0.65 * change_ratio + 0.25 * min(1.0, edge_density * 2.2) + flood_factor, 4))
            grade = self.grade_from_score(score)
            breakdown[grade] += 1
            total_score += score

            damaged_assets.append(
                DamagedAsset(
                    asset_id=f"ASSET-{idx:03d}",
                    label=label,
                    bbox=(float(x1), float(y1), float(x2), float(y2)),
                    damage_grade=grade,
                    damage_score=score,
                    change_ratio=round(change_ratio, 4),
                    inundated=inundated,
                )
            )

        overall_index = round(total_score / max(len(damaged_assets), 1), 4)
        overall_grade = self.grade_from_score(overall_index)

        return DamageAssessmentResult(
            overall_damage_index=overall_index,
            severity_grade=overall_grade,
            total_assets_evaluated=len(damaged_assets),
            grade_breakdown=breakdown,
            damaged_assets=damaged_assets,
            structural_change_pct=structural_change_pct,
        )
