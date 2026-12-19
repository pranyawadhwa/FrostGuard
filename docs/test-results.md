# Verification results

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
