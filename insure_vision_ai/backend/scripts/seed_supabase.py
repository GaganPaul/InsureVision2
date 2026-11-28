"""Validate CSV records by default and opt-in import them to Supabase."""

import argparse
import csv
import os
import sys
import uuid
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv

from services.csv_storage import CSV_SCHEMAS, CSVStorage
from services.supabase_storage import SupabaseStorage, TABLES


IMPORT_ORDER = [
    "users.csv",
    "services.csv",
    "safety_tips.csv",
    "incidents.csv",
    "fault_analysis.csv",
    "factors.csv",
    "insurance.csv",
    "contacts.csv",
    "sos_requests.csv",
    "assistance_requests.csv",
    "vehicle_damage_assessments.csv",
]
BATCH_SIZE = 200
REQUIRED_FIELDS = {
    "users.csv": {"id", "name", "email", "password_hash", "created_at"},
    "incidents.csv": {
        "id", "user_id", "date", "time", "location", "severity", "speed",
        "speed_limit", "braking", "signal", "impact", "status", "created_at",
    },
    "fault_analysis.csv": {
        "id", "incident_id", "user_fault", "other_fault", "confidence",
        "analysis_method", "created_at",
    },
    "factors.csv": {"id", "incident_id", "factor", "responsible", "description"},
    "insurance.csv": {
        "id", "user_id", "provider", "policy_number", "expiry_date",
        "vehicle_type", "coverage_type", "updated_at",
    },
    "services.csv": {
        "id", "type", "name", "rating", "distance_km", "estimated_minutes",
        "latitude", "longitude",
    },
    "safety_tips.csv": {"id", "tip", "category"},
    "contacts.csv": {"id", "user_id", "name", "relationship", "phone"},
    "sos_requests.csv": {"id", "user_id", "location", "status", "created_at"},
    "assistance_requests.csv": {
        "id", "user_id", "assistance_type", "location", "status", "created_at",
    },
    "vehicle_damage_assessments.csv": {
        "id", "user_id", "image_path", "image_mime_type",
        "assessment_json", "created_at",
    },
}
ALLOWED_DAMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}


def _validate_record(filename: str, record: Dict[str, str], line: int) -> None:
    missing = sorted(
        field for field in REQUIRED_FIELDS[filename]
        if not record.get(field, "").strip()
    )
    if missing:
        raise ValueError(
            f"{filename}:{line} is missing required columns: {', '.join(missing)}."
        )

    for field, value in record.items():
        try:
            SupabaseStorage._to_database_value(field, value)
        except (TypeError, ValueError):
            raise ValueError(
                f"{filename}:{line} has an invalid value in column '{field}'."
            ) from None

    if filename == "insurance.csv":
        try:
            date.fromisoformat(record["expiry_date"])
        except ValueError:
            raise ValueError(
                f"{filename}:{line} has an invalid date in column 'expiry_date'."
            ) from None
    elif filename == "vehicle_damage_assessments.csv":
        try:
            uuid.UUID(record["id"])
        except ValueError:
            raise ValueError(
                f"{filename}:{line} has an invalid UUID in column 'id'."
            ) from None
        if record["image_mime_type"] not in ALLOWED_DAMAGE_MIME_TYPES:
            raise ValueError(
                f"{filename}:{line} has an unsupported image MIME type."
            )


def read_csv_records(data_dir: Path, filename: str) -> List[Dict[str, str]]:
    path = data_dir / filename
    if not path.is_file():
        raise FileNotFoundError(f"Required seed file does not exist: {path}")

    expected = CSV_SCHEMAS[filename]
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None:
            raise ValueError(f"{filename} has no header row.")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f"{filename} contains duplicate column names.")
        missing = set(expected) - set(reader.fieldnames)
        unexpected = set(reader.fieldnames) - set(expected)
        if missing:
            raise ValueError(
                f"{filename} is missing columns: {', '.join(sorted(missing))}."
            )
        if unexpected:
            raise ValueError(
                f"{filename} contains unsupported columns: "
                f"{', '.join(sorted(unexpected))}."
            )

        rows: List[Dict[str, str]] = []
        for line, row in enumerate(reader, start=2):
            if None in row:
                raise ValueError(f"{filename}:{line} has more fields than its header.")
            if any(value is None for value in row.values()):
                raise ValueError(f"{filename}:{line} has fewer fields than its header.")
            record = {column: (row.get(column) or "").strip() for column in expected}
            if not record.get("id"):
                raise ValueError(f"{filename}:{line} has no record ID.")
            _validate_record(filename, record, line)
            rows.append(record)
    return rows


