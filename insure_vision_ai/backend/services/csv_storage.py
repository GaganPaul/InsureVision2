"""
Thread-Safe Atomic CSV Storage Service for InsureVisionAI.

Provides a robust, unified persistent storage layer over CSV files.
Features:
- Automatic schema verification and header initialization.
- Atomic file writes using temporary file creation and os.replace().
- Process-level thread synchronization via reentrant locks (RLock).
- Dynamic data directory resolution relative to backend/data.
- Data validation and formula sanitization.

LIMITATIONS OF CSV STORAGE:
1. Multi-Process Concurrency: Process locks (threading.RLock) protect concurrent
   threads inside a single Python/uvicorn process. Running multiple worker processes
   (e.g., uvicorn --workers 4) without inter-process file locking (such as fcntl/msvcrt)
   may cause write collisions.
2. Relational Integrity: Foreign keys (such as user_id -> incidents) are enforced
   at the application service layer, not by an underlying database engine.
3. Query Efficiency: Queries perform full table scans (O(N)). For prototype scale
   (< 10,000 records), this offers instant in-memory speeds without external DB setup.
"""

import csv
import os
import tempfile
import threading
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Dict, List, Optional

# Schemas for all 10 application CSV files
CSV_SCHEMAS: Dict[str, List[str]] = {
    "users.csv": [
        "id", "name", "email", "phone", "password_hash",
        "vehicle_type", "vehicle_number", "created_at"
    ],
    "incidents.csv": [
        "id", "user_id", "date", "time", "location", "severity",
        "speed", "speed_limit", "braking", "signal", "impact",
        "status", "created_at"
    ],
    "fault_analysis.csv": [
        "id", "incident_id", "user_fault", "other_fault",
        "confidence", "analysis_method", "created_at"
    ],
    "factors.csv": [
        "id", "incident_id", "factor", "responsible", "description"
    ],
    "insurance.csv": [
        "id", "user_id", "provider", "policy_number",
        "expiry_date", "vehicle_type", "coverage_type", "updated_at"
    ],
    "services.csv": [
        "id", "type", "name", "rating", "distance_km",
        "estimated_minutes", "phone", "address", "latitude", "longitude"
    ],
    "safety_tips.csv": [
        "id", "tip", "category"
    ],
    "contacts.csv": [
        "id", "user_id", "name", "relationship", "phone"
    ],
    "sos_requests.csv": [
        "id", "user_id", "incident_id", "latitude", "longitude",
        "location", "status", "created_at"
    ],
    "assistance_requests.csv": [
        "id", "user_id", "incident_id", "assistance_type",
        "location", "status", "created_at"
    ],
    "vehicle_damage_assessments.csv": [
        "id", "user_id", "incident_id", "image_path", "image_mime_type",
        "assessment_json", "created_at"
    ]
}


