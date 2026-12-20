"""Application orchestration for interactive and scheduled assessments."""
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4

from backend.config import VILLAGES
from backend.frost_engine import assess_frost_risk, calculate_village_risk, generate_advisory, supported_languages
from backend.frost_engine.frost_calculator import SCORING
from backend.storage import repository
from backend.weather.archive import fetch_and_store


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def identifier():
    return {"id": str(uuid4()), "created_at": timestamp()}


def create_assessment(village_id, crop, growth_stage, language, farmer_id=None, weather=None):
    weather = weather if weather is not None else fetch_and_store(village_id)
    result = assess_frost_risk(weather, crop, growth_stage, language)
    advisories = {}
    if result["status"] == "ok":
        for code in supported_languages():
            note = generate_advisory(crop, growth_stage, result["crop_risk"]["category"], code)
            if note["status"] == "ok":
                prefix = SCORING["simulated_notices"][code] + " " if weather["data_type"] == "simulated" else ""
                advisories[code] = prefix + note["message"]
    record = {
        **identifier(), "village_id": village_id, "crop": crop, "growth_stage": growth_stage,
        "language": language, "farmer_id": farmer_id, "status": result["status"],
        "weather_source": weather["provider"], "data_type": weather["data_type"],
        "observation_or_forecast": "forecast",
        "weather_retrieved_at": weather["retrieved_at"], "simulated": weather["data_type"] == "simulated",
        "weather": weather,
        "risk_score": (result.get("crop_risk") or {}).get("personalized_score"),
        "risk_category": (result.get("crop_risk") or {}).get("category"),
        "advisory_language": language, "advisories": advisories, "result": result,
    }
    repository.save_assessment(record)
    if record["status"] == "ok":
        for code, message in advisories.items():
            repository.store.put("alert", {
                **identifier(), "assessment_id": record["id"], "village_id": village_id,
                "crop": crop, "growth_stage": growth_stage, "language": code, "message": message,
                "farmer_id": farmer_id, "simulated": record["simulated"],
                "data_type": record["data_type"], "observation_or_forecast": "forecast",
                "weather_source": record["weather_source"],
                "weather_retrieved_at": record["weather_retrieved_at"],
                "risk_score": record["risk_score"], "risk_category": record["risk_category"],
            })
    return record


def notification_key(alert, farmer):
    # One message per farmer, local forecast date, crop, stage and language.
    from zoneinfo import ZoneInfo
    date = datetime.fromisoformat(alert["weather_retrieved_at"]).astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat()
    parts = (farmer["id"], alert["village_id"], alert["crop"], alert["growth_stage"], alert["language"], date)
    return sha256("|".join(parts).encode()).hexdigest()


def scheduled_assessments():
    results = []
    weather_by_village = {}
    village_results = []
    for village_id in VILLAGES:
        try:
            weather = fetch_and_store(village_id)
            weather_by_village[village_id] = weather
            risk = calculate_village_risk(weather)
            record = {**identifier(), "village_id": village_id, "weather_source": weather["provider"],
                      "data_type": weather["data_type"], "observation_or_forecast": "forecast",
                      "weather_retrieved_at": weather["retrieved_at"],
                      "simulated": weather["data_type"] == "simulated", "risk": risk}
            repository.store.put("village_assessment", record)
            village_results.append({"village_id": village_id, "status": risk["status"]})
        except Exception as exc:
            village_results.append({"village_id": village_id, "status": "failed", "error": type(exc).__name__})
    for farmer in repository.list_farmers():
        village_id = farmer.get("village_id")
        if village_id not in weather_by_village:
            continue
        try:
            record = create_assessment(village_id, farmer["crop"], farmer.get("growth_stage", "vegetative"),
                                       farmer.get("language", "en"), farmer["id"], weather_by_village[village_id])
            results.append({"assessment_id": record["id"], "status": record["status"]})
        except Exception as exc:
            results.append({"farmer_id": farmer["id"], "status": "failed", "error": type(exc).__name__})
    return {"villages": village_results, "farmers": results}