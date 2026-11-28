"""
Pytest configuration and fixtures for InsureVisionAI backend tests.
Provides isolated temporary CSV storage and test-only fixture records.
"""

import os
import shutil
import tempfile
from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient

# API tests use isolated temporary CSV storage and must never reach Supabase.
os.environ["STORAGE_BACKEND"] = "csv"

from main import app
from services.csv_storage import CSVStorage, csv_storage
from utils.security import hash_password


@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    """Create an isolated test directory for CSV files during testing."""
    test_dir = tempfile.mkdtemp(prefix="insure_vision_ai_test_data_")
    test_path = Path(test_dir)

    # Repoint csv_storage singleton to test directory
    original_data_dir = csv_storage.data_dir
    csv_storage.data_dir = test_path
    csv_storage.initialize_storage()
    csv_storage.insert_record("users.csv", {
        "id": "TEST-USER-1",
        "name": "Test Driver",
        "email": "test.driver@example.com",
        "phone": "+1 555 0100",
        "password_hash": hash_password("test-password-123"),
        "vehicle_type": "Car",
        "vehicle_number": "TEST-001",
        "created_at": "2026-01-15T10:00:00Z",
    })
    csv_storage.insert_record("incidents.csv", {
        "id": "TEST-INC-1",
        "user_id": "TEST-USER-1",
        "date": "2026-01-22",
        "time": "14:45",
        "location": "Test Road",
        "severity": "Minor",
        "speed": "48 km/h",
        "speed_limit": "40 km/h",
        "braking": "Minor Delay",
        "signal": "Red",
        "impact": "Front Right",
        "status": "Analyzed",
        "created_at": "2026-01-22T14:45:00Z",
    })
    csv_storage.insert_record("fault_analysis.csv", {
        "id": "TEST-FA-1",
        "incident_id": "TEST-INC-1",
        "user_fault": "35",
        "other_fault": "65",
        "confidence": "87",
        "analysis_method": "Test fixture",
        "created_at": "2026-01-22T14:48:00Z",
    })
    for factor_id, factor, responsible in (
        ("TEST-FAC-1", "Excessive Speed", "Other Vehicle"),
        ("TEST-FAC-2", "Signal Violation", "Other Vehicle"),
        ("TEST-FAC-3", "Late Braking", "Your Vehicle"),
    ):
        csv_storage.insert_record("factors.csv", {
            "id": factor_id,
            "incident_id": "TEST-INC-1",
            "factor": factor,
            "responsible": responsible,
            "description": "Test fixture",
        })
    csv_storage.insert_record("insurance.csv", {
        "id": "TEST-INS-1",
        "user_id": "TEST-USER-1",
        "provider": "Test Insurance",
        "policy_number": "TEST-POLICY-1",
        "expiry_date": "2027-12-31",
        "vehicle_type": "Car",
        "coverage_type": "Comprehensive",
        "updated_at": "2026-01-15T10:00:00Z",
    })
    for contact_id, name, relationship in (
        ("TEST-CONT-1", "Test Contact One", "Family"),
        ("TEST-CONT-2", "Test Contact Two", "Friend"),
    ):
        csv_storage.insert_record("contacts.csv", {
            "id": contact_id,
            "user_id": "TEST-USER-1",
            "name": name,
            "relationship": relationship,
            "phone": "+1 555 0101",
        })
    for service_id, service_type, lat, lon in (
        ("TEST-SRV-1", "hospital", "12.9738", "77.6119"),
        ("TEST-SRV-2", "hospital", "12.9592", "77.6568"),
        ("TEST-SRV-3", "mechanic", "12.9784", "77.6408"),
    ):
        csv_storage.insert_record("services.csv", {
            "id": service_id,
            "type": service_type,
            "name": f"Test {service_type.title()}",
            "rating": "4.5",
            "distance_km": "2.0",
            "estimated_minutes": "10",
            "phone": "+1 555 0102",
            "address": "Test Address",
            "latitude": lat,
            "longitude": lon,
        })
    csv_storage.insert_record("safety_tips.csv", {
        "id": "TEST-TIP-1",
        "tip": "Drive safely.",
        "category": "Test",
    })

    yield

    # Clean up test files and restore
    csv_storage.data_dir = original_data_dir
    shutil.rmtree(test_dir, ignore_errors=True)


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Test client instance."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def user_auth_headers(client: TestClient) -> dict:
    """Login with the isolated test user and return Authorization Bearer headers."""
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "test.driver@example.com", "password": "test-password-123"}
    )
    assert resp.status_code == 200, f"Test user login failed: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def secondary_auth_headers(client: TestClient) -> dict:
    """Create a second distinct user and return their Authorization Bearer headers."""
    email = "secondary.driver@email.com"
    signup_resp = client.post(
        "/api/v1/auth/signup",
        json={
            "name": "Secondary Driver",
            "email": email,
            "password": "password123",
            "phone": "+91 99999 88888",
            "vehicle_type": "Two-Wheeler",
            "vehicle_number": "KA-05-XY-9000"
        }
    )
    # If already created in a previous test, login directly
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "password123"}
    )
    assert login_resp.status_code == 200, f"Secondary login failed: {login_resp.text}"
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
