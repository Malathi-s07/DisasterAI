from app.geospatial.georef import GeoReferencer
from app.geospatial.spatial_analysis import SpatialAnalyzer
from app.response.prioritization import RiskPrioritizer


def test_pixel_to_wgs84_center_maps_to_frame_origin():
    geo = GeoReferencer()
    frame = geo.build_frame({"center_lat": 13.0827, "center_lon": 80.2707, "gsd_meters": 0.5})
    lat, lon = geo.pixel_to_wgs84(250, 250, 500, 500, frame)
    assert abs(lat - 13.0827) < 1e-6
    assert abs(lon - 80.2707) < 1e-6


def test_spatial_analyzer_and_risk_prioritizer():
    geo = GeoReferencer()
    frame = geo.build_frame({"center_lat": 13.0827, "center_lon": 80.2707})
    analyzer = SpatialAnalyzer()
    impact = analyzer.analyze(frame, [(13.0827, 80.2707)], flood_coverage_pct=48.0)

    assert impact.road_corridor_status == "IMPACTED_FLOODED"
    assert len(impact.nearby_facilities) >= 3

    prioritizer = RiskPrioritizer()
    score, tier, rationale = prioritizer.score_asset(
        damage_score=0.85,
        flood_coverage_pct=48.0,
        nearest_facility_dist_m=120.0,
        road_status=impact.road_corridor_status,
        asset_label="hospital",
    )
    assert tier == "CRITICAL"
    assert score >= 75.0
    assert len(rationale) >= 2
