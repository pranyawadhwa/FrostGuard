import os
import unittest
from unittest.mock import patch
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from backend.config import VILLAGES
from backend.main import app
from backend.storage import repository
from backend.weather.service import simulated
from backend.integration import scheduled_assessments


class JourneyTests(unittest.TestCase):
    def setUp(self):
        self.previous = repository.store
        repository.store = repository.MemoryStore()
        repository._records.clear()
        self.client = TestClient(app)
        self.weather = patch("backend.integration.fetch_and_store", side_effect=self.forecast)
        self.weather.start()
        self.addCleanup(self.weather.stop)

    def tearDown(self):
        repository.store = self.previous
        repository._records.clear()

    def forecast(self, village_id):
        return simulated(VILLAGES[village_id], datetime(2026, 1, 1, tzinfo=timezone.utc))

    def test_full_demo_journey_all_villages(self):
        for vid, village in VILLAGES.items():
            with self.subTest(village=vid):
                profile = {"name": "Demo", "village_id": vid, "crop": "Wheat",
                           "growth_stage": "sensitive_growth", "language": "en",
                           "phone": "+919876543210", "sms_consent": True}
                farmer = self.client.post("/api/farmers", json=profile)
                self.assertEqual(farmer.status_code, 201)
                fid = farmer.json()["id"]
                self.assertEqual(self.forecast(vid)["data_type"], "simulated")
                response = self.client.post("/api/assessments", json={
                    "farmer_id": fid, "village_id": vid, "crop": "Wheat",
                    "growth_stage": "sensitive_growth", "language": "en"})
                self.assertEqual(response.status_code, 202, response.text)
                a = response.json()
                self.assertEqual(a["status"], "ok")
                self.assertTrue(a["simulated"])
                self.assertEqual(a["weather_source"], "frostguard-demo")
                self.assertTrue(a["weather_retrieved_at"])
                self.assertIsInstance(a["risk_score"], int)
                self.assertEqual(set(a["advisories"]), {"en", "hi", "pa"})
                self.assertEqual(a["result"]["village_id"], vid)
                self.assertEqual(repository.store.get("assessment", a["id"])["risk_score"], a["risk_score"])
                alerts = self.client.get("/api/alerts").json()
                alert = next(x for x in alerts if x["assessment_id"] == a["id"] and x["language"] == "en")
                sms = self.client.post("/api/alerts/"+alert["id"]+"/sms", json={"farmer_id": fid}).json()
                self.assertEqual(sms["status"], "simulated_blocked")
                duplicate = self.client.post("/api/alerts/"+alert["id"]+"/sms", json={"farmer_id": fid}).json()
                self.assertEqual(duplicate["status"], "duplicate")
                for lang in ("en", "hi", "pa"):
                    voice = self.client.post("/api/voice", json={"text": a["advisories"][lang], "language": lang})
                    self.assertEqual(voice.status_code, 200)
                    self.assertIsNone(voice.json()["audio_base64"])
                feedback = self.client.post("/api/feedback", json={"farmer_id": fid, "rating": 5})
                self.assertEqual(feedback.status_code, 201)

    def test_stage_and_farmer_validation(self):
        body = {"village_id": "035749", "crop": "Wheat", "growth_stage": "wrong"}
        self.assertEqual(self.client.post("/api/assessments", json=body).status_code, 422)
        body["growth_stage"] = "vegetative"
        body["farmer_id"] = "missing"
        self.assertEqual(self.client.post("/api/assessments", json=body).status_code, 404)

    def test_scheduled_assessments(self):
        farmer = self.client.post("/api/farmers", json={
            "name": "Demo", "village_id": "035740", "crop": "Mustard", "growth_stage": "maturity"}).json()
        results = scheduled_assessments()
        self.assertEqual(len(results["villages"]), 3)
        self.assertEqual(len(results["farmers"]), 1)
        self.assertEqual(results["farmers"][0]["status"], "ok")
        record = repository.store.get("assessment", results["farmers"][0]["assessment_id"])
        self.assertEqual(record["farmer_id"], farmer["id"])
        self.assertEqual(record["growth_stage"], "maturity")

    def test_notification_once_for_forecast(self):
        def forecast(vid):
            w = self.forecast(vid)
            w.update(provider="open-meteo", data_type="forecast", fallback_reason=None)
            return w
        farmer = self.client.post("/api/farmers", json={"name": "Demo", "village_id": "035749",
            "crop": "Wheat", "phone": "+919876543210", "sms_consent": True}).json()
        with patch("backend.integration.fetch_and_store", side_effect=forecast), patch(
            "backend.main.publish_frost_sms", return_value={"status": "accepted_by_sns",
            "message_id": "test-id", "delivery": "unknown", "detail": None}) as publish:
            a = self.client.post("/api/assessments", json={"farmer_id": farmer["id"],
                "village_id": "035749", "crop": "Wheat"}).json()
            alert = next(x for x in self.client.get("/api/alerts").json() if x["assessment_id"] == a["id"])
            path = "/api/alerts/"+alert["id"]+"/sms"
            self.assertEqual(self.client.post(path, json={"farmer_id": farmer["id"]}).json()["status"], "accepted_by_sns")
            self.assertEqual(self.client.post(path, json={"farmer_id": farmer["id"]}).json()["status"], "duplicate")
            publish.assert_called_once()

    def test_frontend_and_options(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/app.js").status_code, 200)
        self.assertIn("vegetative", self.client.get("/api/options").json()["growth_stages"])

    def test_voice_response_with_mocked_audio(self):
        with patch("backend.main.synthesize_advisory", return_value={
            "status": "generated", "language": "en", "mime_type": "audio/mpeg",
            "audio_base64": "dGVzdA=="}):
            result = self.client.post("/api/voice", json={"text": "Demo", "language": "en"}).json()
        self.assertEqual(result["status"], "generated")
        self.assertEqual(result["mime_type"], "audio/mpeg")

    def test_weather_snapshot_has_storage_timestamp(self):
        from backend.weather.archive import fetch_and_store
        with patch("backend.weather.archive.get_weather", return_value=self.forecast("035749")):
            fetch_and_store("035749")
        record = repository.store.list("weather")[0]
        self.assertEqual(record["created_at"], record["weather"]["retrieved_at"])

    def test_assessment_returns_the_weather_used_by_engine(self):
        from backend.frost_engine import assess_frost_risk
        snapshot = self.forecast("035749")
        snapshot["hourly"][0]["temperature_2m"] = -3.0
        with patch("backend.integration.fetch_and_store", return_value=snapshot) as fetch, patch(
            "backend.integration.assess_frost_risk", wraps=assess_frost_risk
        ) as engine:
            response = self.client.post("/api/assessments", json={
                "village_id": "035749", "crop": "Potato", "growth_stage": "sensitive_growth", "language": "hi"})
        self.assertEqual(response.status_code, 202)
        fetch.assert_called_once_with("035749")
        engine.assert_called_once_with(snapshot, "Potato", "sensitive_growth", "hi")
        result = response.json()
        self.assertEqual(result["weather"], snapshot)
        self.assertEqual(result["result"], assess_frost_risk(snapshot, "Potato", "sensitive_growth", "hi"))
        self.assertEqual(self.client.get("/api/assessments").json()[0]["weather"], snapshot)

    def test_assessment_updates_farmer_language_for_schedule(self):
        farmer = self.client.post("/api/farmers", json={
            "name": "Demo", "village_id": "035734", "crop": "Mustard", "language": "en"}).json()
        for language in ("hi", "pa", "en"):
            response = self.client.post("/api/assessments", json={
                "farmer_id": farmer["id"], "village_id": "035734", "crop": "Mustard", "language": language})
            self.assertEqual(response.status_code, 202)
            self.assertEqual(response.json()["advisory_language"], language)
            self.assertEqual(repository.get_farmer(farmer["id"])["language"], language)
            self.assertEqual(set(response.json()["advisories"]), {"en", "hi", "pa"})
