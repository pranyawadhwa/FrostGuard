# API contract

Base URL locally is http://127.0.0.1:8000. FastAPI publishes the exact machine-readable schemas at /openapi.json and interactive examples at /docs. Field names below are case-sensitive.

## Read endpoints

- GET /api/health returns {"status":"ok","service":"frostguard"}.
- GET /api/config returns the pilot configuration.
- GET /api/villages returns the three village records.
- GET /api/weather/{village_id} returns Weather. Unknown IDs return 404.

## Weather JSON

The response contains these fields. Numeric measurements can be null when unavailable.

```json
{
  "village_id": "035749",
  "provider": "open-meteo",
  "data_type": "forecast",
  "retrieved_at": "2026-01-01T00:00:00+00:00",
  "timezone": "Asia/Kolkata",
  "forecast_start": "2026-01-01T00:00:00+05:30",
  "forecast_end": "2026-01-01T01:00:00+05:30",
  "daily": [{"date":"2026-01-01","temperature_2m_min":1.0}],
  "hourly": [{
    "time":"2026-01-01T00:00:00+05:30",
    "temperature_2m":2.0,
    "relative_humidity_2m":80.0,
    "wind_speed_10m":4.0,
    "cloud_cover":10.0,
    "dew_point_2m":-1.0
  }],
  "fallback_reason": null
}
```

This example is illustrative. Temperatures and dew point are Celsius, humidity and cloud cover are percentages, and wind speed is km/h. Dates and times use India time, except retrieval timestamps use UTC. The provider is open-meteo for forecasts and frostguard-demo for synthetic data. The data_type is forecast or simulated respectively. No actual station observations are supplied. Do not treat model values or synthetic data as observations. Daily minima in simulated data cover only the generated hours for each date. Each request stores a weather snapshot with its metadata.

## Team endpoints

- POST /api/farmers accepts name, village_id, crop, optional language (en, hi, pa), phone and sms_consent. Returns 201 Farmer with those fields plus id and created_at.
- GET /api/farmers returns an array of Farmer objects.
- POST /api/assessments accepts village_id and crop. Returns 202 with id, created_at, village_id, crop and status pending_engine. The engine must process pending assessments separately.
- GET /api/alerts returns an array of Alert objects with id, village_id, crop, message, language and created_at. The engine is responsible for writing alerts to the alert store.
- POST /api/voice accepts text and language. Returns 200 with text, language and status text_ready. Audio synthesis is a future Polly integration.
- POST /api/alerts/{alert_id}/sms accepts farmer_id. Returns 202 with id, alert_id, farmer_id and status recorded_only. Requires an existing alert and farmer with phone and consent. No SMS is sent.
- POST /api/feedback accepts optional farmer_id, rating from 1 to 5 and optional comment. Returns 201 with those fields plus id and created_at.

Crops use Wheat, Mustard or Potato. Invalid request fields return 422. Unknown villages and referenced records return 404. The OpenAPI schema is the source of truth for required fields and limits.

## Handover for Person 3

Repository remote is https://github.com/pranyawadhwa/FrostGuard. Pull the latest shared branch before integrating. Weather fetching lives in backend/weather/service.py, snapshots in backend/weather/archive.py, schemas in backend/api/weather_models.py, and configuration in backend/config/pilot_config.json. Use README.md for Windows setup and test commands. Read the test results in docs/test-results.md.

## AWS integrations

`POST /api/voice` accepts the existing `text` and `language` fields and returns:

```json
{"status":"generated","language":"hi","voice":"Aditi","mime_type":"audio/mpeg","audio_base64":"...","detail":null}
```

`audio_base64` is present only when Polly actually returned MP3 bytes. In local mode its status is `local_mode` and it contains no invented audio. English uses Aditi with `en-IN`; Hindi uses Aditi with `hi-IN`. Amazon Polly does not currently provide Punjabi (`pa-IN`), so Punjabi returns `unsupported_language` with no audio.

`POST /api/alerts/{alert_id}/sms` returns a status such as `accepted_by_sns`, `disabled`, `local_mode`, `invalid_phone`, `permission_denied`, or `failed`. `accepted_by_sns` means SNS accepted the publish request, not that a phone received it. Phone numbers must be E.164, e.g. `+919876543210`.

Storage helpers are `create_farmer`, `get_farmer`, `list_farmers`, `save_assessment`, `get_alerts`, and `save_feedback` in `backend/storage/repository.py`. Records use the shared DynamoDB table with a kind/id key; villages, assessments, alerts, feedback and notification history use separate kinds.

## AWS setup (simple version)

1. Install Python 3.12 and run the README local setup commands. Local mode is the default; it uses memory and never contacts AWS.
2. To deploy, install the AWS CLI and AWS SAM CLI, sign in with an IAM identity that can deploy CloudFormation/SAM, then run `sam build --template-file infra/template.yaml` and `sam deploy --guided` from the repository root.
3. Lambda receives only IAM-role permissions for DynamoDB, Polly synthesis and SNS publishing. Do not create or paste access keys into this project. If you use the AWS CLI locally, configure its normal credential profile outside the repository.
4. After deployment, set `FROSTGUARD_SMS_ENABLED=true` only after the SNS account/region is approved for production SMS and spending limits/origination requirements are configured. Set `FROSTGUARD_AWS_MODE=aws` only in an AWS environment with the Lambda role. Keep it `local` for demos.

## Previous plan

Lambda serves the API through HTTP API Gateway. DynamoDB stores pilot records. An initially disabled EventBridge schedule can fetch and store forecasts. Polly can later synthesize voice from the text contract, and SNS can deliver consented SMS after the team implements delivery and verifies AWS configuration. No credentials belong in the repository. No live AWS test has been performed by this foundation.
