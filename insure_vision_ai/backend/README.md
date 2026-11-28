# InsureVisionAI Backend Engine

InsureVisionAI is an intelligent, privacy-first road safety, accident analysis, insurance claim support, and emergency assistance backend platform built with **Python 3.11+**, **FastAPI**, and **Supabase Postgres**. CSV files are retained as seed/import sources and for explicitly selected offline/test use.

---

## 🌟 Key Capabilities

1. **Deterministic Incident Simulation & Ingestion**: Ingests vehicle telemetry (speed, posted limit, braking latency, traffic signals, impact zone) with automatic liability evaluation.
2. **Explainable Fault Attribution Engine**: Rule-based physics and telemetry heuristics compute fault percentages between the insured driver and third parties with accompanying contributing factor breakdown.
3. **Multi-Format Accident Reports**: Generates downloadable structured JSON and paginated PDFs with fault-attribution and damage-severity infographics.
4. **Rule-Based Virtual Assistant**: Safety-first guidance covering immediate accident steps, FIR protocols, towing, medical dispatch, and claim settlement.
5. **Proximity-Aware Emergency Services**: Haversine formula calculation for finding hospitals, authorized mechanics, 24/7 towing, and rescue services sorted by distance and estimated travel time.
6. **Simulated Assistance & SOS**: One-touch SOS logging with coordinate tracking and physical assistance dispatch lifecycle tracking (`Requested` → `Accepted` → `In Progress` → `Completed`).
7. **Policy & Insurance Hub**: Manages motor insurance policies (ICICI Lombard, HDFC ERGO, Bajaj Allianz, Tata AIG) and evaluates real-time coverage status.
8. **Secure Authentication & RBAC**: Strict JWT bearer authentication with bcrypt password hashing and user record isolation.

---

## 📁 Project Structure

```text
InsureVisionAI/
└── backend/
    ├── main.py                     # FastAPI application entrypoint & middleware
    ├── requirements.txt            # Application dependencies
    ├── pytest.ini                  # Pytest runner configuration
    ├── .env.example                # Environment variable template
    ├── .env                        # Active local configuration
    ├── README.md                   # Comprehensive backend documentation
    ├── routes/
    │   ├── auth.py                 # /api/v1/auth (signup, login, me, logout)
    │   ├── dashboard.py            # /api/v1/dashboard & safety tips
    │   ├── incidents.py            # /api/v1/incidents (CRUD & simulation)
    │   ├── analysis.py             # /api/v1/analysis (attribution & factors)
    │   ├── insurance.py            # /api/v1/insurance (policy management)
    │   ├── services.py             # /api/v1/services (nearby emergency search)
    │   ├── chat.py                 # /api/v1/chat (rule-based virtual assistant)
    │   ├── sos.py                  # /api/v1/sos & /api/v1/assistance
    │   ├── reports.py              # /api/v1/reports (JSON & PDF download)
    │   └── contacts.py             # /api/v1/contacts (emergency contacts)
    ├── models/
    │   └── schemas.py              # Pydantic v2 schemas and validation models
    ├── services/
    │   ├── csv_storage.py          # CSV adapter and storage backend selector
    │   ├── supabase_storage.py     # Supabase Postgres persistence adapter
    │   ├── incident_service.py     # Incident business logic & pagination
    │   ├── analysis_service.py     # Telemetry & liability calculation engine
    │   ├── report_service.py       # JSON compiler and PDF report service
    │   └── chat_service.py         # Conversational assistant rules & intents
    ├── scripts/
    │   └── seed_supabase.py        # Idempotent CSV-to-Supabase seeder
    ├── supabase/migrations/        # Supabase SQL schema and constraints
    ├── utils/
    │   ├── security.py             # Bcrypt hashing & PyJWT token utilities
    │   └── validators.py           # Email, phone, date & CSV sanitization
    ├── data/                       # CSV seed/import files (preserved)
    │   ├── users.csv               # User profiles and password hashes
    │   ├── incidents.csv           # Telemetry observations & accident logs
    │   ├── fault_analysis.csv      # Liability percentages & confidence
    │   ├── factors.csv             # Contributing factors & liability parties
    │   ├── insurance.csv           # Policy schedules and coverage types
    │   ├── services.csv            # Hospital, mechanic, and towing directory
    │   ├── safety_tips.csv         # Curated defensive driving tips
    │   ├── contacts.csv            # Trusted emergency contacts
    │   ├── sos_requests.csv        # Emergency SOS telemetry records
    │   └── assistance_requests.csv  # Towing & rescue team dispatch logs
    ├── reports/                    # Generated document storage
    └── tests/
        ├── conftest.py             # Test fixtures & isolated temporary CSVs
        ├── test_auth.py            # Signup, login, token & health tests
        ├── test_incidents.py       # Simulation, CRUD, and pagination tests
        ├── test_analysis.py        # Fault calculation & factor tests
        ├── test_insurance.py       # Insurance, services, SOS & report tests
        └── test_contacts.py        # Emergency contact management tests
```

