"""Supabase Postgres persistence adapter with the CSVStorage service interface."""

import json
import os
from datetime import date, datetime, time
from pathlib import PurePosixPath
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlparse

TABLES = {
    "users.csv": "users",
    "incidents.csv": "incidents",
    "fault_analysis.csv": "fault_analysis",
    "factors.csv": "factors",
    "insurance.csv": "insurance",
    "services.csv": "services",
    "safety_tips.csv": "safety_tips",
    "contacts.csv": "contacts",
    "sos_requests.csv": "sos_requests",
    "assistance_requests.csv": "assistance_requests",
    "vehicle_damage_assessments.csv": "vehicle_damage_assessments",
}

TIMESTAMP_FIELDS = {"created_at", "updated_at"}
DATE_FIELDS = {"expiry_date"}
INTEGER_FIELDS = {"user_fault", "other_fault", "confidence"}
NULLABLE_FIELDS = {"incident_id", "latitude", "longitude"}
JSON_FIELDS = {"assessment_json"}
IMAGE_BUCKET = "vehicle-damage-images"
NUMERIC_FIELDS = {
    "rating": float,
    "distance_km": float,
    "estimated_minutes": int,
    "latitude": float,
    "longitude": float,
}


class SupabaseStorage:
    """Persist records in Supabase while preserving the existing storage API."""

    def __init__(self) -> None:
        self._client = None

    def initialize_storage(self) -> None:
        url = os.getenv("SUPABASE_URL", "").strip()
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        if not url or not key:
            raise RuntimeError(
                "Supabase storage is selected but SUPABASE_URL or "
                "SUPABASE_SERVICE_ROLE_KEY is missing."
            )
        if "your-project" in url.lower() or "replace-with-" in url.lower():
            raise RuntimeError("SUPABASE_URL must be configured with a real project URL.")
        if key.lower().startswith("replace-with-"):
            raise RuntimeError(
                "SUPABASE_SERVICE_ROLE_KEY must be configured with a real server-side key."
            )
        if (
            os.getenv("APP_ENV", "development").strip().lower() == "production"
            and urlparse(url).scheme != "https"
        ):
            raise RuntimeError("SUPABASE_URL must use HTTPS in production.")
        # Supabase's dashboard also shows REST endpoint URLs ending in /rest/v1.
        # The Python client appends that path itself, so normalize those URLs.
        url = url.rstrip("/")
        if url.endswith("/rest/v1"):
            url = url[:-len("/rest/v1")]
        try:
            from supabase import create_client
        except ImportError as exc:
            raise RuntimeError(
                "Supabase storage requires the 'supabase' package. "
                "Install backend/requirements.txt."
            ) from exc

        self._client = create_client(url, key)
        self._table("users.csv").select("id").limit(1).execute()

    def _table(self, filename: str):
        if filename not in TABLES:
            raise ValueError(f"Unknown CSV file schema: {filename}")
        if self._client is None:
            raise RuntimeError("Supabase storage is not initialized.")
        return self._client.table(TABLES[filename])

    def verify_schema(self, *, require_image_bucket: bool = False) -> None:
        """Check all mapped columns and the private image bucket before import."""
        if self._client is None:
            raise RuntimeError("Supabase storage is not initialized.")

        from services.csv_storage import CSV_SCHEMAS

        for filename, columns in CSV_SCHEMAS.items():
            self._table(filename).select(",".join(columns)).limit(0).execute()

        if require_image_bucket:
            self._client.storage.from_(IMAGE_BUCKET).list("", {"limit": 1})

    @staticmethod
    def _to_database_value(field: str, value: Any) -> Any:
        if value is None or value == "":
            return None if field in NULLABLE_FIELDS else ""
        if field in JSON_FIELDS:
            parsed = json.loads(value) if isinstance(value, str) else value
            if not isinstance(parsed, dict):
                raise ValueError("JSON database values must be objects.")
            return parsed
        if field in TIMESTAMP_FIELDS:
            if isinstance(value, datetime):
                return value.isoformat()
            return datetime.fromisoformat(str(value).replace("Z", "+00:00")).isoformat()
        if field in DATE_FIELDS:
            if isinstance(value, date):
                return value.isoformat()
            return date.fromisoformat(str(value)).isoformat()
        if field in INTEGER_FIELDS:
            return int(value)
        if field in NUMERIC_FIELDS:
            return NUMERIC_FIELDS[field](value)
        if isinstance(value, (date, time)):
            return value.isoformat()
        return str(value)

    @staticmethod
    def _from_database_record(record: Any) -> Dict[str, str]:
        if not isinstance(record, dict):
            raise TypeError("Supabase returned a non-object database record.")
        return {
            key: (
                "" if value is None else json.dumps(value)
                if key in JSON_FIELDS else str(value)
            )
            for key, value in record.items()
        }

    def load_all(self, filename: str) -> List[Dict[str, str]]:
        return [
            self._from_database_record(record)
            for record in self._select_all(self._table(filename).select("*"))
        ]

    def get_by_id(
        self,
        filename: str,
        record_id: str,
        id_field: str = "id",
    ) -> Optional[Dict[str, str]]:
        response = self._table(filename).select("*").eq(id_field, str(record_id)).limit(1).execute()
        return self._from_database_record(response.data[0]) if response.data else None

    def find_records(self, filename: str, **kwargs: Any) -> List[Dict[str, str]]:
        query = self._table(filename).select("*")
        for field, value in kwargs.items():
            query = query.eq(field, str(value))
        return [self._from_database_record(record) for record in self._select_all(query)]

    @staticmethod
    def _select_all(query) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        page_size = 1000
        offset = 0
        while True:
            response = query.range(offset, offset + page_size - 1).execute()
            page = response.data
            rows.extend(page)
            if len(page) < page_size:
                return rows
            offset += page_size

    def filter_records(
        self,
        filename: str,
        predicate: Callable[[Dict[str, str]], bool],
    ) -> List[Dict[str, str]]:
        return [record for record in self.load_all(filename) if predicate(record)]

    def insert_record(self, filename: str, record: Dict[str, Any]) -> Dict[str, str]:
        from services.csv_storage import CSV_SCHEMAS

        headers = CSV_SCHEMAS.get(filename)
        if not headers:
            raise ValueError(f"Unknown CSV file schema: {filename}")
        payload = {
            field: self._to_database_value(field, record.get(field))
            for field in headers
            if field in record
        }
        response = self._table(filename).insert(payload).select("*").single().execute()
        return self._from_database_record(response.data)

    def update_record(
        self,
        filename: str,
        record_id: str,
        updates: Dict[str, Any],
        id_field: str = "id",
    ) -> Optional[Dict[str, str]]:
        from services.csv_storage import CSV_SCHEMAS

        headers = CSV_SCHEMAS.get(filename)
        if not headers:
            raise ValueError(f"Unknown CSV file schema: {filename}")
        payload = {
            field: self._to_database_value(field, value)
            for field, value in updates.items()
            if field in headers and value is not None
        }
        if not payload:
            return self.get_by_id(filename, record_id, id_field)
        response = (
            self._table(filename)
            .update(payload)
            .eq(id_field, str(record_id))
            .select("*")
            .limit(1)
            .execute()
        )
        return self._from_database_record(response.data[0]) if response.data else None

    def delete_record(self, filename: str, record_id: str, id_field: str = "id") -> bool:
        response = (
            self._table(filename)
            .delete()
            .eq(id_field, str(record_id))
            .select(id_field)
            .execute()
        )
        return bool(response.data)

    def upload_damage_image(self, image_path: str, image_bytes: bytes, mime_type: str) -> str:
        if self._client is None:
            raise RuntimeError("Supabase storage is not initialized.")
        self._validate_damage_image_path(image_path)
        self._client.storage.from_(IMAGE_BUCKET).upload(
            image_path,
            image_bytes,
            {"content-type": mime_type, "upsert": "false"},
        )
        return image_path

    def delete_damage_image(self, image_path: str) -> bool:
        if self._client is None:
            raise RuntimeError("Supabase storage is not initialized.")
        self._validate_damage_image_path(image_path)
        self._client.storage.from_(IMAGE_BUCKET).remove([image_path])
        return True

    def damage_image_exists(self, image_path: str) -> bool:
        if self._client is None:
            raise RuntimeError("Supabase storage is not initialized.")
        self._validate_damage_image_path(image_path)
        return bool(self._client.storage.from_(IMAGE_BUCKET).exists(image_path))

    def download_damage_image(self, image_path: str) -> bytes:
        if self._client is None:
            raise RuntimeError("Supabase storage is not initialized.")
        self._validate_damage_image_path(image_path)
        image_bytes = self._client.storage.from_(IMAGE_BUCKET).download(image_path)
        if not isinstance(image_bytes, bytes):
            raise TypeError("Supabase returned a non-binary image.")
        return image_bytes

    @staticmethod
    def _validate_damage_image_path(image_path: str) -> None:
        relative_path = PurePosixPath(image_path)
        if (
            not image_path
            or relative_path.is_absolute()
            or ".." in relative_path.parts
        ):
            raise ValueError("Invalid image storage path.")
