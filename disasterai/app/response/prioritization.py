from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class PrioritizedAction:
    rank: int
    zone_or_asset_id: str
    priority_tier: str  # CRITICAL, HIGH, MEDIUM, LOW
    risk_score: float   # 0 to 100
    lat: float
    lon: float
    recommended_action: str
    rationale: List[str] = field(default_factory=list)


class RiskPrioritizer:
    """
    Transparent, deterministic multi-factor risk scoring engine (0–100 scale)
    mapping disaster evidence into CRITICAL, HIGH, MEDIUM, and LOW response tiers.
    """

    @staticmethod
    def tier_from_score(score: float) -> str:
        if score >= 75.0:
            return "CRITICAL"
        if score >= 50.0:
            return "HIGH"
        if score >= 25.0:
            return "MEDIUM"
        return "LOW"

    def score_asset(
        self,
        damage_score: float,
        flood_coverage_pct: float,
        nearest_facility_dist_m: float,
        road_status: str,
        asset_label: str = "building",
    ) -> tuple[float, str, List[str]]:
        rationale: List[str] = []

        # 1. Structural damage component (up to 45 pts)
        dmg_pts = min(45.0, damage_score * 45.0)
        if damage_score >= 0.45:
            rationale.append(f"Severe structural damage index ({damage_score:.2f})")

        # 2. Flood inundation component (up to 25 pts)
        flood_pts = min(25.0, (flood_coverage_pct / 100.0) * 35.0)
        if flood_coverage_pct >= 20.0:
            rationale.append(f"High floodwater coverage ({flood_coverage_pct:.1f}%)")

        # 3. Critical infrastructure proximity (up to 15 pts)
        if nearest_facility_dist_m <= 150.0:
            infra_pts = 15.0
            rationale.append(f"Within {nearest_facility_dist_m:.0f}m of critical facility")
        elif nearest_facility_dist_m <= 350.0:
            infra_pts = 9.0
        else:
            infra_pts = 3.0

        # 4. Access / evacuation corridor penalty (up to 10 pts)
        if road_status == "IMPACTED_FLOODED":
            road_pts = 10.0
            rationale.append("Primary evacuation route flooded")
        elif road_status == "PARTIALLY_OBSTRUCTED":
            road_pts = 5.0
            rationale.append("Access corridor partially obstructed")
        else:
            road_pts = 0.0

        # 5. Human/life-safety multiplier (up to 5 pts)
        life_pts = 5.0 if asset_label in {"person", "hospital", "shelter"} else 0.0
        if life_pts > 0:
            rationale.append(f"Life-safety priority asset ({asset_label})")

        total = round(min(100.0, dmg_pts + flood_pts + infra_pts + road_pts + life_pts), 2)
        if not rationale:
            rationale.append("Routine post-event monitoring baseline")

        return total, self.tier_from_score(total), rationale

    def build_response_plan(
        self,
        georef_assets: List[Dict[str, Any]],
        flood_coverage_pct: float,
        spatial_report: Dict[str, Any],
    ) -> List[PrioritizedAction]:
        facilities = spatial_report.get("nearby_facilities", [])
        min_fac_dist = facilities[0]["distance_to_hazard_m"] if facilities else 500.0
        road_status = spatial_report.get("road_corridor_status", "PASSABLE")

        scored_items: List[PrioritizedAction] = []
        for asset in georef_assets:
            score, tier, rationale = self.score_asset(
                damage_score=float(asset.get("damage_score", 0.0)),
                flood_coverage_pct=flood_coverage_pct,
                nearest_facility_dist_m=min_fac_dist,
                road_status=road_status,
                asset_label=str(asset.get("label", "building")),
            )

            if tier == "CRITICAL":
                action = "Deploy Urban Search & Rescue (USAR) + Swift-Water Boat Team immediately"
            elif tier == "HIGH":
                action = "Dispatch Rapid Engineering Triage & Clear Primary Access Corridor"
            elif tier == "MEDIUM":
                action = "Schedule Structural Inspection & Establish Perimeter Signage"
            else:
                action = "Log in Situational Awareness Layer; Continue Remote Monitoring"

            scored_items.append(
                PrioritizedAction(
                    rank=0,
                    zone_or_asset_id=str(asset.get("asset_id", "ASSET-000")),
                    priority_tier=tier,
                    risk_score=score,
                    lat=float(asset.get("lat", 0.0)),
                    lon=float(asset.get("lon", 0.0)),
                    recommended_action=action,
                    rationale=rationale,
                )
            )

        scored_items.sort(key=lambda item: item.risk_score, reverse=True)
        for idx, item in enumerate(scored_items, start=1):
            item.rank = idx

        return scored_items
