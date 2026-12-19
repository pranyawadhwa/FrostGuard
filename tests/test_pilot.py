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
    "hourly": {
        "time": ["2026-01-01T00:00", "2026-01-01T01:00"],
        "temperature_2m": [2, 1], "relative_humidity_2m": [80, 81],
        "wind_speed_10m": [4, 5], "cloud_cover": [10, 20],
        "dew_point_2m": [-1, -2],
    },
    "daily": {"time": ["2026-01-01"], "temperature_2m_min": [1]},
}


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        mode = patch.dict(os.environ, {"FROSTGUARD_WEATHER_MODE": "live"})
        mode.start()
        self.addCleanup(mode.stop)

    def test_villages_and_coordinates(self):
        expected = {"035749": (30.3419, 74.9487), "035740": (30.27535, 74.94087),
                    "035734": (30.2376, 75.0816)}
        self.assertEqual(set(VILLAGES), set(expected))
        self.assertEqual(len(self.client.get("/api/villages").json()), 3)
        for key, coords in expected.items():
            self.assertEqual((VILLAGES[key]["latitude"], VILLAGES[key]["longitude"]), coords)

    def test_unknown_rejected(self):
        self.assertEqual(self.client.get("/api/weather/unknown").status_code, 404)
        self.assertEqual(self.client.post("/api/assessments", json={"village_id": "unknown", "crop": "Wheat"}).status_code, 404)

    def test_parse_forecast(self):
        data = parse_forecast(RAW, VILLAGES["035749"], NOW)
        self.assertEqual(data["data_type"], "forecast")
        self.assertEqual(data["provider"], "open-meteo")
        self.assertEqual(data["hourly"][0]["time"], "2026-01-01T00:00:00+05:30")
        self.assertEqual(data["daily"][0]["temperature_2m_min"], 1)
        self.assertEqual(data["hourly"][1]["dew_point_2m"], -2)

    def test_request_coordinates(self):
        def respond(request):
            self.assertEqual(request.url.params["latitude"], "30.27535")
            self.assertEqual(request.url.params["longitude"], "74.94087")
            return httpx.Response(200, json=RAW)
        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            data = get_weather("035740", client, NOW)
        self.assertEqual(data["data_type"], "forecast")

    def test_fallback(self):
        def fail(request):
            return httpx.Response(503)
        with httpx.Client(transport=httpx.MockTransport(fail)) as client:
            data = get_weather("035734", client, NOW)
        self.assertEqual(data["data_type"], "simulated")
        self.assertEqual(data["provider"], "frostguard-demo")
        self.assertTrue(data["fallback_reason"])
        self.assertEqual(len(data["hourly"]), 24)

    def test_invalid_payload_fallback(self):
        with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={}))) as client:
            self.assertEqual(get_weather("035749", client, NOW)["data_type"], "simulated")

    def test_api_weather_schema(self):
        with patch("backend.weather.archive.get_weather", return_value=parse_forecast(RAW, VILLAGES["035749"], NOW)):
            response = self.client.get("/api/weather/035749")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data_type"], "forecast")

    def test_team_contracts(self):
        farmer = self.client.post("/api/farmers", json={"name": "Demo", "village_id": "035749", "crop": "Wheat"})
        self.assertEqual(farmer.status_code, 201)
        fid = farmer.json()["id"]
        with patch("backend.integration.fetch_and_store", return_value=parse_forecast(RAW, VILLAGES["035749"], NOW)):
            self.assertEqual(self.client.post("/api/assessments", json={"village_id": "035749", "crop": "Wheat"}).status_code, 202)
        voice = self.client.post("/api/voice", json={"text": "Demo", "language": "pa"}).json()
        self.assertEqual(voice["status"], "unsupported_language")
        self.assertIsNone(voice["audio_base64"])
        self.assertEqual(self.client.post("/api/feedback", json={"farmer_id": fid, "rating": 5}).status_code, 201)
        self.assertEqual(self.client.post("/api/alerts/missing/sms", json={"farmer_id": fid}).status_code, 404)

    def test_no_observations_claimed(self):
        self.assertEqual(parse_forecast(RAW, VILLAGES["035749"], NOW)["data_type"], "forecast")
        with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))) as client:
            self.assertEqual(get_weather("035749", client, NOW)["data_type"], "simulated")


if __name__ == "__main__":
    unittest.main()
