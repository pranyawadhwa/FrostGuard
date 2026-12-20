# Verification results

## Current integration verification (20 Dec 2026)

- Baseline Python suite: 52 tests ran; 4 errors in journey and notification tests because `/api/alerts` called `get_alerts()` without importing it in `backend/main.py`.
- After fixing the import, Python suite: 52 passed in default mode and 52 passed with local simulated weather and AWS disabled.
- Node dashboard tests: 4 passed.
- Vite production build: passed.
- `git diff --check`: passed.
- The in-process FastAPI tests cover health/configuration, all three configured villages, registration, assessment persistence, multilingual advisory, alert retrieval, feedback, voice responses, and simulated weather behavior.
- Uvicorn logged successful application startup, but direct HTTP health/docs checks from this execution environment timed out. The standalone browser journey and visual interactions could not be verified here.
- AWS adapters were tested with fakes. No AWS deployment, live service calls or SMS delivery tests were performed.

## Historical verification records

## Automated tests

Command

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Result — 9 tests passed. Tests cover village coordinates, unknown IDs, API responses, forecast parsing, simulated fallback, data labels and team contracts. Weather tests use controlled HTTP responses so they work offline. The test client emitted a Starlette deprecation warning about its HTTP transport. The tests still passed.

## Live weather check

Open-Meteo returned forecast data for all three configured villages.

| Village ID | Provider | Type | Hourly records |
| --- | --- | --- | --- |
| 035749 | open-meteo | forecast | 72 |
| 035740 | open-meteo | forecast | 72 |
| 035734 | open-meteo | forecast | 72 |

This check fetched the provider response directly. Network availability can change.

## AWS

The Lambda handler imported successfully in the local Python environment. SAM CLI was unavailable. No AWS deployment, DynamoDB, Polly, SNS or EventBridge integration was tested.

## Person 4 integration verification (19 Dec 2026)

Ran `python -m unittest discover -s tests -v` in a project virtual environment. Result: **42 tests passed**. The suite includes mocked DynamoDB storage, Polly English/Hindi MP3 encoding, truthful Punjabi unsupported handling, SNS publish acceptance, invalid phone/configuration failures, disabled SMS, and local demo mode. No live AWS account, Polly request, DynamoDB table, or SMS was used during these tests.