def validate_relations(records_by_file: Dict[str, List[Dict[str, str]]]) -> None:
    ids = {
        filename: {record["id"] for record in records}
        for filename, records in records_by_file.items()
    }
    for filename, records in records_by_file.items():
        record_ids = [record["id"] for record in records]
        if len(record_ids) != len(set(record_ids)):
            raise ValueError(f"{filename} contains duplicate record IDs.")

    email_addresses = [
        record.get("email", "").strip().lower()
        for record in records_by_file["users.csv"]
        if record.get("email", "").strip()
    ]
    if len(email_addresses) != len(set(email_addresses)):
        raise ValueError("users.csv contains duplicate email addresses.")
    if "nuzair@email.com" in email_addresses:
        raise ValueError(
            "users.csv contains the documented demo account; refusing to import it."
        )

    checks = [
        ("incidents.csv", "user_id", "users.csv", False),
        ("fault_analysis.csv", "incident_id", "incidents.csv", False),
        ("factors.csv", "incident_id", "incidents.csv", False),
        ("insurance.csv", "user_id", "users.csv", False),
        ("contacts.csv", "user_id", "users.csv", False),
        ("sos_requests.csv", "user_id", "users.csv", False),
        ("sos_requests.csv", "incident_id", "incidents.csv", True),
        ("assistance_requests.csv", "user_id", "users.csv", False),
        ("assistance_requests.csv", "incident_id", "incidents.csv", True),
        ("vehicle_damage_assessments.csv", "user_id", "users.csv", False),
        ("vehicle_damage_assessments.csv", "incident_id", "incidents.csv", True),
    ]
    for filename, field, target, optional in checks:
        for record in records_by_file[filename]:
            foreign_id = record.get(field, "")
            if optional and not foreign_id:
                continue
            if foreign_id not in ids[target]:
                raise ValueError(
                    f"{filename} references missing {target} record "
                    f"in column '{field}'."
                )


def _validate_damage_images(data_dir: Path, records: List[Dict[str, str]]) -> None:
    source_storage = CSVStorage(data_dir)
    for line, record in enumerate(records, start=2):
        try:
            source_storage.download_damage_image(record["image_path"])
        except (OSError, ValueError):
            raise ValueError(
                f"vehicle_damage_assessments.csv:{line} references an unreadable image."
            ) from None


def _verify_target_host(expected_host: str) -> None:
    configured_url = os.getenv("SUPABASE_URL", "").strip()
    configured_host = urlparse(configured_url).hostname
    confirmed_host = expected_host.strip().lower().rstrip(".")
    if not configured_host or not confirmed_host or "/" in confirmed_host:
        raise ValueError("A valid configured and confirmed Supabase host is required.")
    if configured_host.lower() != confirmed_host:
        raise ValueError("The confirmed host does not match the configured Supabase project.")


def _database_payload(
    filename: str,
    record: Dict[str, str],
    user_id_map: Optional[Dict[str, str]] = None,
) -> Dict[str, object]:
    payload = {
        field: SupabaseStorage._to_database_value(field, record[field])
        for field in CSV_SCHEMAS[filename]
    }
    if user_id_map and payload.get("user_id") in user_id_map:
        payload["user_id"] = user_id_map[payload["user_id"]]
    return payload


