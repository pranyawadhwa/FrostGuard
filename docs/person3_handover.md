# Weather API handover for Person 3

> Historical handover. This document describes an earlier project stage. See README.md and docs/api.md for current behavior.

Run the backend from the repository root and use http://127.0.0.1:8000 as the base URL.

## Endpoints

- GET /api/villages lists configured village IDs and representative coordinates.
- GET /api/weather/035749 returns weather for Goniana Kalan. Use 035740 for Gill Patti and 035734 for Bhucho Kalan. Unknown IDs return 404.
- GET /api/weather retrieves all configured villages. The response contains a weather array and a failures array. Each failure identifies the village and gives a reason. A simulated fallback appears in both arrays. A request or storage exception appears only in failures. Other villages are still processed.

## Response structure

An individual response has the following shape. Values are illustrative.

```json
{
  "village_id": "035749",
  "village_name": "Goniana Kalan",
  "latitude": 30.3419,
  "longitude": 74.9487,
  "provider": "open-meteo",
  "data_type": "forecast",
  "retrieved_at": "2026-01-01T00:00:00+00:00",
  "timezone": "Asia/Kolkata",
  "forecast_start": "2026-01-01T00:00:00+05:30",
  "forecast_end": "2026-01-01T00:00:00+05:30",
  "daily": [{"date": "2026-01-01", "temperature_2m_min": 1.0}],
  "hourly": [{
    "time": "2026-01-01T00:00:00+05:30",
    "temperature_2m": 2.0,
    "relative_humidity_2m": 80.0,
    "wind_speed_10m": 4.0,
    "cloud_cover": 10.0,
    "dew_point_2m": -1.0
  }],
  "fallback_reason": null
}
```

Coordinates are decimal degrees. Temperatures, daily minimum temperatures and dew point are in Celsius. Humidity and cloud cover are percentages. Wind speed is km/h. Hourly times and daily dates use Asia/Kolkata. Retrieval time is UTC. Forecast bounds are the first and last hourly timestamps. Numeric measurements may be null.

## Consuming weather

Use the village ID to associate records with assessments. Read hourly values by time and daily minima by date. Check data_type and provider before processing. Open-Meteo supplies model forecasts, not ground-station observations. Simulated values use the frostguard-demo provider and are synthetic fallback data. Their daily minima cover the generated hours only. Exclude simulated data from operational risk decisions unless explicitly handling a demo scenario. Check failures in batch responses and handle missing or null measurements. The API does not calculate frost risk.
