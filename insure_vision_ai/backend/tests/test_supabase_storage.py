"""Unit tests for Supabase storage and privacy-safe CSV import validation."""

import csv
import json
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from scripts import seed_supabase
from scripts.seed_supabase import IMPORT_ORDER, seed, validate_relations
from services.csv_storage import CSV_SCHEMAS, CSVStorage, _resolve_storage_backend
from services.supabase_storage import SupabaseStorage, TABLES


def test_csv_initialization_does_not_create_sample_records(tmp_path):
    storage = CSVStorage(tmp_path)
    storage.initialize_storage()

    assert storage.load_all("users.csv") == []
    assert storage.load_all("incidents.csv") == []
    assert storage.load_all("services.csv") == []


def test_supabase_storage_converts_csv_values():
    assert SupabaseStorage._to_database_value("phone", "") == ""
    assert SupabaseStorage._to_database_value("incident_id", "") is None
    assert SupabaseStorage._to_database_value("latitude", "12.9716") == 12.9716
    assert SupabaseStorage._to_database_value("confidence", "87") == 87
    assert SupabaseStorage._to_database_value(
        "created_at", "2026-01-22T14:45:00Z"
    ) == "2026-01-22T14:45:00+00:00"
    assert SupabaseStorage._to_database_value(
        "expiry_date", "2027-12-31"
    ) == "2027-12-31"
    assert SupabaseStorage._to_database_value(
        "assessment_json", '{"damages":[]}'
    ) == {"damages": []}
    assert SupabaseStorage._from_database_record(
        {"assessment_json": {"damages": []}}
    ) == {"assessment_json": '{"damages": []}'}
    with pytest.raises(ValueError, match="must be objects"):
        SupabaseStorage._to_database_value("assessment_json", "[]")


def test_production_cannot_select_csv_storage():
    assert _resolve_storage_backend("supabase", "production") == "supabase"
    with pytest.raises(RuntimeError, match="Production requires Supabase"):
        _resolve_storage_backend("csv", "production")
    assert _resolve_storage_backend("csv", "development") == "csv"


def test_seeder_can_be_run_as_a_script():
    backend_dir = Path(seed_supabase.__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, str(Path(seed_supabase.__file__).resolve()), "--help"],
        cwd=backend_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert "--confirm-supabase-host" in result.stdout


def test_seeder_rejects_orphaned_records():
    with pytest.raises(ValueError, match="references missing"):
        validate_relations({
            "users.csv": [{"id": "USR-1"}],
            "incidents.csv": [{"id": "INC-1", "user_id": "USR-MISSING"}],
            "fault_analysis.csv": [],
            "factors.csv": [],
            "insurance.csv": [],
            "contacts.csv": [],
            "sos_requests.csv": [],
            "assistance_requests.csv": [],
            "vehicle_damage_assessments.csv": [],
            "services.csv": [],
            "safety_tips.csv": [],
        })


def test_seeder_rejects_duplicate_primary_keys():
    with pytest.raises(ValueError, match="duplicate record IDs"):
        validate_relations({
            "users.csv": [{"id": "USR-1"}, {"id": "USR-1"}],
            "incidents.csv": [],
            "fault_analysis.csv": [],
            "factors.csv": [],
            "insurance.csv": [],
            "contacts.csv": [],
            "sos_requests.csv": [],
            "assistance_requests.csv": [],
            "vehicle_damage_assessments.csv": [],
            "services.csv": [],
            "safety_tips.csv": [],
        })


def test_seeder_rejects_documented_demo_account():
    records = {filename: [] for filename in CSV_SCHEMAS}
    records["users.csv"] = [{
        "id": "USR-DEMO",
        "email": "nuzair@email.com",
    }]

    with pytest.raises(ValueError, match="documented demo account"):
        validate_relations(records)


def test_seeder_validates_all_csv_schemas_without_connecting(tmp_path):
    for filename, headers in CSV_SCHEMAS.items():
        with (tmp_path / filename).open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerow(headers)

    result = seed(tmp_path)

    assert set(IMPORT_ORDER) == set(CSV_SCHEMAS)
    assert all(stats["validated"] == 0 for stats in result["files"].values())
    assert result["images"] == {"available": 0}


def test_seeder_requires_private_data_confirmation_before_import(tmp_path):
    for filename, headers in CSV_SCHEMAS.items():
        with (tmp_path / filename).open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerow(headers)

    with pytest.raises(ValueError, match="--confirm-private-data"):
        seed(tmp_path, apply=True)


