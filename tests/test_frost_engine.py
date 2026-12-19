import copy
import unittest

from backend.config import CONFIG, VILLAGES
from backend.frost_engine import (
    assess_frost_risk,
    calculate_village_risk,
    generate_advisory,
    personalize_crop_risk,
    supported_crops,
    supported_growth_stages,
    supported_languages,
)
from backend.frost_engine.advisories import RULES


def weather(village_id="035749", minimum=4, hourly=None, data_type="forecast"):
    village = VILLAGES[village_id]
    if hourly is None:
        hourly = [{
            "time": "2026-01-01T00:00:00+05:30",
            "temperature_2m": None,
            "relative_humidity_2m": None,
            "wind_speed_10m": None,
            "cloud_cover": None,
            "dew_point_2m": None,
        }]
    return {
        "village_id": village["id"],
        "village_name": village["name"],
        "latitude": village["latitude"],
        "longitude": village["longitude"],
        "provider": "frostguard-demo" if data_type == "simulated" else "open-meteo",
        "data_type": data_type,
        "retrieved_at": "2026-01-01T00:00:00+00:00",
        "timezone": "Asia/Kolkata",
        "forecast_start": "2026-01-01T00:00:00+05:30",
        "forecast_end": "2026-01-01T00:00:00+05:30",
        "fallback_reason": "Live forecast unavailable or invalid" if data_type == "simulated" else None,
        "daily": [{"date": "2026-01-01", "temperature_2m_min": minimum}],
        "hourly": hourly,
    }


