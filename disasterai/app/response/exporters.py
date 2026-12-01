import csv
import io
import json
from typing import Any, Dict


class AssessmentExporter:
    """Generates downloadable CSV and GeoJSON response artifacts from an assessment report."""

    @staticmethod
    def to_csv(assessment: Dict[str, Any]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
            [
                "rank",
                "asset_id",
                "label",
                "damage_grade",
                "damage_score",
                "priority_tier",
                "risk_score",
                "latitude",
                "longitude",
                "recommended_action",
                "rationale",
            ]
        )

        actions_by_id = {
            a["zone_or_asset_id"]: a for a in assessment.get("response_plan", [])
        }
        assets_by_id = {
            a["asset_id"]: a for a in assessment.get("georeferenced_assets", [])
        }

        for action in assessment.get("response_plan", []):
            aid = action["zone_or_asset_id"]
            asset = assets_by_id.get(aid, {})
            writer.writerow(
                [
                    action.get("rank", ""),
                    aid,
                    asset.get("label", "sector"),
                    asset.get("damage_grade", "UNKNOWN"),
                    asset.get("damage_score", 0.0),
                    action.get("priority_tier", "LOW"),
                    action.get("risk_score", 0.0),
                    action.get("lat", ""),
                    action.get("lon", ""),
                    action.get("recommended_action", ""),
                    "; ".join(action.get("rationale", [])),
                ]
            )

        return output.getvalue()

    @staticmethod
    def to_geojson(assessment: Dict[str, Any]) -> str:
        features = []
        actions_by_id = {
            a["zone_or_asset_id"]: a for a in assessment.get("response_plan", [])
        }

        for asset in assessment.get("georeferenced_assets", []):
            aid = asset["asset_id"]
            action = actions_by_id.get(aid, {})
            polygon_ring = asset.get("polygon_wgs84")

            if polygon_ring and len(polygon_ring) >= 4:
                geometry = {"type": "Polygon", "coordinates": [polygon_ring]}
            else:
                geometry = {
                    "type": "Point",
                    "coordinates": [asset.get("lon", 0.0), asset.get("lat", 0.0)],
                }

            features.append(
                {
                    "type": "Feature",
                    "id": aid,
                    "geometry": geometry,
                    "properties": {
                        "assessment_id": assessment.get("assessment_id"),
                        "asset_id": aid,
                        "label": asset.get("label"),
                        "damage_grade": asset.get("damage_grade"),
                        "damage_score": asset.get("damage_score"),
                        "priority_tier": action.get("priority_tier", "LOW"),
                        "risk_score": action.get("risk_score", 0.0),
                        "recommended_action": action.get("recommended_action", ""),
                    },
                }
            )

        for fac in assessment.get("spatial_impact", {}).get("nearby_facilities", []):
            features.append(
                {
                    "type": "Feature",
                    "id": fac.get("facility_id"),
                    "geometry": {
                        "type": "Point",
                        "coordinates": [fac.get("lon", 0.0), fac.get("lat", 0.0)],
                    },
                    "properties": {
                        "feature_category": "critical_facility",
                        "facility_id": fac.get("facility_id"),
                        "name": fac.get("name"),
                        "facility_type": fac.get("type"),
                        "at_risk": fac.get("at_risk", False),
                        "distance_to_hazard_m": fac.get("distance_to_hazard_m"),
                    },
                }
            )

        fc = {
            "type": "FeatureCollection",
            "metadata": {
                "assessment_id": assessment.get("assessment_id"),
                "crs": "EPSG:4326",
                "overall_severity": assessment.get("damage_assessment", {}).get("severity_grade"),
            },
            "features": features,
        }
        return json.dumps(fc, indent=2)