---

## ⚙️ Environment Setup & Installation

### 1. Prerequisites
- Python 3.11 or higher
- PowerShell, Command Prompt, or Bash

### 2. Create and Activate Virtual Environment

```bash
cd backend

# Create virtual environment
python -m venv .venv

# Activate on Windows (PowerShell):
.\.venv\Scripts\Activate.ps1

# Activate on Linux/macOS:
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Set `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and a private random
`JWT_SECRET_KEY` in `.env`. Keep the Supabase service-role key server-side;
never use it in the React app or commit it. The default `STORAGE_BACKEND` is
`supabase`; use `csv` only when intentionally running offline.

For vehicle damage assessment, set `GEMINI_API_KEY` on the backend. The model
defaults to `gemini-3.5-flash-lite`; `GEMINI_MODEL` can override it. Never put
the Gemini key in the frontend or expose it in browser requests.

### Apply schema and validate/import data

1. Create a Supabase project and open its SQL Editor.
2. Run [`supabase/migrations/202611110001_initial_schema.sql`](./supabase/migrations/202611110001_initial_schema.sql) in the SQL Editor.
3. Run [`supabase/migrations/202611280001_vehicle_damage_assessments.sql`](./supabase/migrations/202611280001_vehicle_damage_assessments.sql) to add private image storage and the per-user assessment table.
4. Configure the Supabase Project URL and server-only service-role key in `.env`.
5. Validate all source CSVs and linked private images. The default is
   validation-only and does not connect to Supabase:

   ```bash
   python -m scripts.seed_supabase
   ```

6. To verify the configured Supabase connection, all mapped table columns,
   and the private image bucket without writing any records, run:

   ```bash
   python -m scripts.seed_supabase --check-supabase
   ```

   After an import, verify source record IDs, approved user identity mappings,
   ownership links, and assessment image bytes without writing any data:

   ```bash
   python -m scripts.seed_supabase --verify-import \
     --confirm-supabase-host your-project-ref.supabase.co \
     --map-existing-users-by-email
   ```

Only after reviewing data classification, backing up the target database, and
confirming that private records should be imported, run:

```bash
python -m scripts.seed_supabase --apply --confirm-private-data \
  --confirm-supabase-host your-project-ref.supabase.co
```

If the preflight finds that a source user's email belongs to an existing
Supabase account with a different ID, it aborts before writing. Only after
confirming this is the same person, you may explicitly authorize an identity
mapping:

```bash
python -m scripts.seed_supabase --apply --confirm-private-data \
  --confirm-supabase-host your-project-ref.supabase.co \
  --map-existing-users-by-email
```

This leaves the existing account's profile and password unchanged, skips its
source `users.csv` row, and imports related records using the existing user ID.

The importer verifies the confirmation against `SUPABASE_URL`, inserts in
foreign-key order, and ignores existing IDs rather than overwriting them.
Before writing, it checks that every mapped table has the required columns and
that the private image bucket is accessible when assessment images are present.
After writing, it verifies source record IDs, mapped user identities, and
ownership links in Supabase.
Vehicle assessment metadata is imported with its private image object; an
existing object is reused only when its bytes match the source. Failed imports
report filenames and CSV line numbers without printing row contents. The
source CSVs are never modified. The import is restartable, but PostgREST
batches are not one database-wide transaction; review the summary and resolve
reported failures before making the application public.

---

## 🚀 Running the Application

Start the development server with Uvicorn:

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Once started:
- **Interactive Swagger Documentation**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc Documentation**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)
- **Health Check**: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

### Deploy on Render

