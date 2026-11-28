# InsureVisionAI frontend

React/Vite frontend for the FastAPI application in `../insure_vision_ai/backend`.
Authentication, incidents, insurance policies, emergency contacts, simulated
SOS/assistance requests, service listings, reports, and chat use the backend API.
The map illustration and several home-page feature cards remain visual demos.

## Run locally

Start the backend in one terminal:

```bash
cd ../insure_vision_ai/backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Start the frontend in another terminal:

```bash
npm ci
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` to `http://127.0.0.1:8000`.
The backend API docs are available at `http://127.0.0.1:8000/docs`.

For a deployed frontend, set `VITE_API_BASE_URL` to the backend API root
(for example, `https://api.example.com/api/v1`) and configure the backend's
`ALLOWED_ORIGINS` to include the deployed frontend origin.

## Deploy on Render

The combined repository uses the root [`render.yaml`](../render.yaml) Blueprint
to create both the API and frontend services. Connect the repository
`GaganPaul/insure_vision_ai` on the `main` branch to Render and choose **New
Blueprint Instance**. Review the two services before creating them.

Before deploying:

1. In Supabase, verify the project and apply the checked-in schema migrations
   from `../insure_vision_ai/backend/supabase/migrations/` in order. Do not run
   the demo cleanup migration unless you have reviewed its targeted deletes.
2. Set the API service's `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`,
   `GEMINI_API_KEY`, and `ALLOWED_ORIGINS` in Render. Set `ALLOWED_ORIGINS` to
   the exact frontend origin (without a trailing slash). The Blueprint creates
   `JWT_SECRET_KEY`; keep all backend secrets out of frontend settings.
3. After Render creates both services, set the frontend build variable
   `VITE_API_BASE_URL` to the API service URL ending in `/api/v1`, for example
   `https://your-api.onrender.com/api/v1`, then redeploy the frontend. The
   production build fails if this URL is missing or malformed.
4. Verify the API's `/health` endpoint and use the deployed frontend to test
   signup, login, incident workflows, reports, and damage assessments.

Do not import local CSV records until you have backed up the target database,
verified the project hostname, and explicitly authorized the private data
transfer. The seeder validates by default and never overwrites existing IDs.
Rotate credentials that were ever committed, and do not use any documented
demo account in production. Do not commit, push, or create Render services
until the private-data and credential reviews are complete.

## Development

```bash
npm run build
npm run preview
```

Requires Node 20+. SOS and physical-assistance requests are backend-recorded
simulations only and do not contact emergency services. Pressing SOS requests
the browser's current GPS coordinates; location permission and a secure browser
context (HTTPS or localhost) are required. Assistance requests use the location
entered in their form. Call 112 in a real emergency.
