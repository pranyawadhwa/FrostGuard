"""Open-Meteo model forecasts and explicitly synthetic fallback."""
from datetime import datetime, timedelta, timezone
import math
import os
from zoneinfo import ZoneInfo

import httpx

from backend.config import VILLAGES

URL = "https://api.open-meteo.com/v1/forecast"
TZ = ZoneInfo("Asia/Kolkata")


def number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return float(value)
    return None


def parse_forecast(raw, village, retrieved_at):
    hourly = raw["hourly"]
    daily = raw["daily"]
    dates = daily["time"]
    mins = daily["temperature_2m_min"]
    if not dates or len(dates) != len(mins):
        raise ValueError("Invalid daily data")
    times = hourly["time"]
    if not times:
        raise ValueError("Empty hourly data")
    keys = ["temperature_2m", "relative_humidity_2m", "wind_speed_10m", "cloud_cover", "dew_point_2m"]
    rows = []
    for index, stamp in enumerate(times):
        local = datetime.fromisoformat(stamp)
        if local.tzinfo is None:
            local = local.replace(tzinfo=TZ)
        row = {"time": local.isoformat()}
        for key in keys:
            values = hourly.get(key, [])
            row[key] = number(values[index]) if index < len(values) else None
        rows.append(row)
    return {
        "village_id": village["id"],
        "village_name": village["name"],
        "latitude": village["latitude"],
        "longitude": village["longitude"],
        "provider": "open-meteo",
        "data_type": "forecast",
        "retrieved_at": retrieved_at.isoformat(),
        "timezone": "Asia/Kolkata",
        "forecast_start": rows[0]["time"],
        "forecast_end": rows[-1]["time"],
        "daily": [{"date": d, "temperature_2m_min": number(t)} for d, t in zip(dates, mins)],
        "hourly": rows,
        "fallback_reason": None,
    }


def simulated(village, now):
    start = now.astimezone(TZ).replace(minute=0, second=0, microsecond=0)
    rows = []
    for hour in range(24):
        t = start + timedelta(hours=hour)
        temperature = 5 + 4 * math.cos((t.hour - 14) * math.pi / 12)
        rows.append({"time": t.isoformat(), "temperature_2m": round(temperature, 1),
                     "relative_humidity_2m": 75.0, "wind_speed_10m": 5.0,
                     "cloud_cover": 15.0, "dew_point_2m": round(temperature - 3, 1)})
    dates = sorted({r["time"][:10] for r in rows})
    return {"village_id": village["id"], "village_name": village["name"],
            "latitude": village["latitude"], "longitude": village["longitude"], "provider": "frostguard-demo",
            "data_type": "simulated", "retrieved_at": now.isoformat(),
            "timezone": "Asia/Kolkata", "forecast_start": rows[0]["time"],
            "forecast_end": rows[-1]["time"],
            "daily": [{"date": d, "temperature_2m_min": min(r["temperature_2m"] for r in rows if r["time"][:10] == d)} for d in dates],
            "hourly": rows, "fallback_reason": "Live forecast unavailable or invalid"}


def get_weather(village_id, client=None, now=None):
    village = VILLAGES[village_id]
    now = now or datetime.now(timezone.utc)
    if os.getenv("FROSTGUARD_WEATHER_MODE", "live").lower() == "simulated":
        return simulated(village, now)
    params = {
        "latitude": village["latitude"], "longitude": village["longitude"],
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,cloud_cover,dew_point_2m",
        "daily": "temperature_2m_min", "timezone": "Asia/Kolkata",
        "forecast_days": 3, "wind_speed_unit": "kmh",
    }
    try:
        response = (client.get(URL, params=params, timeout=8) if client else
                    httpx.get(URL, params=params, timeout=8))
        response.raise_for_status()
        return parse_forecast(response.json(), village, now)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        return simulated(village, now)
