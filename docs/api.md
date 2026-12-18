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

## AWS integration plan

Lambda serves the API through HTTP API Gateway. DynamoDB stores pilot records. An initially disabled EventBridge schedule can fetch and store forecasts. Polly can later synthesize voice from the text contract, and SNS can deliver consented SMS after the team implements delivery and verifies AWS configuration. No credentials belong in the repository. No live AWS test has been performed by this foundation.
