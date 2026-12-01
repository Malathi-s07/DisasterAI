import json
from typing import Any, Dict, Optional
from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, Response

from app.core.config import settings
from app.core.exceptions import ValidationError
from app.core.security import confine_path, validate_image_upload, validate_metadata_upload
from app.response.exporters import AssessmentExporter

router = APIRouter(prefix="/api/v1", tags=["DisasterAI"])


def _get_orchestrator(request: Request):
    return request.app.state.orchestrator


@router.post("/assessments")
async def create_assessment(
    request: Request,
    post_image: UploadFile = File(..., description="Post-disaster aerial or satellite image"),
    pre_image: Optional[UploadFile] = File(None, description="Optional pre-disaster baseline image"),
    metadata_file: Optional[UploadFile] = File(None, description="Optional JSON/GeoJSON telemetry metadata"),
    center_lat: Optional[float] = Form(None),
    center_lon: Optional[float] = Form(None),
    gsd_meters: Optional[float] = Form(None),
):
    orchestrator = _get_orchestrator(request)

    post_bytes = await post_image.read()
    safe_post_name = validate_image_upload(
        post_image.filename or "post.png", post_bytes, settings.MAX_IMAGE_BYTES
    )
    post_path = confine_path(orchestrator.uploads_dir, safe_post_name)
    post_path.write_bytes(post_bytes)

    pre_bytes: Optional[bytes] = None
    if pre_image is not None and pre_image.filename:
        pre_bytes = await pre_image.read()
        safe_pre_name = validate_image_upload(
            pre_image.filename, pre_bytes, settings.MAX_IMAGE_BYTES
        )
        pre_path = confine_path(orchestrator.uploads_dir, safe_pre_name)
        pre_path.write_bytes(pre_bytes)

    meta_dict: Dict[str, Any] = {}
    if metadata_file is not None and metadata_file.filename:
        meta_bytes = await metadata_file.read()
        validate_metadata_upload(metadata_file.filename, meta_bytes, settings.MAX_META_BYTES)
        try:
            parsed = json.loads(meta_bytes.decode("utf-8"))
            if isinstance(parsed, dict):
                meta_dict.update(parsed.get("properties", parsed))
        except Exception as exc:
            raise ValidationError(f"Invalid JSON metadata: {exc}")

    if center_lat is not None:
        meta_dict["center_lat"] = center_lat
    if center_lon is not None:
        meta_dict["center_lon"] = center_lon
    if gsd_meters is not None:
        meta_dict["gsd_meters"] = gsd_meters

    report = orchestrator.run_assessment(
        post_image_bytes=post_bytes,
        post_filename=safe_post_name,
        pre_image_bytes=pre_bytes,
        metadata=meta_dict,
    )
    return JSONResponse(status_code=201, content=report)


@router.get("/assessments")
async def list_assessments(request: Request):
    orchestrator = _get_orchestrator(request)
    return {"assessments": orchestrator.list_assessments()}


@router.get("/assessments/{assessment_id}")
async def get_assessment(request: Request, assessment_id: str):
    orchestrator = _get_orchestrator(request)
    return orchestrator.get_assessment(assessment_id)


@router.get("/assessments/{assessment_id}/map-layers")
async def get_map_layers(request: Request, assessment_id: str):
    orchestrator = _get_orchestrator(request)
    assessment = orchestrator.get_assessment(assessment_id)
    geojson_str = AssessmentExporter.to_geojson(assessment)
    return JSONResponse(content=json.loads(geojson_str))


@router.get("/assessments/{assessment_id}/export/csv")
async def export_csv(request: Request, assessment_id: str):
    orchestrator = _get_orchestrator(request)
    assessment = orchestrator.get_assessment(assessment_id)
    csv_content = AssessmentExporter.to_csv(assessment)
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{assessment_id}_response_plan.csv"'},
    )


@router.get("/assessments/{assessment_id}/export/geojson")
async def export_geojson(request: Request, assessment_id: str):
    orchestrator = _get_orchestrator(request)
    assessment = orchestrator.get_assessment(assessment_id)
    geojson_content = AssessmentExporter.to_geojson(assessment)
    return Response(
        content=geojson_content,
        media_type="application/geo+json",
        headers={"Content-Disposition": f'attachment; filename="{assessment_id}_layers.geojson"'},
    )
