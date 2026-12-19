# Verification results

## Current integration verification

- Python unittest suite with live weather mode selected — 52 passed.
- Python unittest suite with simulated mode selected — 52 passed. Forecast tests select live mode with mocked responses.
- Node dashboard logic tests — 4 passed using a simulated DOM.
- The Starlette test client emitted a deprecation warning. Tests completed successfully.
- Live Open-Meteo was attempted for 035749, 035740 and 035734. Each returned labelled simulated fallback with 24 hourly records. Live forecasts remain unverified in this environment.
- The local server started, but browser access timed out. Visual layout, console errors and mobile interaction remain unverified.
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
