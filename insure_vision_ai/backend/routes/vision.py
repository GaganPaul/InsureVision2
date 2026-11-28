"""Authenticated image-based vehicle damage assessment routes."""

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from pydantic import ValidationError

from models.schemas import VehicleDamageAssessmentResponse, VehicleDamageAnalysis
from services.csv_storage import csv_storage
from services.incident_service import incident_service
from services.vision_service import (
    ImageValidationError,
    MAX_IMAGE_BYTES,
    MAX_IMAGE_COUNT,
    MAX_TOTAL_IMAGE_BYTES,
    SUPPORTED_IMAGE_TYPES,
    VisionProviderError,
    analyze_vehicle_image,
    validate_image,
)
from utils.security import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/vision", tags=["Vehicle Damage Assessment"])
ASSESSMENTS_FILE = "vehicle_damage_assessments.csv"
MAX_CONCURRENT_ANALYSES = 3


def _response_from_record(record: Dict[str, str]) -> VehicleDamageAssessmentResponse:
    try:
        assessment = VehicleDamageAnalysis.model_validate_json(record["assessment_json"])
        return VehicleDamageAssessmentResponse(
            id=record["id"],
            incident_id=record.get("incident_id") or None,
            image_mime_type=record["image_mime_type"],
            assessment=assessment,
            created_at=record["created_at"],
        )
    except (KeyError, ValidationError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored damage assessment data is invalid.",
        ) from exc


async def _create_assessments(
    files: List[UploadFile],
    incident_id: Optional[str],
    current_user: Dict[str, Any],
) -> List[VehicleDamageAssessmentResponse]:
    if not files or len(files) > MAX_IMAGE_COUNT:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Upload between 1 and {MAX_IMAGE_COUNT} images per assessment.",
        )

    uploads = []
    total_bytes = 0
    for file in files:
        declared_mime_type = file.content_type or ""
        if declared_mime_type not in SUPPORTED_IMAGE_TYPES:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Upload JPEG, PNG, or WebP images only.",
            )
        image_bytes = await file.read(MAX_IMAGE_BYTES + 1)
        total_bytes += len(image_bytes)
        if total_bytes > MAX_TOTAL_IMAGE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="The combined image upload exceeds the 30 MB limit.",
            )
        try:
            mime_type = validate_image(image_bytes, declared_mime_type)
        except ImageValidationError as exc:
            error_status = (
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
                if len(image_bytes) > MAX_IMAGE_BYTES
                else status.HTTP_400_BAD_REQUEST
            )
            raise HTTPException(status_code=error_status, detail=str(exc)) from exc
        uploads.append((image_bytes, mime_type))

    user_id = str(current_user["id"])
    clean_incident_id = incident_id.strip() if incident_id else None
    if clean_incident_id and not incident_service.get_incident_by_id(clean_incident_id, user_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident not found or not accessible.",
        )

    semaphore = asyncio.Semaphore(MAX_CONCURRENT_ANALYSES)

    async def analyze(upload):
        async with semaphore:
            return await analyze_vehicle_image(upload[0], upload[1])

    try:
        analyses = await asyncio.gather(*(analyze(upload) for upload in uploads))
    except VisionProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    staged_records = []
    for (image_bytes, mime_type), assessment in zip(uploads, analyses):
        assessment_id = str(uuid.uuid4())
        extension = SUPPORTED_IMAGE_TYPES[mime_type][1]
        staged_records.append({
            "id": assessment_id,
            "user_id": user_id,
            "incident_id": clean_incident_id or "",
            "image_path": f"{user_id}/{assessment_id}.{extension}",
            "image_mime_type": mime_type,
            "assessment_json": assessment.model_dump_json(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

    uploaded_paths = []
    try:
        for record, (image_bytes, mime_type) in zip(staged_records, uploads):
            csv_storage.upload_damage_image(record["image_path"], image_bytes, mime_type)
            uploaded_paths.append(record["image_path"])
    except Exception as exc:
        for image_path in uploaded_paths:
            try:
                csv_storage.delete_damage_image(image_path)
            except Exception:
                logger.exception("Failed to remove a partially uploaded assessment image.")
        logger.exception("Failed to store vehicle damage assessment images.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Image storage is unavailable. The assessment was not saved.",
        ) from exc

    saved_records = []
    try:
        for record in staged_records:
            saved_records.append(csv_storage.insert_record(ASSESSMENTS_FILE, record))
    except Exception as exc:
        for saved in saved_records:
            try:
                csv_storage.delete_record(ASSESSMENTS_FILE, saved["id"])
            except Exception:
                logger.exception("Failed to remove a partially saved assessment record.")
        for image_path in uploaded_paths:
            try:
                csv_storage.delete_damage_image(image_path)
            except Exception:
                logger.exception("Failed to remove an orphaned assessment image.")
        logger.exception("Failed to persist vehicle damage assessments.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Assessment storage is unavailable. Please try again.",
        ) from exc

    return [_response_from_record(record) for record in saved_records]


@router.post(
    "/analyze-image",
    response_model=VehicleDamageAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_vehicle_damage_assessment(
    file: UploadFile = File(...),
    incident_id: Optional[str] = Form(None),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Compatibility endpoint for analyzing one image."""
    records = await _create_assessments([file], incident_id, current_user)
    return records[0]


@router.post(
    "/analyze-images",
    response_model=List[VehicleDamageAssessmentResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_vehicle_damage_assessments(
    files: List[UploadFile] = File(...),
    incident_id: Optional[str] = Form(None),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Analyze and persist up to six images linked to the same incident."""
    return await _create_assessments(files, incident_id, current_user)


@router.get("", response_model=List[VehicleDamageAssessmentResponse])
def list_vehicle_damage_assessments(
    limit: int = Query(20, ge=1, le=100),
    incident_id: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """List only assessments owned by the authenticated user."""
    filters = {"user_id": str(current_user["id"])}
    if incident_id:
        filters["incident_id"] = incident_id
    records = csv_storage.find_records(ASSESSMENTS_FILE, **filters)
    records.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return [_response_from_record(record) for record in records[:limit]]


@router.get("/{assessment_id}/image")
def get_vehicle_damage_image(
    assessment_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Stream a private assessment image to its owner."""
    records = csv_storage.find_records(
        ASSESSMENTS_FILE,
        id=assessment_id,
        user_id=str(current_user["id"]),
    )
    if not records:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    try:
        image_bytes = csv_storage.download_damage_image(records[0]["image_path"])
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment image not found.",
        ) from exc
    except Exception as exc:
        logger.exception("Failed to retrieve a vehicle damage assessment image.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Image storage is unavailable.",
        ) from exc
    return Response(
        content=image_bytes,
        media_type=records[0]["image_mime_type"],
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{assessment_id}", response_model=VehicleDamageAssessmentResponse)
def get_vehicle_damage_assessment(
    assessment_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Retrieve an assessment only when it belongs to the authenticated user."""
    records = csv_storage.find_records(
        ASSESSMENTS_FILE,
        id=assessment_id,
        user_id=str(current_user["id"]),
    )
    if not records:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found.",
        )
    return _response_from_record(records[0])