def test_seeder_supabase_check_only_connects_and_verifies_schema(monkeypatch):
    calls = []

    class FakeStorage:
        def initialize_storage(self):
            calls.append("connect")

        def verify_schema(self, *, require_image_bucket):
            calls.append(("schema", require_image_bucket))

    monkeypatch.setattr(seed_supabase, "SupabaseStorage", FakeStorage)

    seed_supabase.check_supabase_schema()

    assert calls == ["connect", ("schema", True)]


def test_seeder_requires_opt_in_to_map_an_existing_supabase_user_id():
    class FakeResponse:
        data = [{"id": "USR-DATABASE"}]

    class FakeQuery:
        def select(self, _columns):
            return self

        def ilike(self, _field, _value):
            return self

        def limit(self, _limit):
            return self

        def execute(self):
            return FakeResponse()

    class FakeStorage:
        @staticmethod
        def _table(_filename):
            return FakeQuery()

    with pytest.raises(ValueError, match="different ID"):
        seed_supabase._resolve_existing_user_ids(
            FakeStorage(),
            [{"id": "USR-CSV", "email": "private@example.com"}],
        )
    assert seed_supabase._resolve_existing_user_ids(
        FakeStorage(),
        [{"id": "USR-CSV", "email": "private@example.com"}],
        map_by_email=True,
    ) == {"USR-CSV": "USR-DATABASE"}