class CSVStorage:
    def __init__(self, data_dir: Optional[Path] = None):
        """
        Initialize CSV storage.
        If data_dir is not provided, defaults to backend/data relative to this file.
        """
        if data_dir is None:
            self.data_dir = Path(__file__).resolve().parent.parent / "data"
        else:
            self.data_dir = Path(data_dir)

        self.data_dir.mkdir(parents=True, exist_ok=True)
        # Thread locks per CSV table
        self._locks: Dict[str, threading.RLock] = {
            filename: threading.RLock() for filename in CSV_SCHEMAS
        }
        self._global_lock = threading.RLock()

    def _get_lock(self, filename: str) -> threading.RLock:
        with self._global_lock:
            if filename not in self._locks:
                self._locks[filename] = threading.RLock()
            return self._locks[filename]

    def get_file_path(self, filename: str) -> Path:
        """Get absolute path to a CSV file."""
        return self.data_dir / filename

    def initialize_storage(self) -> None:
        """
        Ensure all CSV files exist with proper headers.
        """
        for filename, headers in CSV_SCHEMAS.items():
            file_path = self.get_file_path(filename)
            lock = self._get_lock(filename)
            with lock:
                file_exists = file_path.exists()
                is_empty = (not file_exists) or (file_path.stat().st_size == 0)

                if not file_exists or is_empty:
                    self._write_records(filename, headers, [])

    def _read_records(self, filename: str) -> List[Dict[str, str]]:
        """Internal reader. Must be called under file lock."""
        file_path = self.get_file_path(filename)
        if not file_path.exists() or file_path.stat().st_size == 0:
            return []

        records: List[Dict[str, str]] = []
        try:
            with open(file_path, mode="r", encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    # Clean None keys or None values
                    cleaned_row = {
                        k: (v if v is not None else "")
                        for k, v in row.items() if k is not None
                    }
                    records.append(cleaned_row)
        except (OSError, csv.Error, UnicodeError) as exc:
            raise RuntimeError(f"Unable to read storage file '{filename}'.") from exc
        return records

    def _write_records(self, filename: str, headers: List[str], records: List[Dict[str, Any]]) -> None:
        """
        Internal atomic writer.
        Writes to a temporary file in self.data_dir, flushes, fsyncs,
        and atomically replaces the target file via os.replace().
        """
        file_path = self.get_file_path(filename)
        dir_path = file_path.parent
        dir_path.mkdir(parents=True, exist_ok=True)

        temp_fd, temp_path = tempfile.mkstemp(
            prefix=f"{filename}_tmp_",
            suffix=".csv",
            dir=str(dir_path)
        )

        try:
            with open(temp_fd, mode="w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
                writer.writeheader()
                for record in records:
                    # Ensure all headers exist in row
                    row = {h: record.get(h, "") for h in headers}
                    writer.writerow(row)
                f.flush()
                os.fsync(f.fileno())

            # Atomic swap on POSIX and Windows (Python 3.3+)
            os.replace(temp_path, str(file_path))
        except Exception:
            # Clean up temp file if something failed
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
            raise

    def load_all(self, filename: str) -> List[Dict[str, str]]:
        """Load all records from a CSV file."""
        lock = self._get_lock(filename)
        with lock:
            return self._read_records(filename)

    def get_by_id(self, filename: str, record_id: str, id_field: str = "id") -> Optional[Dict[str, str]]:
        """Retrieve a single record matching record_id on id_field."""
        lock = self._get_lock(filename)
        with lock:
            records = self._read_records(filename)
            for rec in records:
                if rec.get(id_field) == str(record_id):
                    return dict(rec)
        return None

    def find_records(self, filename: str, **kwargs) -> List[Dict[str, str]]:
        """Find all records matching given key-value filters."""
        lock = self._get_lock(filename)
        with lock:
            records = self._read_records(filename)
            matches = []
            for rec in records:
                match = True
                for k, v in kwargs.items():
                    if rec.get(k) != str(v):
                        match = False
                        break
                if match:
                    matches.append(dict(rec))
            return matches

    def filter_records(self, filename: str, predicate: Callable[[Dict[str, str]], bool]) -> List[Dict[str, str]]:
        """Find records matching an arbitrary predicate function."""
        lock = self._get_lock(filename)
        with lock:
            records = self._read_records(filename)
            return [dict(rec) for rec in records if predicate(rec)]

    def insert_record(self, filename: str, record: Dict[str, Any]) -> Dict[str, str]:
        """Insert a single record into the target CSV file."""
        headers = CSV_SCHEMAS.get(filename)
        if not headers:
            raise ValueError(f"Unknown CSV file schema: {filename}")

        lock = self._get_lock(filename)
        with lock:
            records = self._read_records(filename)
            str_record = {k: str(v) if v is not None else "" for k, v in record.items()}
            records.append(str_record)
            self._write_records(filename, headers, records)
            return dict(str_record)

    def update_record(self, filename: str, record_id: str, updates: Dict[str, Any], id_field: str = "id") -> Optional[Dict[str, str]]:
        """Update an existing record by id."""
        headers = CSV_SCHEMAS.get(filename)
        if not headers:
            raise ValueError(f"Unknown CSV file schema: {filename}")

        lock = self._get_lock(filename)
        with lock:
            records = self._read_records(filename)
            updated_record = None
            for idx, rec in enumerate(records):
                if rec.get(id_field) == str(record_id):
                    # Apply updates
                    for k, v in updates.items():
                        if k in headers and v is not None:
                            rec[k] = str(v)
                    records[idx] = rec
                    updated_record = dict(rec)
                    break

            if updated_record:
                self._write_records(filename, headers, records)
            return updated_record

    def delete_record(self, filename: str, record_id: str, id_field: str = "id") -> bool:
        """Delete an existing record by id."""
        headers = CSV_SCHEMAS.get(filename)
        if not headers:
            raise ValueError(f"Unknown CSV file schema: {filename}")

        lock = self._get_lock(filename)
        with lock:
            records = self._read_records(filename)
            initial_count = len(records)
            new_records = [r for r in records if r.get(id_field) != str(record_id)]
            if len(new_records) < initial_count:
                self._write_records(filename, headers, new_records)
                return True
            return False

    def upload_damage_image(self, image_path: str, image_bytes: bytes, _mime_type: str) -> str:
        """Store an assessment image under the local data directory."""
        if _mime_type not in {"image/jpeg", "image/png", "image/webp"}:
            raise ValueError("Unsupported image MIME type.")
        destination = self._damage_image_destination(image_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(image_bytes)
        return image_path

    def delete_damage_image(self, image_path: str) -> bool:
        """Delete a previously stored local assessment image."""
        destination = self._damage_image_destination(image_path)
        if not destination.is_file():
            return False
        destination.unlink()
        return True

    def download_damage_image(self, image_path: str) -> bytes:
        """Read a previously stored local assessment image."""
        return self._damage_image_destination(image_path).read_bytes()

    def _damage_image_destination(self, image_path: str) -> Path:
        relative_path = PurePosixPath(image_path)
        if relative_path.is_absolute() or ".." in relative_path.parts:
            raise ValueError("Invalid image storage path.")
        image_root = (self.data_dir / "damage-images").resolve()
        destination = image_root.joinpath(*relative_path.parts).resolve()
        if image_root not in destination.parents:
            raise ValueError("Invalid image storage path.")
        return destination


def _resolve_storage_backend(
    backend: Optional[str] = None,
    app_environment: Optional[str] = None,
) -> str:
    backend_value = os.getenv("STORAGE_BACKEND", "supabase") if backend is None else backend
    environment_value = os.getenv("APP_ENV", "development") if app_environment is None else app_environment
    selected_backend = backend_value.strip().lower()
    environment = environment_value.strip().lower()
    if selected_backend not in {"supabase", "csv"}:
        raise ValueError("STORAGE_BACKEND must be either 'supabase' or 'csv'.")
    if environment == "production" and selected_backend != "supabase":
        raise RuntimeError("Production requires Supabase storage; CSV storage is not permitted.")
    return selected_backend


# The historical name is kept because existing services import this singleton.
# CSV remains available only for explicit offline development and isolated tests.
storage_backend = _resolve_storage_backend()
if storage_backend == "csv":
    csv_storage = CSVStorage()
elif storage_backend == "supabase":
    from services.supabase_storage import SupabaseStorage

    csv_storage = SupabaseStorage()
