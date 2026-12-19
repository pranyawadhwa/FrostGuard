# FrostGuard farmer dashboard

React + Vite + Tailwind frontend for the Bathinda pilot. It uses the configured API contract and village list; the UI does not support arbitrary locations.

## Run on Windows

Open **two PowerShell windows** in the repository folder (`FrostGuard-main`, the folder that contains `backend` and `frontend`).

In PowerShell window 1, start the API:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

In PowerShell window 2, start the website:

```powershell
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite (usually http://localhost:5173). The Vite development server forwards `/api` requests to `http://127.0.0.1:8000`, avoiding a browser CORS setup for local work. Stop either server with **Ctrl+C**.

To point the built website at a different API host, create `frontend/.env.local` and set `VITE_API_BASE_URL=https://your-api-host`. Restart Vite after changing environment settings. Never put AWS credentials in a Vite environment file; browser environment values are public.

Build the static frontend with:

```powershell
npm run build
```

The output is in `frontend/dist`. Use the API base URL for the deployed backend when hosting these files.

## Current backend contract limits

- Registration stores name, phone, village, crop, language and SMS consent. The form shows growth stage for the farmer, but the current farmer API has no growth-stage field, so that value is not saved.
- Assessment POST only creates a `pending_engine` record. The displayed 0–100 indicator is a clearly labeled estimate derived from forecast minimum temperature and humidity; it is not the frost engine's assessment or a personalized crop score. Current-session requests appear in the UI. The API has no assessment list endpoint.
- Voice POST currently returns `{text, language, status: "text_ready"}`. It returns no MP3, so the page displays returned text and does not invent audio playback or claim Amazon Polly synthesis.
- Alert history reads `GET /api/alerts`. It will remain empty until the frost engine writes alerts.
- Weather endpoint data is marked `forecast` or `simulated`. The API has no station observation data.
- Feedback is submitted to `POST /api/feedback`.

The project backend currently does not include CORS middleware. Local development uses Vite's proxy. For a separate deployed frontend origin, configure a same-origin reverse proxy or add an approved backend CORS configuration during team integration.