class VillageScoreTests(unittest.TestCase):
    def test_three_villages_keep_identity_and_share_the_score(self):
        scores = []
        for village_id, village in VILLAGES.items():
            result = calculate_village_risk(weather(village_id, minimum=4))
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["village_id"], village["id"])
            self.assertEqual(result["village_name"], village["name"])
            self.assertEqual(result["latitude"], village["latitude"])
            self.assertEqual(result["longitude"], village["longitude"])
            scores.append(result["village_score"])
        self.assertEqual(scores, [50, 50, 50])
        self.assertEqual(set(VILLAGES), {"035749", "035740", "035734"})

    def test_categories_and_exact_boundaries(self):
        expected = {
            10: (0, "Low"),
            8: (0, "Low"),
            4.88: (39, "Low"),
            4.8: (40, "Moderate"),
            4: (50, "Moderate"),
            2.48: (69, "Moderate"),
            2.4: (70, "High"),
            0: (100, "High"),
            -2: (100, "High"),
        }
        for minimum, (score, category) in expected.items():
            result = calculate_village_risk(weather(minimum=minimum))
            self.assertEqual(result["village_score"], score, minimum)
            self.assertEqual(result["risk_category"], category, minimum)

    def test_same_weather_is_deterministic_and_crop_free(self):
        sample = weather(minimum=2.4, hourly=[{
            "time": "2026-01-01T00:00:00+05:30",
            "temperature_2m": 1.0,
            "relative_humidity_2m": 95,
            "wind_speed_10m": 3,
            "cloud_cover": 10,
            "dew_point_2m": 0.0,
        }])
        first = calculate_village_risk(sample)
        second = calculate_village_risk(copy.deepcopy(sample))
        self.assertEqual(first, second)
        self.assertEqual(first["status"], "ok")
        self.assertIn("not part", first["explanation"].lower())

    def test_missing_and_null_measurements_still_score_from_temperature(self):
        sample = weather(minimum=4, hourly=[{
            "time": "2026-01-01T00:00:00+05:30",
            "temperature_2m": None,
            "relative_humidity_2m": None,
            "cloud_cover": None,
        }])
        result = calculate_village_risk(sample)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["village_score"], 50)
        unused = {factor["name"] for factor in result["factors"] if not factor["used"]}
        self.assertEqual(unused, {"cold_persistence", "humidity", "wind", "cloud_cover", "dew_point"})

    def test_renormalized_weights_with_partial_data(self):
        sample = weather(minimum=4, hourly=[{
            "time": "2026-01-01T00:00:00+05:30",
            "temperature_2m": None,
            "relative_humidity_2m": 90,
            "wind_speed_10m": None,
            "cloud_cover": None,
            "dew_point_2m": None,
        }])
        result = calculate_village_risk(sample)
        humidity = next(factor for factor in result["factors"] if factor["name"] == "humidity")
        self.assertEqual(humidity["component"], 100)
        self.assertEqual(result["village_score"], 64)
        self.assertEqual(result["risk_category"], "Moderate")

    def test_dew_point_dryness_multiplier(self):
        sample = weather(minimum=8, hourly=[{
            "time": "2026-01-01T00:00:00+05:30",
            "temperature_2m": 5,
            "relative_humidity_2m": None,
            "wind_speed_10m": None,
            "cloud_cover": None,
            "dew_point_2m": 0,
        }])
        result = calculate_village_risk(sample)
        dew = next(factor for factor in result["factors"] if factor["name"] == "dew_point")
        self.assertEqual(dew["depression_celsius"], 5)
        self.assertEqual(dew["moisture_multiplier"], 0.75)
        self.assertEqual(dew["component"], 75)

    def test_insufficient_weather_does_not_invent_a_score(self):
        sample = weather(minimum=None)
        result = calculate_village_risk(sample)
        self.assertEqual(result["status"], "unavailable")
        self.assertIsNone(result["village_score"])
        self.assertIsNone(result["risk_category"])

    def test_invalid_measurements_and_shapes(self):
        self.assertEqual(calculate_village_risk(None)["error"], "invalid_input")
        self.assertEqual(calculate_village_risk(["nope"])["error"], "invalid_input")
        bad_number = weather(hourly=[{
            "time": "2026-01-01T00:00:00+05:30",
            "temperature_2m": "cold",
            "relative_humidity_2m": None,
            "wind_speed_10m": None,
            "cloud_cover": None,
            "dew_point_2m": None,
        }])
        self.assertEqual(calculate_village_risk(bad_number)["error"], "invalid_input")
        humid = weather(hourly=[{
            "time": "2026-01-01T00:00:00+05:30",
            "temperature_2m": 1,
            "relative_humidity_2m": 140,
            "wind_speed_10m": -3,
            "cloud_cover": None,
            "dew_point_2m": None,
        }])
        self.assertEqual(calculate_village_risk(humid)["error"], "invalid_input")
        broken = weather()
        broken["data_type"] = "observation"
        self.assertEqual(calculate_village_risk(broken)["error"], "invalid_input")
        broken["data_type"] = "forecast"
        broken["daily"] = {"temperature_2m_min": 1}
        self.assertEqual(calculate_village_risk(broken)["error"], "invalid_input")

    def test_simulated_weather_is_labeled_and_not_operational(self):
        result = calculate_village_risk(weather(minimum=0, data_type="simulated"))
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["data_type"], "simulated")
        self.assertTrue(result["simulated"])
        self.assertIn("SIMULATED WEATHER", result["demo_notice"])
        self.assertFalse(result["use_for_operational_decision"])
        self.assertEqual(result["provider"], "frostguard-demo")

    def test_hourly_fallback_when_daily_minimum_is_null(self):
        sample = weather(minimum=None, hourly=[{
            "time": "2026-01-01T00:00:00+05:30",
            "temperature_2m": 0,
            "relative_humidity_2m": None,
            "wind_speed_10m": None,
            "cloud_cover": None,
            "dew_point_2m": None,
        }])
        result = calculate_village_risk(sample)
        minimum = next(factor for factor in result["factors"] if factor["name"] == "minimum_temperature")
        self.assertIn("hourly", minimum["input_source"])
        self.assertEqual(result["village_score"], 100)


