"""Tests for authenticated vehicle damage assessment."""

import asyncio
import re
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from models.schemas import VehicleDamageAnalysis, VehicleDamageItem
from services.report_service import report_service
from services.report_pdf import _damage_severity_chart, _fault_chart
from services import vision_service


def _png_image() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (4, 4), color="blue").save(buffer, format="PNG")
    return buffer.getvalue()


def test_validate_image_rejects_mime_mismatch_and_oversize():
    image = _png_image()

    try:
        vision_service.validate_image(image, "image/jpeg")
    except vision_service.ImageValidationError as exc:
        assert "does not match" in str(exc)
    else:
        raise AssertionError("A declared MIME type that mismatches image bytes was accepted.")

    try:
        vision_service.validate_image(b"x" * (vision_service.MAX_IMAGE_BYTES + 1), "image/png")
    except vision_service.ImageValidationError as exc:
        assert "10 MB" in str(exc)
    else:
        raise AssertionError("An oversized image was accepted.")


def test_analyze_vehicle_image_uses_configured_default_model(monkeypatch):
    class FakeResponse:
        status_code = 200
        is_error = False

        @staticmethod
        def json():
            return {
                "candidates": [{
                    "content": {
                        "parts": [{
                            "text": (
                                '{"vehicle_detected":true,"vehicle_type":"Car",'
                                '"vehicle_category":"passenger","image_suitable":true,'
                                '"summary":"Visible vehicle with a small dent.",'
                                '"damages":[{"component":"door","damage_type":"dent",'
                                '"severity":"minor","description":"Small visible dent.",'
                                '"confidence":87}],"limitations":["Only visible surfaces assessed."]}'
                            )
                        }]
                    }
                }]
            }

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, *, headers, json):
            assert url.endswith("/models/gemini-3.5-flash-lite:generateContent")
            assert headers["x-goog-api-key"] == "test-key"
            assert json["generationConfig"]["responseMimeType"] == "application/json"
            return FakeResponse()

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr(vision_service.httpx, "AsyncClient", lambda **_kwargs: FakeClient())

    result = asyncio.run(vision_service.analyze_vehicle_image(_png_image(), "image/png"))
    assert result.vehicle_detected is True
    assert result.damages[0].confidence == 87


def test_vision_upload_persists_result_and_scopes_history(
    client: TestClient,
    user_auth_headers: dict,
    secondary_auth_headers: dict,
    monkeypatch,
):
    async def fake_analyze(_image_bytes, _mime_type):
        return VehicleDamageAnalysis(
            vehicle_detected=True,
            vehicle_type="Car",
            vehicle_category="passenger",
            image_suitable=True,
            summary="A visible dent is present.",
            damages=[VehicleDamageItem(
                component="door",
                damage_type="dent",
                severity="minor",
                description="Small dent on the door.",
                confidence=85,
                repair_estimate_inr=None,
            )],
            repair_estimate_inr=None,
            limitations=["Only visible surfaces assessed."],
        )

    monkeypatch.setattr("routes.vision.analyze_vehicle_image", fake_analyze)
    response = client.post(
        "/api/v1/vision/analyze-image",
        headers=user_auth_headers,
        files={"file": ("vehicle.png", _png_image(), "image/png")},
    )

    assert response.status_code == 201, response.text
    assessment = response.json()
    assert assessment["assessment"]["damages"][0]["component"] == "door"

    own_history = client.get("/api/v1/vision", headers=user_auth_headers)
    other_history = client.get("/api/v1/vision", headers=secondary_auth_headers)
    assert [item["id"] for item in own_history.json()] == [assessment["id"]]
    assert other_history.json() == []


def test_vision_upload_rejects_invalid_image_before_analysis(
    client: TestClient,
    user_auth_headers: dict,
):
    response = client.post(
        "/api/v1/vision/analyze-image",
        headers=user_auth_headers,
        files={"file": ("vehicle.png", b"not an image", "image/png")},
    )

    assert response.status_code == 400
    assert "valid supported image" in response.json()["detail"]