def _verify_imported_records(
    storage: SupabaseStorage,
    records_by_file: Dict[str, List[Dict[str, str]]],
    *,
    user_id_map: Optional[Dict[str, str]] = None,
) -> None:
    user_id_map = user_id_map or {}
    for filename, records in records_by_file.items():
        if filename == "users.csv" and user_id_map:
            records = [
                record for record in records
                if record["id"] not in user_id_map
            ]
        for offset in range(0, len(records), BATCH_SIZE):
            batch = records[offset:offset + BATCH_SIZE]
            record_ids = [record["id"] for record in batch]
            columns = ["id"]
            if "user_id" in CSV_SCHEMAS[filename]:
                columns.append("user_id")
            try:
                response = (
                    storage._table(filename)
                    .select(",".join(columns))
                    .in_("id", record_ids)
                    .execute()
                )
            except Exception as exc:
                raise RuntimeError(
                    f"Post-import verification failed for {filename}."
                ) from exc
            found_records = {
                str(record["id"]): record
                for record in (response.data or [])
                if isinstance(record, dict) and "id" in record
            }
            missing_count = len(set(record_ids) - set(found_records))
            if missing_count:
                raise RuntimeError(
                    f"Post-import verification found {missing_count} missing "
                    f"records in {filename}."
                )
            if "user_id" in CSV_SCHEMAS[filename]:
                for source_record in batch:
                    expected_user_id = user_id_map.get(
                        source_record["user_id"],
                        source_record["user_id"],
                    )
                    stored_user_id = str(
                        found_records[source_record["id"]].get("user_id", "")
                    )
                    if stored_user_id != expected_user_id:
                        raise RuntimeError(
                            f"Post-import verification found an ownership mismatch "
                            f"in {filename}."
                        )


def _resolve_existing_user_ids(
    storage: SupabaseStorage,
    users: List[Dict[str, str]],
    *,
    map_by_email: bool = False,
) -> Dict[str, str]:
    user_id_map: Dict[str, str] = {}
    for user in users:
        try:
            response = (
                storage._table("users.csv")
                .select("id")
                .ilike("email", user["email"])
                .limit(2)
                .execute()
            )
        except Exception as exc:
            raise RuntimeError(
                "Could not preflight source user identities; no records imported."
            ) from exc
        matching_ids = {
            str(record["id"])
            for record in (response.data or [])
            if isinstance(record, dict) and "id" in record
        }
        if user["id"] in matching_ids:
            continue
        if len(matching_ids) > 1:
            raise ValueError(
                "A source user email matches multiple Supabase accounts; "
                "no records imported."
            )
        if matching_ids and not map_by_email:
            raise ValueError(
                "A source user email already exists in Supabase under a different "
                "ID. No records imported; resolve the identity mapping before retrying."
            )
        if matching_ids:
            user_id_map[user["id"]] = next(iter(matching_ids))
    return user_id_map


def check_supabase_schema() -> None:
    """Verify connectivity, mapped table columns, and the private image bucket."""
    storage = SupabaseStorage()
    storage.initialize_storage()
    storage.verify_schema(require_image_bucket=True)


def verify_import(
    data_dir: Path,
    *,
    confirm_supabase_host: str,
    map_existing_users_by_email: bool = False,
) -> Dict[str, object]:
    records_by_file = {
        filename: read_csv_records(data_dir, filename)
        for filename in IMPORT_ORDER
    }
    validate_relations(records_by_file)
    assessment_rows = records_by_file["vehicle_damage_assessments.csv"]
    _validate_damage_images(data_dir, assessment_rows)
    _verify_target_host(confirm_supabase_host)

    storage = SupabaseStorage()
    storage.initialize_storage()
    storage.verify_schema(require_image_bucket=bool(assessment_rows))
    user_id_map = _resolve_existing_user_ids(
        storage,
        records_by_file["users.csv"],
        map_by_email=map_existing_users_by_email,
    )
    _verify_imported_records(
        storage,
        records_by_file,
        user_id_map=user_id_map,
    )

    source_storage = CSVStorage(data_dir)
    for record in assessment_rows:
        try:
            response = (
                storage._table("vehicle_damage_assessments.csv")
                .select("id,user_id,image_path,image_mime_type")
                .eq("id", record["id"])
                .limit(1)
                .execute()
            )
            stored = response.data[0]
            expected_user_id = user_id_map.get(record["user_id"], record["user_id"])
            if (
                stored.get("user_id") != expected_user_id
                or stored.get("image_path") != record["image_path"]
                or stored.get("image_mime_type") != record["image_mime_type"]
            ):
                raise ValueError("assessment metadata mismatch")
            source_image = source_storage.download_damage_image(record["image_path"])
            stored_image = storage.download_damage_image(record["image_path"])
            if stored_image != source_image:
                raise ValueError("assessment image mismatch")
        except Exception as exc:
            raise RuntimeError(
                "Post-import verification failed for a vehicle damage assessment."
            ) from exc

    return {
        "files": {
            filename: len(records)
            for filename, records in records_by_file.items()
        },
        "images": len(assessment_rows),
        "mapped_users": len(user_id_map),
    }


