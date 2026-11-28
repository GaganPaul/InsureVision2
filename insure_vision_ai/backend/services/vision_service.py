"""Image validation and Gemini-powered vehicle damage analysis."""

import base64
import json
import os
import warnings
from io import BytesIO
from urllib.parse import quote

import httpx
from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError

from models.schemas import VehicleDamageAnalysis

GEMINI_MODEL_DEFAULT = "gemini-3.5-flash-lite"
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_COUNT = 6
MAX_TOTAL_IMAGE_BYTES = 30 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
SUPPORTED_IMAGE_TYPES = {
    "image/jpeg": ("JPEG", "jpg"),
    "image/png": ("PNG", "png"),
    "image/webp": ("WEBP", "webp"),
}


class ImageValidationError(ValueError):
    """Raised when an upload is not an allowed, decodable image."""


class VisionProviderError(RuntimeError):
    """Raised when Gemini cannot return a valid assessment."""


def validate_image(image_bytes: bytes, declared_mime_type: str) -> str:
    if declared_mime_type not in SUPPORTED_IMAGE_TYPES:
        raise ImageValidationError("Upload a JPEG, PNG, or WebP image.")
    if not image_bytes:
        raise ImageValidationError("The uploaded image is empty.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ImageValidationError("Image exceeds the 10 MB upload limit.")

    expected_format = SUPPORTED_IMAGE_TYPES[declared_mime_type][0]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(image_bytes)) as image:
                detected_format = image.format
                width, height = image.size
                image.verify()
            if width * height > MAX_IMAGE_PIXELS:
                raise ImageValidationError("Image dimensions exceed the supported limit.")
            with Image.open(BytesIO(image_bytes)) as image:
                image.load()
    except ImageValidationError:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
        ValueError,
    ) as exc:
        raise ImageValidationError("The uploaded file is not a valid supported image.") from exc

    if detected_format != expected_format:
        raise ImageValidationError("The image content does not match its declared file type.")
    return declared_mime_type


def _damage_response_schema() -> dict:
    damage_item = {
        "type": "OBJECT",
        "properties": {
            "component": {"type": "STRING"},
            "damage_type": {"type": "STRING"},
            "severity": {
                "type": "STRING",
                "enum": ["minor", "moderate", "severe", "unknown"],
            },
            "description": {"type": "STRING"},
            "confidence": {"type": "INTEGER"},
            "repair_estimate_inr": {"type": "STRING", "nullable": True},
        },
        "required": [
            "component",
            "damage_type",
            "severity",
            "description",
            "confidence",
        ],
    }
    return {
        "type": "OBJECT",
        "properties": {
            "vehicle_detected": {"type": "BOOLEAN"},
            "vehicle_type": {"type": "STRING"},
            "vehicle_category": {"type": "STRING"},
            "image_suitable": {"type": "BOOLEAN"},
            "summary": {"type": "STRING"},
            "damages": {"type": "ARRAY", "items": damage_item},
            "repair_estimate_inr": {"type": "STRING", "nullable": True},
            "limitations": {"type": "ARRAY", "items": {"type": "STRING"}},
        },
        "required": [
            "vehicle_detected",
            "vehicle_type",
            "vehicle_category",
            "image_suitable",
            "summary",
            "damages",
            "limitations",
        ],
    }


def _assessment_prompt() -> str:
    return (
        "Assess only visible vehicle damage in this image. Do not infer hidden "
        "damage, causes, liability, or facts not visible. If there is no vehicle "
        "or the image is unsuitable, set vehicle_detected/image_suitable "
        "appropriately, return an empty damages array, and explain why in "
        "limitations. For each visible damage, identify component, damage type, "
        "severity (minor, moderate, severe, or unknown), a concise visual "
        "description, and confidence from 0 to 100. Provide repair cost ranges "
        "in INR only as rough preliminary estimates when supportable; otherwise "
        "omit them. State uncertainty and that an in-person inspection is needed. "
        "This is not a legal or insurance determination."
    )


async def analyze_vehicle_image(image_bytes: bytes, mime_type: str) -> VehicleDamageAnalysis:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key.startswith("replace-with-"):
        raise VisionProviderError("Configure GEMINI_API_KEY on the backend before using image assessment.")

    model = os.getenv("GEMINI_MODEL", GEMINI_MODEL_DEFAULT).strip() or GEMINI_MODEL_DEFAULT
    model_path = quote(model, safe="-.")
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model_path}:generateContent"
    )
    payload = {
        "contents": [{
            "role": "user",
            "parts": [
                {"text": _assessment_prompt()},
                {
                    "inlineData": {
                        "mimeType": mime_type,
                        "data": base64.b64encode(image_bytes).decode("ascii"),
                    }
                },
            ],
        }],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": _damage_response_schema(),
            "temperature": 0.1,
            "maxOutputTokens": 2048,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=75.0) as client:
            response = await client.post(
                endpoint,
                headers={"x-goog-api-key": api_key},
                json=payload,
            )
    except httpx.TimeoutException as exc:
        raise VisionProviderError("Gemini image analysis timed out. Please try again.") from exc
    except httpx.RequestError as exc:
        raise VisionProviderError("Gemini image analysis is temporarily unavailable.") from exc

    if response.status_code == 429:
        raise VisionProviderError("Gemini is rate limited. Please try again shortly.")
    if response.is_error:
        raise VisionProviderError(
            f"Gemini image analysis failed (HTTP {response.status_code})."
        )

    try:
        response_data = response.json()
        parts = response_data["candidates"][0]["content"]["parts"]
        response_text = next(part["text"] for part in parts if "text" in part)
        assessment_data = json.loads(response_text)
        return VehicleDamageAnalysis.model_validate(assessment_data)
    except (
        KeyError,
        IndexError,
        StopIteration,
        json.JSONDecodeError,
        ValidationError,
        TypeError,
    ) as exc:
        raise VisionProviderError("Gemini returned an invalid assessment response.") from exc
