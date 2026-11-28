"""
Authentication and System Health Tests for InsureVisionAI.
"""

from fastapi.testclient import TestClient
import pytest

from main import _resolve_allowed_origins, _validate_gemini_configuration
from utils.security import _resolve_jwt_secret


def test_health_endpoint(client: TestClient):
    """Verify system health endpoint returns expected payload and status."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["application"] == "InsureVisionAI"
    assert data["storage"] == "CSV"
    assert data["version"] == "1.0.0"


def test_production_cors_requires_a_specific_frontend_origin():
    assert _resolve_allowed_origins(
        "production",
        "https://frontend.example.com",
    ) == ["https://frontend.example.com"]
    with pytest.raises(RuntimeError, match="ALLOWED_ORIGINS"):
        _resolve_allowed_origins("production", "")
    with pytest.raises(RuntimeError, match="Wildcard"):
        _resolve_allowed_origins("production", "*")
    with pytest.raises(RuntimeError, match="without paths"):
        _resolve_allowed_origins(
            "production",
            "https://frontend.example.com/path",
        )


def test_production_requires_gemini_api_key():
    _validate_gemini_configuration("development", "")
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        _validate_gemini_configuration("production", "")
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        _validate_gemini_configuration("production", "replace-with-gemini-key")
    _validate_gemini_configuration("production", "configured-test-key")


def test_production_jwt_secret_rejects_missing_or_placeholder_values():
    with pytest.raises(RuntimeError, match="32 characters"):
        _resolve_jwt_secret("short", "production")
    with pytest.raises(RuntimeError, match="32 characters"):
        _resolve_jwt_secret(
            "replace-with-a-random-secret-at-least-32-characters",
            "production",
        )
    assert len(_resolve_jwt_secret("x" * 32, "production")) == 32


def test_login_success(client: TestClient):
    """Verify a registered user can authenticate."""
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "test.driver@example.com", "password": "test-password-123"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_invalid_password(client: TestClient):
    """Verify authentication fails for incorrect password."""
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "test.driver@example.com", "password": "wrongpassword"}
    )
    assert response.status_code == 401
    assert "Invalid email or password" in response.json()["detail"]


def test_login_nonexistent_user(client: TestClient):
    """Verify authentication fails for non-existent user."""
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "unknown.user@email.com", "password": "password"}
    )
    assert response.status_code == 401


def test_signup_success(client: TestClient):
    """Verify successful registration of a new user."""
    payload = {
        "name": "Ananya Roy",
        "email": "ananya.roy@email.com",
        "password": "securepassword99",
        "phone": "+91 98111 22233",
        "vehicle_type": "Sedan",
        "vehicle_number": "KA-03-AB-1234"
    }
    response = client.post("/api/v1/auth/signup", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "ananya.roy@email.com"
    assert data["name"] == "Ananya Roy"
    assert "password_hash" not in data  # Never expose password hash!
    assert "id" in data


def test_signup_duplicate_email_rejection(client: TestClient):
    """Verify duplicate signup attempts with existing email are rejected."""
    payload = {
        "name": "Duplicate Tester",
        "email": "test.driver@example.com",
        "password": "anyPassword123"
    }
    response = client.post("/api/v1/auth/signup", json=payload)
    assert response.status_code == 400
    assert "already exists" in response.json()["detail"]


def test_get_current_user_profile(client: TestClient, user_auth_headers: dict):
    """Verify authenticated user can retrieve their profile."""
    response = client.get("/api/v1/auth/me", headers=user_auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "test.driver@example.com"
    assert "password_hash" not in data


def test_unauthorized_access_rejected(client: TestClient):
    """Verify protected endpoints reject requests lacking valid bearer token."""
    response = client.get("/api/v1/auth/me")
    assert response.status_code in (401, 403)


def test_invalid_bearer_token(client: TestClient):
    """Verify forged/invalid bearer token returns 401."""
    headers = {"Authorization": "Bearer invalid.forged.jwt.token"}
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 401