class CropAndAdvisoryTests(unittest.TestCase):
    def test_supported_lists_come_from_configuration(self):
        self.assertEqual(supported_crops(), CONFIG["crops"])
        self.assertEqual(supported_crops(), ["Wheat", "Mustard", "Potato"])
        self.assertEqual(
            supported_growth_stages(),
            ["establishment", "vegetative", "sensitive_growth", "maturity"],
        )
        self.assertEqual(supported_languages(), ["en", "hi", "pa"])

    def test_every_crop_and_stage_changes_only_the_personalized_score(self):
        sample = weather(minimum=4)
        village = calculate_village_risk(sample)
        self.assertEqual(village["village_score"], 50)
        seen = {}
        for crop in supported_crops():
            for stage in supported_growth_stages():
                personalized = personalize_crop_risk(50, crop, stage)
                self.assertEqual(personalized["status"], "ok")
                self.assertEqual(personalized["village_score"], 50)
                again = calculate_village_risk(sample)
                self.assertEqual(again["village_score"], village["village_score"])
                seen[(crop, stage)] = personalized["personalized_score"]
        self.assertEqual(seen[("Wheat", "vegetative")], 50)
        self.assertEqual(seen[("Wheat", "sensitive_growth")], 58)
        self.assertEqual(seen[("Mustard", "vegetative")], 58)
        self.assertEqual(seen[("Potato", "sensitive_growth")], 72)
        self.assertGreater(len(set(seen.values())), 1)

    def test_clamping_at_both_ends(self):
        high = personalize_crop_risk(100, "Potato", "sensitive_growth")
        low = personalize_crop_risk(0, "Wheat", "maturity")
        self.assertEqual(high["raw_score"], 122)
        self.assertEqual(high["personalized_score"], 100)
        self.assertTrue(high["clamped"])
        self.assertEqual(high["risk_category"], "High")
        self.assertEqual(low["raw_score"], -4)
        self.assertEqual(low["personalized_score"], 0)
        self.assertTrue(low["clamped"])
        self.assertEqual(low["risk_category"], "Low")

    def test_invalid_crop_stage_and_score(self):
        self.assertEqual(personalize_crop_risk(50, "Rice", "vegetative")["error"], "unsupported_crop")
        self.assertEqual(personalize_crop_risk(50, "Wheat", "harvest")["error"], "unsupported_growth_stage")
        self.assertEqual(personalize_crop_risk(-1, "Wheat", "vegetative")["error"], "invalid_input")
        self.assertEqual(personalize_crop_risk(101, "Wheat", "vegetative")["error"], "invalid_input")
        self.assertEqual(personalize_crop_risk(True, "Wheat", "vegetative")["error"], "invalid_input")
        self.assertEqual(personalize_crop_risk("50", "Wheat", "vegetative")["error"], "invalid_input")

    def test_advisories_in_every_language_for_every_crop_and_stage(self):
        messages = {}
        for crop in supported_crops():
            for stage in supported_growth_stages():
                for level in ("Low", "Moderate", "High"):
                    for language in supported_languages():
                        advisory = generate_advisory(crop, stage, level, language)
                        self.assertEqual(advisory["status"], "ok", (crop, stage, level, language))
                        self.assertEqual(advisory["language"], language)
                        self.assertTrue(advisory["expert_validation_required"])
                        self.assertTrue(advisory["message"])
                        messages[(crop, stage, level, language)] = advisory["message"]
        self.assertNotEqual(messages[("Wheat", "vegetative", "Low", "en")], messages[("Potato", "vegetative", "Low", "en")])
        self.assertNotEqual(messages[("Wheat", "establishment", "Low", "en")], messages[("Wheat", "maturity", "Low", "en")])
        self.assertNotEqual(messages[("Wheat", "vegetative", "Low", "en")], messages[("Wheat", "vegetative", "High", "en")])
        self.assertIn("गेहूं", messages[("Wheat", "vegetative", "Moderate", "hi")])
        self.assertIn("ਕਣਕ", messages[("Wheat", "vegetative", "Moderate", "pa")])
        self.assertNotIn("Wheat", messages[("Wheat", "vegetative", "Moderate", "hi")])
        self.assertNotIn("prototype frost category", messages[("Wheat", "vegetative", "High", "pa")])

    def test_invalid_language_does_not_return_english(self):
        advisory = generate_advisory("Wheat", "vegetative", "Low", "fr")
        self.assertEqual(advisory["error"], "unsupported_language")
        self.assertIsNone(advisory["advisory_message"])
        self.assertNotIn("prototype frost category", advisory["message"])

    def test_missing_translation_does_not_fall_back_to_english(self):
        rules = copy.deepcopy(RULES)
        rules["templates"]["Low"]["hi"] = " "
        rules["fallback"]["hi"] = ""
        advisory = generate_advisory("Wheat", "vegetative", "Low", "hi", rules=rules)
        self.assertEqual(advisory["error"], "missing_translation")
        self.assertIsNone(advisory["advisory_message"])
        self.assertNotIn("prototype frost category", advisory["message"])

    def test_fallback_stays_in_the_requested_language(self):
        rules = copy.deepcopy(RULES)
        rules["templates"]["High"]["pa"] = ""
        advisory = generate_advisory("Potato", "maturity", "High", "pa", rules=rules)
        self.assertEqual(advisory["status"], "ok")
        self.assertEqual(advisory["source"], "fallback")
        self.assertEqual(advisory["language"], "pa")
        self.assertIn("ਖੇਤੀਬਾੜੀ ਮਾਹਿਰ", advisory["message"])
        self.assertNotIn("agricultural expert", advisory["message"].lower())

    def test_assessment_keeps_village_score_stable_across_crops(self):
        sample = weather(minimum=4)
        wheat = assess_frost_risk(sample, "Wheat", "vegetative", "en")
        mustard = assess_frost_risk(sample, "Mustard", "vegetative", "hi")
        potato = assess_frost_risk(sample, "Potato", "sensitive_growth", "pa")
        self.assertEqual(wheat["status"], "ok")
        self.assertEqual(wheat["village_risk"]["score"], 50)
        self.assertEqual(mustard["village_risk"]["score"], 50)
        self.assertEqual(potato["village_risk"]["score"], 50)
        self.assertEqual(wheat["crop_risk"]["personalized_score"], 50)
        self.assertEqual(mustard["crop_risk"]["personalized_score"], 58)
        self.assertEqual(potato["crop_risk"]["personalized_score"], 72)
        self.assertEqual(wheat["advisory"]["language"], "en")
        self.assertEqual(mustard["advisory"]["language"], "hi")
        self.assertEqual(potato["advisory"]["language"], "pa")
        self.assertIsNone(wheat["demo_notice"])
        self.assertIn("agricultural expert", wheat["disclaimer"].lower())

    def test_simulated_assessment_notice_follows_the_requested_language(self):
        result = assess_frost_risk(weather(minimum=0, data_type="simulated"), "Mustard", "establishment", "hi")
        self.assertEqual(result["data_type"], "simulated")
        self.assertTrue(result["simulated"])
        self.assertFalse(result["use_for_operational_decision"])
        self.assertIn("सिमुलेटेड मौसम", result["demo_notice"])
        self.assertNotIn("SIMULATED WEATHER", result["demo_notice"])
        self.assertEqual(result["village_risk"]["category"], "High")

    def test_bad_crop_does_not_hide_the_village_score(self):
        result = assess_frost_risk(weather(minimum=4), "Rice", "vegetative", "en")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["village_risk"]["score"], 50)
        self.assertIsNone(result["advisory"])
        self.assertEqual(result["crop_risk"]["error"], "unsupported_crop")


if __name__ == "__main__":
    unittest.main()