def seed(
    data_dir: Path,
    *,
    apply: bool = False,
    confirm_private_data: bool = False,
    confirm_supabase_host: Optional[str] = None,
    map_existing_users_by_email: bool = False,
) -> Dict[str, object]:
    records_by_file = {
        filename: read_csv_records(data_dir, filename)
        for filename in IMPORT_ORDER
    }
    validate_relations(records_by_file)
    assessment_rows = records_by_file["vehicle_damage_assessments.csv"]
    _validate_damage_images(data_dir, assessment_rows)

    if not apply:
        if map_existing_users_by_email:
            raise ValueError("--map-existing-users-by-email requires --apply.")
        return {
            "files": {
                filename: {"validated": len(rows)}
                for filename, rows in records_by_file.items()
            },
            "images": {"available": len(assessment_rows)},
        }

    if not confirm_private_data:
        raise ValueError(
            "Importing private CSV records requires --confirm-private-data."
        )
    if not confirm_supabase_host:
        raise ValueError(
            "Importing requires --confirm-supabase-host matching SUPABASE_URL."
        )
    _verify_target_host(confirm_supabase_host)

    storage = SupabaseStorage()
    storage.initialize_storage()
    try:
        storage.verify_schema(
            require_image_bucket=bool(assessment_rows),
        )
    except Exception as exc:
        raise RuntimeError(
            "Supabase schema preflight failed. Apply the required migrations "
            "before importing."
        ) from exc
    user_id_map = _resolve_existing_user_ids(
        storage,
        records_by_file["users.csv"],
        map_by_email=map_existing_users_by_email,
    )

    totals: Dict[str, Dict[str, int]] = {
        filename: {"imported": 0, "skipped": 0}
        for filename in IMPORT_ORDER
    }
    totals["users.csv"]["skipped"] += len(user_id_map)
    for filename in IMPORT_ORDER[:-1]:
        rows = records_by_file[filename]
        if filename == "users.csv" and user_id_map:
            rows = [
                row for row in rows
                if row["id"] not in user_id_map
            ]
        for offset in range(0, len(rows), BATCH_SIZE):
            batch = rows[offset:offset + BATCH_SIZE]
            try:
                response = storage._table(filename).upsert(
                    [
                        _database_payload(filename, row, user_id_map)
                        for row in batch
                    ],
                    on_conflict="id",
                    ignore_duplicates=True,
                ).execute()
            except Exception as exc:
                first_line = offset + 2
                last_line = offset + len(batch) + 1
                raise RuntimeError(
                    f"Failed importing {filename}, CSV lines {first_line}-{last_line}."
                ) from exc
            inserted = len(response.data or [])
            totals[filename]["imported"] += inserted
            totals[filename]["skipped"] += len(batch) - inserted

    image_totals = {"uploaded": 0, "reused": 0, "skipped": 0}
    for line, record in enumerate(assessment_rows, start=2):
        try:
            existing = (
                storage._table("vehicle_damage_assessments.csv")
                .select("id")
                .eq("id", record["id"])
                .limit(1)
                .execute()
            )
            if existing.data:
                totals["vehicle_damage_assessments.csv"]["skipped"] += 1
                image_totals["skipped"] += 1
                continue

            source_storage = CSVStorage(data_dir)
            image_bytes = source_storage.download_damage_image(record["image_path"])
            if storage.damage_image_exists(record["image_path"]):
                if storage.download_damage_image(record["image_path"]) != image_bytes:
                    raise ValueError("An existing image object conflicts with the CSV source.")
                image_totals["reused"] += 1
            else:
                storage.upload_damage_image(
                    record["image_path"],
                    image_bytes,
                    record["image_mime_type"],
                )
                image_totals["uploaded"] += 1

            response = storage._table("vehicle_damage_assessments.csv").upsert(
                [
                    _database_payload(
                        "vehicle_damage_assessments.csv",
                        record,
                        user_id_map,
                    )
                ],
                on_conflict="id",
                ignore_duplicates=True,
            ).execute()
        except Exception as exc:
            raise RuntimeError(
                f"Failed importing vehicle_damage_assessments.csv, CSV line {line}."
            ) from exc
        inserted = len(response.data or [])
        totals["vehicle_damage_assessments.csv"]["imported"] += inserted
        totals["vehicle_damage_assessments.csv"]["skipped"] += 1 - inserted

    _verify_imported_records(
        storage,
        records_by_file,
        user_id_map=user_id_map,
    )
    return {
        "files": totals,
        "images": image_totals,
        "mapped_users": len(user_id_map),
    }


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Validate CSV data by default; importing requires explicit confirmation."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "data",
        help="Directory containing the source CSV files (default: backend/data).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate input only (the default); do not connect to Supabase.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Import validated records and private images to Supabase.",
    )
    parser.add_argument(
        "--check-supabase",
        action="store_true",
        help="Verify Supabase connectivity, mapped columns, and the private image bucket without writing.",
    )
    parser.add_argument(
        "--verify-import",
        action="store_true",
        help="Verify source record IDs, ownership links, and assessment images without writing.",
    )
    parser.add_argument(
        "--confirm-private-data",
        action="store_true",
        help="Confirm that importing the local private CSV records is authorized.",
    )
    parser.add_argument(
        "--confirm-supabase-host",
        help="Confirm the configured Supabase hostname before importing.",
    )
    parser.add_argument(
        "--map-existing-users-by-email",
        action="store_true",
        help=(
            "Explicitly associate source users with existing Supabase accounts "
            "having the same email, without updating account fields."
        ),
    )
    args = parser.parse_args()
    if sum((
        args.apply,
        args.dry_run,
        args.check_supabase,
        args.verify_import,
    )) > 1:
        parser.error(
            "--apply, --dry-run, --check-supabase, and --verify-import "
            "cannot be combined."
        )
    if args.map_existing_users_by_email and not (
        args.apply or args.verify_import
    ):
        parser.error(
            "--map-existing-users-by-email requires --apply or --verify-import."
        )

    if args.check_supabase:
        try:
            check_supabase_schema()
        except Exception as exc:
            print(f"Supabase check failed: {exc}", file=sys.stderr)
            return 1
        print(
            "Supabase connection, mapped schema, and private image bucket "
            "verified. No records were changed."
        )
        return 0

    if args.verify_import:
        try:
            result = verify_import(
                args.data_dir,
                confirm_supabase_host=args.confirm_supabase_host or "",
                map_existing_users_by_email=args.map_existing_users_by_email,
            )
        except Exception as exc:
            print(f"Post-import verification failed: {exc}", file=sys.stderr)
            return 1
        for filename, count in result["files"].items():
            if filename == "users.csv":
                print(
                    f"{filename}: verified {count} source identities by ID "
                    "or approved email mapping."
                )
            else:
                print(
                    f"{filename}: verified {count} source record IDs and ownership."
                )
        print(f"Damage assessment images: verified {result['images']} objects.")
        if result["mapped_users"]:
            print(
                "Existing user identities verified by email: "
                f"{result['mapped_users']}."
            )
        print("Read-only verification complete. No records were changed.")
        return 0

    try:
        result = seed(
            args.data_dir,
            apply=args.apply,
            confirm_private_data=args.confirm_private_data,
            confirm_supabase_host=args.confirm_supabase_host,
            map_existing_users_by_email=args.map_existing_users_by_email,
        )
    except Exception as exc:
        print(f"Seed failed: {exc}", file=sys.stderr)
        return 1

    for filename, stats in result["files"].items():
        if args.apply:
            print(
                f"{filename}: imported {stats['imported']}, "
                f"skipped duplicates {stats['skipped']}."
            )
        else:
            print(f"{filename}: validated {stats['validated']} rows.")
    if args.apply:
        print(
            "Damage image objects: "
            f"uploaded {result['images']['uploaded']}, "
            f"reused {result['images']['reused']}, "
            f"skipped existing assessments {result['images']['skipped']}."
        )
        if result["mapped_users"]:
            print(
                "Existing user identities mapped by email: "
                f"{result['mapped_users']}. Account details were not changed."
            )
        print("Source CSV files were not modified.")
    else:
        print("Dry run only. No Supabase connection or data changes were made.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