The combined repository uses the root `render.yaml` Blueprint to create the
frontend and API services. In Render, create a Blueprint from the `main` branch
of `https://github.com/GaganPaul/insure_vision_ai.git`. The root manifest sets
the API service root to `insure_vision_ai/backend`, installs
`requirements.txt`, starts Uvicorn on Render's assigned port, and checks
`/health`.

Before deploying, set these service environment variables in Render:

- `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` from your Supabase project.
- `GEMINI_API_KEY` from Google AI Studio. The Blueprint configures
  `GEMINI_MODEL=gemini-3.5-flash-lite`.
- `ALLOWED_ORIGINS` to the exact URL of the deployed frontend (no trailing
  slash).

The Blueprint generates `JWT_SECRET_KEY`. Apply the initial-schema and
damage-assessment migrations in `supabase/migrations/` in order before
deploying code that writes assessment records. The demo-cleanup migration
deletes specific records and must be reviewed and run manually only if
appropriate. Do not put backend secrets in the frontend service or commit them
to Git. For local development, copy
`.env.example` to `.env` and set a private JWT key; if omitted in development,
a temporary per-process key is generated, so tokens will not survive a server
restart.

Damage assessments accept up to six JPEG, PNG, or WebP images per request
(10 MB each, 30 MB combined). Start from an incident to link each image and
its Gemini findings to that record. The incident JSON and paginated PDF
exports include linked assessment details; the PDF embeds the private evidence
photos and includes fault-attribution and damage-severity charts. Sarathi can
summarize a selected incident using its saved telemetry and damage-assessment
counts when the user is authenticated.
Before making the app public, revoke and replace any credentials that were
ever committed (including Supabase keys and JWT secrets), and update Render's
environment settings. Removing a secret from the latest commit does not erase
it from Git history. Previously documented demo credentials are public and
for local evaluation only; never use the demo account in production. If it was
imported into production, delete it or reset its password before launch.

---

## Local Data

The backend does not create demo accounts or sample records at startup. Local
CSV files may contain personal or transactional records; keep them private and
do not commit them. The data migration command is validation-only by default
and requires explicit project-host and private-data confirmation to import.

---

## 💾 Supabase Postgres storage

The API uses `services/supabase_storage.py` when `STORAGE_BACKEND=supabase`.
It accesses Postgres through the Supabase server-side API and the service-role
key, while existing FastAPI authentication and per-user authorization remain
in force. The database schema enables Row Level Security without exposing any
privileged key to clients. The original CSVs remain available for repeatable
seeding and tests use an isolated temporary CSV directory.

For intentional offline development, set `STORAGE_BACKEND=csv`; this mode
initializes empty CSV tables on startup. Register an account before using
authenticated endpoints. `APP_ENV=production` rejects CSV storage and startup
fails if the configured Supabase project or required schema is unavailable.
The application uses a private, server-side service-role key and its own
bcrypt/JWT authentication; it does not use Supabase Auth. RLS is enabled with
no policies for direct client roles, so access is denied by default outside
the authorized backend.

See the privacy-safe [CSV-to-Supabase audit](./docs/csv_supabase_audit.md) for
the dataset mapping, schema review, and remaining production verification.

---

## 📡 API Reference Overview

All application routes are served under `/api/v1`:

### 1. Authentication (`/api/v1/auth`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/signup` | Register new user account | No |
| `POST` | `/api/v1/auth/login` | Authenticate and obtain JWT access token | No |
| `GET` | `/api/v1/auth/me` | Fetch authenticated user profile | Yes |
| `POST` | `/api/v1/auth/logout` | Client token invalidation advisory | Yes |

### 2. Dashboard & Safety Tips
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/dashboard` | Aggregated user stats, latest incident & coverage | Yes |
| `GET` | `/api/v1/safety-tips` | List all 12 defensive road safety tips | No |
| `GET` | `/api/v1/safety-tips/daily` | Deterministic daily safety tip rotation | No |

### 3. Incidents (`/api/v1/incidents`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/incidents` | List user incidents with severity/status filters & pagination | Yes |
| `GET` | `/api/v1/incidents/{incident_id}` | Retrieve incident details by ID | Yes |
| `POST` | `/api/v1/incidents/simulate` | Simulate an accident with deterministic sensor telemetry | Yes |
| `PATCH` | `/api/v1/incidents/{incident_id}` | Partially update incident details | Yes |
| `DELETE` | `/api/v1/incidents/{incident_id}` | Delete incident and its analysis records | Yes |

