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
