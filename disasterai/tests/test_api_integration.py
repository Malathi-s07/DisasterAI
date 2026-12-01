def test_health_and_dashboard_routes(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"

    ui = client.get("/")
    assert ui.status_code == 200
    assert "DisasterAI Command Center" in ui.text


def test_full_assessment_api_lifecycle(client, sample_png_bytes: bytes, pre_png_bytes: bytes):
    files = {
        "post_image": ("post.png", sample_png_bytes, "image/png"),
        "pre_image": ("pre.png", pre_png_bytes, "image/png"),
    }
    data = {"center_lat": "13.0827", "center_lon": "80.2707", "gsd_meters": "0.5"}

    create_res = client.post("/api/v1/assessments", files=files, data=data)
    assert create_res.status_code == 201
    payload = create_res.json()
    aid = payload["assessment_id"]

    get_res = client.get(f"/api/v1/assessments/{aid}")
    assert get_res.status_code == 200

    layers_res = client.get(f"/api/v1/assessments/{aid}/map-layers")
    assert layers_res.status_code == 200
    assert layers_res.json()["type"] == "FeatureCollection"

    csv_res = client.get(f"/api/v1/assessments/{aid}/export/csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]

    geojson_res = client.get(f"/api/v1/assessments/{aid}/export/geojson")
    assert geojson_res.status_code == 200