### 4. Fault Analysis (`/api/v1/analysis`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/analysis/{incident_id}` | Compute fault percentages & factor breakdown | Yes |
| `GET` | `/api/v1/analysis/{incident_id}` | Retrieve stored fault analysis | Yes |
| `GET` | `/api/v1/analysis/{incident_id}/factors` | Retrieve list of contributing factors | Yes |

### 5. Insurance Management (`/api/v1/insurance`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/insurance` | List authenticated user's policies | Yes |
| `POST` | `/api/v1/insurance` | Register a new policy (ICICI Lombard, HDFC ERGO, etc.) | Yes |
| `PUT` | `/api/v1/insurance/{insurance_id}` | Update existing policy details | Yes |
| `DELETE` | `/api/v1/insurance/{insurance_id}` | Remove an insurance policy | Yes |

### 6. Nearby Emergency Services (`/api/v1/services`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/services` | Query nearby hospitals, mechanics, towing & rescue (Haversine) | No |
| `GET` | `/api/v1/services/{service_id}` | Retrieve single service details | No |

### 7. Emergency SOS & Physical Assistance
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/sos` | Trigger emergency SOS alert with coordinates | Yes |
| `GET` | `/api/v1/sos` | List user's SOS history | Yes |
| `GET` | `/api/v1/sos/{request_id}` | Retrieve single SOS record | Yes |
| `POST` | `/api/v1/assistance` | Request Rescue Team, Towing, or Medical Assistance | Yes |
| `GET` | `/api/v1/assistance` | List user's assistance requests | Yes |
| `GET` | `/api/v1/assistance/{request_id}` | Retrieve single assistance dispatch details | Yes |
| `PATCH` | `/api/v1/assistance/{request_id}` | Advance workflow status (Accepted → In Progress → Completed) | Yes |

### 8. Virtual Assistant (`/api/v1/chat`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/chat` | Rule-based conversational guidance & suggested actions | No |

### 9. Accident Reports (`/api/v1/reports`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/reports/{incident_id}` | Comprehensive incident report data (JSON) | Yes |
| `GET` | `/api/v1/reports/{incident_id}/download` | Download report as formatted PDF or JSON (`?format=pdf\|json`) | Yes |

### 10. Emergency Contacts (`/api/v1/contacts`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/contacts` | List trusted emergency contacts | Yes |
| `POST` | `/api/v1/contacts` | Add new emergency contact | Yes |
| `PUT` | `/api/v1/contacts/{contact_id}` | Update existing contact | Yes |
| `DELETE` | `/api/v1/contacts/{contact_id}` | Remove emergency contact | Yes |

---

## 🧪 Running Automated Tests

The test suite runs against an isolated temporary directory using Pytest and FastAPI's `TestClient`, leaving your application data untouched.

```bash
pytest tests -v
```

The suite covers:
- Health checks and system integrity
- User signup, duplicate rejection, and bcrypt authentication
- JWT generation, validation, and forged token rejection
- Incident simulation, CRUD operations, and cross-user data isolation
- Fault percentage bounds (0–100%) and sum equality ($100\%$)
- Contributing factor breakdown and legal disclaimers
- Insurance policy lifecycle and date validation
- Nearby services Haversine distance computations
- SOS alert tracking and assistance state transitions
- Pure-Python binary PDF document generation (`%PDF-1.4`)
- Contact management and CSV persistence verification

---

## ⚠️ Prototype Scope & Limitations

1. **Simulated Heuristics**: The fault attribution engine utilizes deterministic rule-based algorithms rather than a trained deep-learning computer vision model. Output percentages are for demonstration purposes and are explicitly not legally authoritative.
2. **Emergency Protocol Notice**: The SOS and Assistance endpoints record dispatch requests for simulation purposes. For real-world emergencies, motorists must dial **112** (Unified Emergency) or **108** (Ambulance) directly.
3. **Stateless JWT Invalidation**: Standard JWTs expire according to `ACCESS_TOKEN_EXPIRE_MINUTES`. Immediate revocation on logout requires a token denylist or Redis cache in production.
4. **Third-Party Integrations**: Insurer claim submissions and roadside listings represent prototype records and do not connect to external insurer underwriting APIs or live GPS fleets.
