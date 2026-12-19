# FrostGuard API

The local base URL is http://127.0.0.1:8000. The same server serves the dashboard. FastAPI publishes schemas at /openapi.json and interactive documentation at /docs.

## Configuration and weather

- GET /api/health returns service health.
- GET /api/config returns the central pilot configuration.
- GET /api/options returns supported growth stages and language codes.
- GET /api/villages returns the configured village records.
- GET /api/weather/{village_id} returns weather for one village. Unknown IDs return 404.
- GET /api/weather returns weather and failures arrays for all villages. Simulated fallbacks also appear in failures.

Weather includes village_id, village_name, latitude, longitude, provider, data_type, retrieved_at, timezone, forecast_start, forecast_end, daily, hourly and fallback_reason. Temperatures and dew point use Celsius, humidity and cloud cover use percent, and wind uses km/h. Hourly times include an offset. Numeric measurements can be null.

Open-Meteo supplies model forecasts. Simulated data is synthetic and cannot be used as an operational forecast or station observation.

## Profiles and assessments

POST /api/farmers accepts name, village_id, crop, growth_stage, language, optional phone and sms_consent. GET /api/farmers lists profiles.

POST /api/assessments accepts village_id, crop, growth_stage, language and optional farmer_id. When a farmer is supplied, village and crop must match. The request retrieves weather, calculates the village and personalized scores and stores the result. The response includes the exact input snapshot in weather, plus weather_source, data_type, weather_retrieved_at, simulated, risk_score, risk_category, advisory_language, advisories and the full engine result. Older records may have weather set to null. GET /api/assessments lists records.

The default growth stage for older clients is vegetative. Scores are illustrative and require expert validation. Advisory codes are en, hi and pa.

## Alerts and feedback

GET /api/alerts lists language-specific alerts with assessment IDs and weather provenance.

POST /api/alerts/{alert_id}/sms accepts farmer_id. The farmer must match the alert village and crop, have a phone number and consent. The response reports the attempt status and delivery state. Simulated alerts are blocked. Repeated attempts for the same local retrieval date and notification key return duplicate. An SNS accepted status leaves handset delivery unknown.

POST /api/voice accepts text and language. AWS mode may return audio_base64 with mime_type audio/mpeg. Local mode returns a status without audio. Punjabi is unsupported by the Polly adapter.

POST /api/feedback accepts optional farmer_id, rating from 1 to 5 and comment.

## Scheduled processing

The scheduled Lambda event retrieves weather and stores a village score for each configured village. It then creates personalized assessments for registered farmers using their stored stage and language. Each village and farmer failure is reported independently. Scheduled processing does not send SMS automatically.
