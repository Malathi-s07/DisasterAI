from pathlib import Path
from app.agents.orchestrator import DisasterOrchestrator
from app.response.exporters import AssessmentExporter


def test_orchestrator_end_to_end_and_exports(tmp_path: Path, sample_png_bytes: bytes, pre_png_bytes: bytes):
    orch = DisasterOrchestrator(storage_dir=tmp_path)
    report = orch.run_assessment(
        post_image_bytes=sample_png_bytes,
        post_filename="post_test.png",
        pre_image_bytes=pre_png_bytes,
        metadata={"center_lat": 13.05, "center_lon": 80.25, "gsd_meters": 0.4},
    )

    assert report["assessment_id"].startswith("DA-")
    assert len(report["agent_trace"]) == 5
    assert report["paired_pre_image"] is True

    csv_text = AssessmentExporter.to_csv(report)
    assert "priority_tier" in csv_text
    assert "ASSET-001" in csv_text

    geojson_text = AssessmentExporter.to_geojson(report)
    assert '"FeatureCollection"' in geojson_text
    assert '"EPSG:4326"' in geojson_text
