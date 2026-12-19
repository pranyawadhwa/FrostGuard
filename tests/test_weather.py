import unittest
import os
from datetime import datetime, timezone
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from backend.config import VILLAGES
from backend.main import app
from backend.weather.service import get_weather, parse_forecast

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
RAW = {
    "hourly": {"time": ["2026-01-01T00:00"], "temperature_2m": [2],
               "relative_humidity_2m": [80], "wind_speed_10m": [4],
               "cloud_cover": [10], "dew_point_2m": [-1]},
    "daily": {"time": ["2026-01-01"], "temperature_2m_min": [1]},
}


class WeatherTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        mode = patch.dict(os.environ, {"FROSTGUARD_WEATHER_MODE": "live"})
        mode.start()
        self.addCleanup(mode.stop)

    def forecast(self, village_id):
        return parse_forecast(RAW, VILLAGES[village_id], NOW)

    def test_metadata_and_measurements(self):
        for village_id, village in VILLAGES.items():
            data = self.forecast(village_id)
            self.assertEqual(data["village_name"], village["name"])
            self.assertEqual(data["latitude"], village["latitude"])
            self.assertEqual(data["longitude"], village["longitude"])
            self.assertEqual(data["forecast_start"], data["hourly"][0]["time"])
            self.assertEqual(data["forecast_end"], data["hourly"][-1]["time"])
            self.assertEqual(data["daily"][0]["temperature_2m_min"], 1)
            self.assertEqual(data["hourly"][0]["dew_point_2m"], -1)

    def test_all_villages(self):
        with patch("backend.main.fetch_and_store", side_effect=self.forecast):
            response = self.client.get("/api/weather")
        self.assertEqual(response.status_code, 200)
        self.assertEqual({w["village_id"] for w in response.json()["weather"]}, set(VILLAGES))
        self.assertEqual(response.json()["failures"], [])

    def test_batch_partial_failure_and_simulation(self):
        def fetch(village_id):
            if village_id == "035749":
                raise RuntimeError("unavailable")
            if village_id == "035740":
                with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503))) as client:
                    return get_weather(village_id, client, NOW)
            return self.forecast(village_id)
        with patch("backend.main.fetch_and_store", side_effect=fetch):
            response = self.client.get("/api/weather")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual({f["village_id"] for f in data["failures"]}, {"035749", "035740"})
        self.assertEqual({w["data_type"] for w in data["weather"]}, {"forecast", "simulated"})

    def test_individual_and_unknown(self):
        with patch("backend.main.fetch_and_store", side_effect=self.forecast) as fetch:
            response = self.client.get("/api/weather/035749")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["village_id"], "035749")
            self.assertEqual(self.client.get("/api/weather/no-such-village").status_code, 404)
            fetch.assert_called_once_with("035749")

    def test_timeout_and_invalid_json_fallback(self):
        def timeout(request):
            raise httpx.ReadTimeout("timeout", request=request)
        for handler in (timeout, lambda r: httpx.Response(200, text="invalid")):
            with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                data = get_weather("035749", client, NOW)
            self.assertEqual(data["data_type"], "simulated")
            self.assertEqual(data["provider"], "frostguard-demo")
            self.assertEqual(data["village_name"], VILLAGES["035749"]["name"])
            self.assertTrue(data["fallback_reason"])