def test_supabase_storage_requires_credentials(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "")

    with pytest.raises(RuntimeError, match="SUPABASE_URL"):
        SupabaseStorage().initialize_storage()

    monkeypatch.setenv("SUPABASE_URL", "https://your-project-ref.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "s" * 40)
    with pytest.raises(RuntimeError, match="real project URL"):
        SupabaseStorage().initialize_storage()

    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv(
        "SUPABASE_SERVICE_ROLE_KEY",
        "replace-with-your-server-only-service-role-key",
    )
    with pytest.raises(RuntimeError, match="real server-side key"):
        SupabaseStorage().initialize_storage()

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SUPABASE_URL", "http://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "s" * 40)
    with pytest.raises(RuntimeError, match="HTTPS"):
        SupabaseStorage().initialize_storage()


def test_supabase_storage_checks_private_image_existence_and_path():
    class FakeBucket:
        @staticmethod
        def exists(path):
            return path == "USR-1/assessment.png"

    class FakeStorage:
        @staticmethod
        def from_(bucket_name):
            assert bucket_name == "vehicle-damage-images"
            return FakeBucket()

    class FakeClient:
        storage = FakeStorage()

    storage = SupabaseStorage()
    storage._client = FakeClient()

    assert storage.damage_image_exists("USR-1/assessment.png")
    assert not storage.damage_image_exists("USR-1/missing.png")
    with pytest.raises(ValueError, match="Invalid image storage path"):
        storage.damage_image_exists("../assessment.png")


def test_supabase_schema_preflight_checks_mapped_tables_and_image_bucket():
    checked_tables = []
    checked_buckets = []

    class FakeQuery:
        def select(self, columns):
            assert columns
            return self

        def limit(self, _limit):
            return self

        def execute(self):
            return None

    class FakeBucket:
        def list(self, _path, _options):
            return []

    class FakeSupabaseStorage:
        def from_(self, bucket_name):
            checked_buckets.append(bucket_name)
            return FakeBucket()

    class FakeClient:
        storage = FakeSupabaseStorage()

        def table(self, table_name):
            checked_tables.append(table_name)
            return FakeQuery()

    storage = SupabaseStorage()
    storage._client = FakeClient()
    storage.verify_schema(require_image_bucket=True)

    assert set(checked_tables) == set(TABLES.values())
    assert checked_buckets == ["vehicle-damage-images"]


def test_seeder_imports_assessments_and_images_idempotently(tmp_path, monkeypatch):
    assessment_id = str(uuid.uuid4())
    image_path = f"USR-1/{assessment_id}.png"
    image_bytes = b"validated image bytes"
    source_storage = CSVStorage(tmp_path)
    source_storage.upload_damage_image(image_path, image_bytes, "image/png")

    user = {
        "id": "USR-1",
        "name": "Test User",
        "email": "test@example.com",
        "phone": "",
        "password_hash": "test-only-hash",
        "vehicle_type": "Car",
        "vehicle_number": "",
        "created_at": "2026-01-01T00:00:00+00:00",
    }
    assessment = {
        "id": assessment_id,
        "user_id": "USR-1",
        "incident_id": "",
        "image_path": image_path,
        "image_mime_type": "image/png",
        "assessment_json": json.dumps({"damages": []}),
        "created_at": "2026-01-01T00:00:00+00:00",
    }
    for filename, headers in CSV_SCHEMAS.items():
        with (tmp_path / filename).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=headers)
            writer.writeheader()
            if filename == "users.csv":
                writer.writerow(user)
            elif filename == "vehicle_damage_assessments.csv":
                writer.writerow(assessment)

    class FakeResponse:
        def __init__(self, data):
            self.data = data

    class FakeTable:
        def __init__(self, database, table_name):
            self.database = database
            self.table_name = table_name
            self.pending = None
            self.filter = None
            self.case_insensitive = False

        def upsert(self, rows, **_kwargs):
            self.pending = rows
            return self

        def select(self, *_columns):
            return self

        def eq(self, field, value):
            self.filter = (field, value)
            self.case_insensitive = False
            return self

        def ilike(self, field, value):
            self.filter = (field, value)
            self.case_insensitive = True
            return self

        def in_(self, field, values):
            self.filter = (field, values)
            self.case_insensitive = False
            return self

        def limit(self, _limit):
            return self

        def execute(self):
            table = self.database.setdefault(self.table_name, {})
            if self.pending is not None:
                inserted = []
                for record in self.pending:
                    if record["id"] not in table:
                        table[record["id"]] = record
                        inserted.append(record)
                return FakeResponse(inserted)
            field, value = self.filter
            if isinstance(value, list):
                matches = [
                    record for record in table.values()
                    if record.get(field) in value
                ]
            elif self.case_insensitive:
                matches = [
                    record for record in table.values()
                    if str(record.get(field, "")).lower() == value.lower()
                ]
            else:
                matches = [
                    record for record in table.values()
                    if record.get(field) == value
                ]
            return FakeResponse(matches)

    class FakeStorage:
        def __init__(self):
            self.database = {}
            self.images = {}

        def initialize_storage(self):
            return None

        def verify_schema(self, *, require_image_bucket=False):
            assert require_image_bucket

        def _table(self, filename):
            return FakeTable(self.database, TABLES[filename])

        @staticmethod
        def _to_database_value(field, value):
            return SupabaseStorage._to_database_value(field, value)

        def damage_image_exists(self, path):
            return path in self.images

        def download_damage_image(self, path):
            return self.images[path]

        def upload_damage_image(self, path, data, _mime_type):
            if path in self.images:
                raise ValueError("Object already exists.")
            self.images[path] = data

    fake_storage = FakeStorage()
    existing_user = {"id": "USR-DATABASE", "email": user["email"], "name": "Existing"}
    fake_storage.database["users"] = {"USR-DATABASE": existing_user.copy()}

    class FakeSupabaseStorage:
        _to_database_value = staticmethod(SupabaseStorage._to_database_value)

        def __new__(cls):
            return fake_storage

    monkeypatch.setattr(seed_supabase, "SupabaseStorage", FakeSupabaseStorage)
    monkeypatch.setenv("SUPABASE_URL", "https://test-project.supabase.co")

    first = seed(
        tmp_path,
        apply=True,
        confirm_private_data=True,
        confirm_supabase_host="test-project.supabase.co",
        map_existing_users_by_email=True,
    )
    second = seed(
        tmp_path,
        apply=True,
        confirm_private_data=True,
        confirm_supabase_host="test-project.supabase.co",
        map_existing_users_by_email=True,
    )
    verified = seed_supabase.verify_import(
        tmp_path,
        confirm_supabase_host="test-project.supabase.co",
        map_existing_users_by_email=True,
    )

    assert first["files"]["users.csv"] == {"imported": 0, "skipped": 1}
    assert first["files"]["vehicle_damage_assessments.csv"] == {"imported": 1, "skipped": 0}
    assert first["images"] == {"uploaded": 1, "reused": 0, "skipped": 0}
    assert first["mapped_users"] == 1
    assert fake_storage.database["users"]["USR-DATABASE"] == existing_user
    imported_assessment = fake_storage.database["vehicle_damage_assessments"][assessment_id]
    assert imported_assessment["user_id"] == "USR-DATABASE"
    assert second["files"]["users.csv"] == {"imported": 0, "skipped": 1}
    assert second["files"]["vehicle_damage_assessments.csv"] == {"imported": 0, "skipped": 1}
    assert second["images"] == {"uploaded": 0, "reused": 0, "skipped": 1}
    assert fake_storage.images[image_path] == image_bytes
    assert verified["files"]["vehicle_damage_assessments.csv"] == 1
    assert verified["images"] == 1
    assert verified["mapped_users"] == 1