def test_vision_upload_surfaces_gemini_provider_error(
    client: TestClient,
    user_auth_headers: dict,
    monkeypatch,
):
    async def unavailable(_image_bytes, _mime_type):
        raise vision_service.VisionProviderError("Gemini is rate limited.")

    monkeypatch.setattr("routes.vision.analyze_vehicle_image", unavailable)
    response = client.post(
        "/api/v1/vision/analyze-image",
        headers=user_auth_headers,
        files={"file": ("vehicle.png", _png_image(), "image/png")},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Gemini is rate limited."


def test_multiple_images_link_to_incident_and_appear_in_pdf(
    client: TestClient,
    user_auth_headers: dict,
    secondary_auth_headers: dict,
    monkeypatch,
):
    async def fake_analyze(_image_bytes, _mime_type):
        return VehicleDamageAnalysis(
            vehicle_detected=True,
            vehicle_type="Car",
            vehicle_category="passenger",
            image_suitable=True,
            summary="A visible dent is present.",
            damages=[VehicleDamageItem(
                component="door",
                damage_type="dent",
                severity="minor",
                description="Small dent on the door.",
                confidence=85,
                repair_estimate_inr="INR 5,000-8,000",
            )],
            repair_estimate_inr="INR 5,000-8,000",
            limitations=["Only visible surfaces assessed."],
        )

    monkeypatch.setattr("routes.vision.analyze_vehicle_image", fake_analyze)
    image = _png_image()
    response = client.post(
        "/api/v1/vision/analyze-images",
        headers=user_auth_headers,
        data={"incident_id": "TEST-INC-1"},
        files=[
            ("files", ("front.png", image, "image/png")),
            ("files", ("side.png", image, "image/png")),
        ],
    )

    assert response.status_code == 201, response.text
    records = response.json()
    assert len(records) == 2
    assert all(record["incident_id"] == "TEST-INC-1" for record in records)

    image_response = client.get(
        f"/api/v1/vision/{records[0]['id']}/image",
        headers=user_auth_headers,
    )
    assert image_response.status_code == 200
    assert image_response.content == image
    assert client.get(
        f"/api/v1/vision/{records[0]['id']}/image",
        headers=secondary_auth_headers,
    ).status_code == 404

    json_report = client.get("/api/v1/reports/TEST-INC-1", headers=user_auth_headers)
    assert json_report.status_code == 200
    report = json_report.json()
    linked_ids = {item["id"] for item in report["damage_assessments"]}
    assert {record["id"] for record in records}.issubset(linked_ids)
    assert "image_path" not in str(report)

    pdf_report = client.get(
        "/api/v1/reports/TEST-INC-1/download?format=pdf",
        headers=user_auth_headers,
    )
    assert pdf_report.status_code == 200, pdf_report.text
    assert pdf_report.content.startswith(b"%PDF-1.4")
    assert len(pdf_report.content) > 2500


def test_chat_uses_only_owned_incident_context(
    client: TestClient,
    user_auth_headers: dict,
    secondary_auth_headers: dict,
):
    response = client.post(
        "/api/v1/chat",
        headers=user_auth_headers,
        json={"message": "Summarize my incident report", "incident_id": "TEST-INC-1"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["incident_context"]["id"] == "TEST-INC-1"
    assert data["incident_context"]["location"] == "Test Road"
    assert any(link["label"] == "Add damage photos" for link in data["suggested_links"])
    assert "damage image(s) are linked" in data["reply"]

    wrong_owner = client.post(
        "/api/v1/chat",
        headers=secondary_auth_headers,
        json={"message": "Summarize this incident", "incident_id": "TEST-INC-1"},
    )
    assert wrong_owner.status_code == 404

    unauthenticated = client.post(
        "/api/v1/chat",
        json={"message": "Summarize this incident", "incident_id": "TEST-INC-1"},
    )
    assert unauthenticated.status_code == 401


def test_detailed_pdf_report_paginates_long_factor_sections():
    report_data = {
        "incident": {
            "id": "INC-LONG-REPORT",
            "date": "2026-11-28",
            "time": "10:30",
            "location": "Test road",
            "severity": "Moderate",
            "status": "Analyzed",
        },
        "user": {"name": "Test Driver", "vehicle_type": "Car"},
        "analysis": {
            "user_fault_percentage": 35,
            "other_vehicle_fault_percentage": 65,
            "confidence": 80,
            "factors": [{
                "factor": f"Factor {index}",
                "responsible": "Telemetry",
                "description": "Detailed observation " * 25,
            } for index in range(50)],
        },
        "insurance": None,
        "damage_assessments": [],
        "next_steps": ["Review the recorded details."],
        "generated_at": "2026-11-28T10:30:00+00:00",
        "disclaimer": "This report is not a legal determination.",
    }

    pdf = report_service.generate_pdf_report(report_data)
    page_counts = [int(value) for value in re.findall(rb"/Count (\d+)", pdf)]

    assert pdf.startswith(b"%PDF-1.4")
    assert any(page_count > 1 for page_count in page_counts)


def test_report_infographics_show_fault_split_and_damage_severity_counts():
    fault_chart = _fault_chart(35, 65, 240, 92)
    fault_labels = [shape.text for shape in fault_chart.contents if hasattr(shape, "text")]
    assert "Your vehicle  35%" in fault_labels
    assert "Other vehicle  65%" in fault_labels

    severity_chart = _damage_severity_chart([
        {"assessment": {"damages": [
            {"severity": "Severe"},
            {"severity": "Critical"},
            {"severity": "Moderate"},
            {"severity": "Minor"},
            {"severity": "Unspecified"},
        ]}},
    ], 240, 92)
    severity_labels = [shape.text for shape in severity_chart.contents if hasattr(shape, "text")]
    assert severity_labels == [
        "DAMAGE FINDINGS",
        "Severe", "2",
        "Moderate", "1",
        "Minor", "1",
        "Other", "1",
    ]
    title = next(shape for shape in severity_chart.contents if getattr(shape, "text", None) == "DAMAGE FINDINGS")
    severe_count = next(shape for shape in severity_chart.contents if getattr(shape, "text", None) == "2")
    assert title.y > severe_count.y

    empty_chart = _damage_severity_chart([], 240, 92)
    empty_labels = [shape.text for shape in empty_chart.contents if hasattr(shape, "text")]
    assert empty_labels == ["DAMAGE FINDINGS", "No damage findings recorded"]
